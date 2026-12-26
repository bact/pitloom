# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A directory discovery cannot list: one warning, the rest still listed.

Every backend walks through its own library, none with an ``onerror``;
``warn_unlistable_dirs()`` sees the attempted listings through an audit
hook and warns once per directory that fails for a reason other than
absence.

See also: tests/_unreadable.py (``unlistable()``, ``refused()``),
tests/test_unreadable_file_surfaces.py (every surface),
tests/core/models_wheel/test_models_wheel_unreadable.py (one file).
"""

from __future__ import annotations

import errno
import logging
import os
import sys
import threading
from collections.abc import Iterator
from contextlib import nullcontext
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom.core import _models_wheel_unlistable
from pitloom.core._models_wheel_types import IncludedFile
from pitloom.core._models_wheel_unlistable import (
    _project_relative,
    is_said_unlistable,
    note_refused,
    warn_unlistable_dirs,
)
from pitloom.core.build_signals import TerminationGuard
from pitloom.core.internal_error import InternalError
from pitloom.core.models import get_wheel_files
from pitloom.logging_config import CODE_ATTR
from tests._unreadable import POSIX_NON_ROOT, refused, unlistable, unlistable_with

#: Whether a file name may hold a line break (Windows refuses one).
_NEWLINE_NAMES = sys.platform != "win32"

_BACKENDS = {
    "hatchling": "hatchling.build",
    "setuptools": "setuptools.build_meta",
    "flit": "flit_core.buildapi",
    "pdm": "pdm.backend",
    "poetry": "poetry.core.masonry.api",
    # No static module: the Hatchling-heuristic fallback.
    "uv_build": "uv_build",
}
_HIDDEN = "pkg/sub/a.py"
_KEPT = "pkg/ok/b.py"
_PREFIX = "DIR="


def _project(tmp_path: Path, build_backend: str) -> Path:
    root = tmp_path / "proj"
    for name in ("pkg/__init__.py", "pkg/sub/__init__.py", _HIDDEN):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text('"""Doc."""\n', encoding="utf-8")
    (root / "pkg/ok").mkdir()
    (root / "pkg/ok/__init__.py").write_text("", encoding="utf-8")
    (root / _KEPT).write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        f'[build-system]\nrequires = ["x"]\nbuild-backend = "{build_backend}"\n\n'
        '[project]\nname = "pkg"\nversion = "1.0.0"\ndescription = "Doc."\n',
        encoding="utf-8",
    )
    return root


def _dir_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "dir-unlistable"
        and r.getMessage().startswith(_PREFIX)
    ]


def _discovered(root: Path) -> set[str]:
    _, files, cleanup = get_wheel_files(root, skip_merkle_root=True)
    cleanup()
    return {f.physical_path for f in files}


@pytest.mark.skipif(not POSIX_NON_ROOT, reason="needs POSIX permissions, non-root")
@pytest.mark.parametrize("backend", sorted(_BACKENDS))
def test_unlistable_dir_warns_once_and_keeps_the_rest(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, backend: str
) -> None:
    root = _project(tmp_path, _BACKENDS[backend])
    # Not vacuous: listable, the backend discovers the hidden file.
    assert {_HIDDEN, _KEPT} <= _discovered(root)

    with unlistable(root / "pkg/sub"), caplog.at_level(logging.WARNING):
        discovered = _discovered(root)

    assert _KEPT in discovered
    assert _HIDDEN not in discovered
    (message,) = _dir_warnings(caplog)
    assert message.startswith("DIR=pkg/sub: could not list for file discovery; ")
    assert str(tmp_path) not in message
    (record,) = [r for r in caplog.records if r.getMessage() == message]
    assert getattr(record, CODE_ATTR) == "dir-unlistable"


def _hatch_project(tmp_path: Path, settings: str) -> Path:
    root = _project(tmp_path, "hatchling.build")
    for name in ("src/demo/__init__.py", "src/two/__init__.py", "kept.py"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("", encoding="utf-8")
    with (root / "pyproject.toml").open("a", encoding="utf-8") as file:
        file.write(f"[tool.hatch.build.targets.wheel]\n{settings}\n")
    return root


@pytest.mark.platform
@pytest.mark.parametrize(
    ("settings", "refuse", "said"),
    [
        ('packages = ["src/demo", "src/two", "pkg"]', "src", ["src"]),
        ('only-include = ["src/demo/__init__.py", "kept.py"]', "src", ["src"]),
        ('only-include = ["src/demo", "pkg"]', "src/demo", ["src/demo"]),
        ('packages = ["src/gone", "pkg"]', "src/demo", []),
        ('packages = ["pkg"]', "src", []),
    ],
    ids=["packages", "file", "itself", "absent", "not-named"],
)
def test_a_directory_above_a_named_path_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    settings: str,
    refuse: str,
    said: list[str],
) -> None:
    """Hatchling asks ``os.path.isdir()`` of a path its settings name and
    lists nothing when the system refuses: said as a listing that fails, the
    rest still found; an absent one is quiet."""
    root = _hatch_project(tmp_path, settings)
    with caplog.at_level(logging.WARNING), refused(root / refuse, monkeypatch):
        found = _discovered(root)
    named = [message.partition(":")[0] for message in _dir_warnings(caplog)]
    assert named == [f"{_PREFIX}{name}" for name in said]
    assert found
    assert not any(path.startswith(refuse) for path in found)


@pytest.mark.platform
@pytest.mark.parametrize("refuse", ["src", None])
def test_a_forced_include_the_system_refuses_is_not_said_to_be_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    refuse: str | None,
) -> None:
    """Hatchling stops as if it were not there. The line gives the cause
    alone, as another names the directory; one that is missing keeps
    Hatchling's words, which name it."""
    source = "src/demo" if refuse else "src/gone"
    root = _hatch_project(tmp_path, f'force-include = {{"{source}" = "demo"}}')
    held = refused(root / "src", monkeypatch) if refuse else nullcontext()
    with caplog.at_level(logging.WARNING), held:
        _discovered(root)
    assert [m.partition(":")[0] for m in _dir_warnings(caplog)] == (
        ["DIR=src"] if refuse else []
    )
    (failed,) = [m for m in caplog.messages if "Hatchling file discovery failed" in m]
    cause = failed.partition("discovery failed; ")[2]
    if refuse:
        assert cause == os.strerror(errno.EACCES)
    else:
        assert "not found" in cause and "gone" in cause


@pytest.mark.platform
@pytest.mark.parametrize(
    ("name", "refuse"),
    [("demo", "src"), ("Demo", "src/demo"), ("other", "src/demo"), ("two", "src/demo")],
    ids=["above", "itself-by-pep-503", "not-there", "another"],
)
def test_the_default_package_the_system_refuses_is_why_none_is_found(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    name: str,
    refuse: str,
) -> None:
    """With no ``packages``, Hatchling looks for the project's name in the
    root and in ``src``, and says a refused one is not there."""
    root = _hatch_project(tmp_path, "")
    config = root / "pyproject.toml"
    text = config.read_text(encoding="utf-8")
    config.write_text(text.replace('"pkg"', f'"{name}"'), encoding="utf-8")
    with caplog.at_level(logging.WARNING), refused(root / refuse, monkeypatch):
        _discovered(root)
    failed = [m for m in caplog.messages if "Hatchling file discovery failed" in m]
    hidden = name.lower() == "demo"
    assert [m.partition(":")[0] for m in _dir_warnings(caplog)] == (
        [f"{_PREFIX}{refuse}"] if hidden else []
    )
    causes = [m.partition("discovery failed; ")[2] for m in failed]
    assert [cause == os.strerror(errno.EACCES) for cause in causes] == (
        [] if name == "two" else [hidden]
    )


@pytest.mark.platform
def test_a_path_that_only_its_own_look_refuses_is_named_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A directory that lists but is not searchable names the path in it; a
    file, which has no listing, none. Nor is one above the project (``/home``
    lists for few) the one that refused. Outside the block nothing is kept."""
    root = tmp_path / "p"
    (root / "src" / "a").mkdir(parents=True)
    (root / "f").write_bytes(b"")
    named = [str(root / "src" / "a"), str(root / "f")]
    denied = mock.Mock(side_effect=PermissionError(errno.EACCES, "denied"))
    monkeypatch.setattr(_models_wheel_unlistable, "stat_if_present", denied)
    note_refused(named, root)
    with (
        caplog.at_level(logging.WARNING),
        unlistable_with(tmp_path, errno.EACCES, monkeypatch),
        unlistable_with(root / "src" / "a", errno.EACCES, monkeypatch),
        warn_unlistable_dirs(root),
    ):
        note_refused(named, root)
    assert [m.partition(":")[0] for m in _dir_warnings(caplog)] == ["DIR=src/a"]


@pytest.mark.skipif(not POSIX_NON_ROOT, reason="needs POSIX permissions, non-root")
def test_project_dir_in_another_letter_case(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """setuptools lists relative to its chdir(); os.getcwd() gives the
    on-disk case, so the warning must survive *project_dir* spelled
    otherwise. (pdm-backend lists from its own ``location`` here.)"""
    root = _project(tmp_path, _BACKENDS["setuptools"])
    other_case = root.with_name(root.name.upper())
    if not other_case.exists():
        pytest.skip("case-sensitive file system")
    with unlistable(root / "pkg/sub"), caplog.at_level(logging.WARNING):
        get_wheel_files(other_case, skip_merkle_root=True)[2]()
    (message,) = _dir_warnings(caplog)
    assert message.startswith("DIR=pkg/sub: could not list")


@pytest.fixture(name="deny_scandir")
def _deny_scandir(monkeypatch: pytest.MonkeyPatch) -> Iterator[set[str]]:
    """``os.scandir()`` of any path added to the yielded set raises
    ``PermissionError``; ``os.listdir()`` stays real, so a listing inside
    the block is recorded."""
    denied: set[str] = set()
    real_scandir = os.scandir

    def _scandir(path: Any = ".") -> Any:
        if os.path.abspath(path) in denied:
            raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), path)
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", _scandir)
    yield denied


@pytest.mark.parametrize(("relative", "expected"), [("a/b", "a/b"), ("", ".")])
def test_denied_listing_is_named_project_relative(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    deny_scandir: set[str],
    relative: str,
    expected: str,
) -> None:
    target = tmp_path / relative
    target.mkdir(parents=True, exist_ok=True)
    deny_scandir.add(os.path.abspath(target))
    with caplog.at_level(logging.WARNING), warn_unlistable_dirs(tmp_path):
        os.listdir(target)
    (message,) = _dir_warnings(caplog)
    assert message.startswith(f"DIR={expected}: could not list for file discovery")


@pytest.mark.skipif(not _NEWLINE_NAMES, reason="a newline in a file name")
def test_a_newline_in_a_directory_name_cannot_forge_a_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, deny_scandir: set[str]
) -> None:
    """The name is written escaped, in quotes: one line, never a second,
    forged ``WARNING:`` one; the system's description, never its text
    (which names the directory again, absolute)."""
    target = tmp_path / "a\nWARNING: x"
    target.mkdir()
    deny_scandir.add(os.path.abspath(target))
    with caplog.at_level(logging.WARNING), warn_unlistable_dirs(tmp_path):
        os.listdir(target)
    (record,) = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert record.getMessage() == (
        "DIR='a\\nWARNING: x': could not list for file discovery; "
        f"{os.strerror(errno.EACCES)}"
    )
    assert getattr(record, CODE_ATTR) == "dir-unlistable"


def test_relative_listing_resolves_against_cwd_at_call_time(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    deny_scandir: set[str],
) -> None:
    """setuptools and pdm-backend chdir() into the project and list
    relative names; the cwd is restored before the probe runs."""
    (tmp_path / "sub").mkdir()
    deny_scandir.add(os.path.abspath(tmp_path / "sub"))
    with caplog.at_level(logging.WARNING), warn_unlistable_dirs(tmp_path):
        with monkeypatch.context() as patch:
            patch.chdir(tmp_path)
            os.listdir("sub")
    assert [m.split(":", 1)[0] for m in _dir_warnings(caplog)] == ["DIR=sub"]


def test_quiet_cases(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, deny_scandir: set[str]
) -> None:
    """Missing, outside the project, another thread, outside the block."""
    project = tmp_path / "proj"
    outside = tmp_path / "outside"
    other = project / "other"
    for directory in (outside, other):
        directory.mkdir(parents=True)
        deny_scandir.add(os.path.abspath(directory))
    os.listdir(other)  # before the block: not recorded
    with caplog.at_level(logging.WARNING), warn_unlistable_dirs(project):
        with pytest.raises(FileNotFoundError):
            os.listdir(project / "missing")
        os.listdir(outside)
        thread = threading.Thread(target=os.listdir, args=(other,))
        thread.start()
        thread.join()
    assert not _dir_warnings(caplog)


def test_block_that_raises_logs_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, deny_scandir: set[str]
) -> None:
    deny_scandir.add(os.path.abspath(tmp_path))
    with (
        caplog.at_level(logging.WARNING),
        pytest.raises(RuntimeError, match="boom"),
        warn_unlistable_dirs(tmp_path),
    ):
        os.listdir(tmp_path)
        raise RuntimeError("boom")
    assert not _dir_warnings(caplog)


@pytest.mark.parametrize("args", [(), (3,), (object(),), (b"bytes-name",)])
def test_hook_never_fails_the_audited_call(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, args: tuple[object, ...]
) -> None:
    """An exception in an audit hook would fail the listing call itself."""
    with caplog.at_level(logging.WARNING), warn_unlistable_dirs(tmp_path):
        sys.audit("os.scandir", *args)
    assert not _dir_warnings(caplog)


def test_multi_line_error_is_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def _scandir(_path: Any = ".") -> Any:
        raise PermissionError(errno.EACCES, "denied\nsecond line")

    with caplog.at_level(logging.WARNING), warn_unlistable_dirs(tmp_path):
        os.listdir(tmp_path)
        monkeypatch.setattr(os, "scandir", _scandir)
    (message,) = _dir_warnings(caplog)
    assert "\n" not in message
    assert message.endswith("denied second line")


def test_path_through_another_spelling_of_the_project(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, deny_scandir: set[str]
) -> None:
    """Named by directory identity when the text does not match."""
    project = tmp_path / "proj"
    (project / "sub").mkdir(parents=True)
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(project, target_is_directory=True)
    except OSError:
        pytest.skip("cannot create a symlink here")
    deny_scandir.add(os.path.abspath(alias / "sub"))
    with caplog.at_level(logging.WARNING), warn_unlistable_dirs(project):
        os.listdir(alias / "sub")
    assert [m.split(":", 1)[0] for m in _dir_warnings(caplog)] == ["DIR=sub"]


def test_unstattable_project_dir_matches_nothing(tmp_path: Path) -> None:
    """An ancestor that cannot be stat()ed must not match a project_dir
    that cannot be stat()ed either."""
    missing = str(tmp_path / "gone" / "sub")
    assert _project_relative(missing, tmp_path / "missing", {}) is None


def test_zero_inode_matches_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """st_ino 0 (FAT/exFAT) is no identity: every directory would match."""
    real_stat = os.stat

    def _stat(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
        fields = list(real_stat(path, *args, **kwargs))
        fields[1] = 0  # st_ino
        return os.stat_result(fields)

    (tmp_path / "project").mkdir()
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.setattr(os, "stat", _stat)
    elsewhere = str(tmp_path / "elsewhere")
    assert _project_relative(elsewhere, tmp_path / "project", {}) is None


_AFTER_HAND_OVER = [
    ("_models_wheel_unlistable._warn", OSError("cannot log"), False),
    ("_models_wheel_unlistable._warn", InternalError("bug"), True),
    ("_models_wheel_unlistable._warn", KeyboardInterrupt(), True),
    ("_models_wheel.drop_outside_clone", ValueError("bad path"), True),
]


@pytest.mark.platform
@pytest.mark.parametrize(
    ("target", "error", "raises"),
    _AFTER_HAND_OVER,
    ids=["warn-error", "warn-internal", "warn-interrupt", "after-warn"],
)
def test_an_error_after_hand_over_still_runs_the_discovery_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    target: str,
    error: BaseException,
    raises: bool,
) -> None:
    """Discovery handed its files and cleanup over, then a later step
    raised. Under a caller's own guard that catches the error, the cleanup
    still runs (no build directory is left in the temp directory); an
    ordinary error of the warning step is a discovery failure."""
    cleaned: list[bool] = []
    (tmp_path / "a.py").write_bytes(b"a = 1\n")
    found = [IncludedFile(path=str(tmp_path / "a.py"), distribution_path="a.py")]

    def discover(*_: Any, **__: Any) -> tuple[list[IncludedFile], Any]:
        return found, lambda: cleaned.append(True)

    def fail(*_: Any) -> None:
        raise error

    monkeypatch.setattr("pitloom.core._models_wheel._discover_included_files", discover)
    monkeypatch.setattr(f"pitloom.core.{target}", fail)
    with TerminationGuard():
        if raises:
            with pytest.raises(type(error)):
                get_wheel_files(tmp_path)
        else:
            assert get_wheel_files(tmp_path)[:2] == (None, [])
    assert cleaned == [True]


@pytest.mark.platform
@pytest.mark.parametrize(
    ("place", "said"),
    [("p/src", True), ("p/src/demo/a.py", True), ("p/other", False), ("out", False)],
    ids=["it", "below-it", "beside-it", "outside"],
)
def test_only_a_directory_of_the_project_is_going_to_be_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, place: str, said: bool
) -> None:
    root = tmp_path / "p"
    asked = root / "src" if place.startswith("p") else tmp_path / "out"
    asked.mkdir(parents=True)
    with refused(asked, monkeypatch), warn_unlistable_dirs(root):
        with pytest.raises(PermissionError):
            os.listdir(asked)
        assert is_said_unlistable(tmp_path / place, root) is said
    assert not is_said_unlistable(asked, root)  # out of the block
