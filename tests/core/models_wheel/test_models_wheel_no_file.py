# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project whose file list was read and is empty: one line says so.

See also: ``test_models_wheel_dispatch.py`` (which list is read) and
``test_models_wheel_time_limit.py`` (a list that was not).
"""

from __future__ import annotations

import logging
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from pitloom.__main__ import main
from pitloom.core import _models_wheel_dispatch
from pitloom.core._discovery_run import list_files
from pitloom.core._models_wheel import get_wheel_files
from pitloom.core._models_wheel_dispatch import _discover_included_files
from pitloom.core._models_wheel_types import BuildSettings
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.discovery_limit import FileListNotReadError
from pitloom.core.unseen_payload import UnseenPayload
from pitloom.logging_config import CODE_ATTR

_LINE = "no file found by reading the project; its build may add some"
_BYPASS = "[tool.hatch.build.targets.wheel]\nbypass-selection = true\n"
#: backend, more of ``pyproject.toml``: each lists no file of a bare project.
_EMPTY = {
    "setuptools": ("setuptools.build_meta", ""),
    "pdm": ("pdm.backend", ""),
    "hatchling": ("hatchling.build", _BYPASS),
    "heuristic": ("maturin", _BYPASS),
}


@pytest.fixture(autouse=True)
def _info_kept(caplog: pytest.LogCaptureFixture) -> None:
    """The line is ``INFO:``, which an unconfigured logger drops."""
    caplog.set_level(logging.INFO, logger="pitloom")


def _project(
    root: Path, backend: str, more: str = "", *, package: bool = False
) -> Path:
    (root / "pyproject.toml").write_text(
        f'[build-system]\nrequires = []\nbuild-backend = "{backend}"\n'
        f'[project]\nname = "pkg"\nversion = "1"\n{more}',
        encoding="utf-8",
    )
    if package:
        (root / "pkg").mkdir()
        (root / "pkg/__init__.py").write_bytes(b"")
    return root


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if _LINE in r.getMessage()]


@pytest.mark.parametrize("package", [False, True], ids=["empty", "ordinary"])
@pytest.mark.parametrize("kind", _EMPTY)
def test_an_empty_list_is_said_once_whatever_the_backend(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, kind: str, package: bool
) -> None:
    backend, more = _EMPTY[kind]
    root = _project(tmp_path, backend, "" if package else more, package=package)
    _merkle, files, cleanup = get_wheel_files(root)
    cleanup()
    assert bool(files) is package
    assert _said(caplog) == ([] if package else [f"DIR={root}: {_LINE}"])
    codes = [getattr(r, CODE_ATTR) for r in caplog.records if _LINE in r.getMessage()]
    assert set(codes) <= {"file-discovery-unusable"}
    levels = [r.levelno for r in caplog.records if _LINE in r.getMessage()]
    assert set(levels) <= {logging.INFO}


_SETUP = "from setuptools import setup, Extension\nsetup(name='pkg', version='1', "


@pytest.mark.parametrize(
    ("more", "setup"),
    [
        ('[[tool.setuptools.ext-modules]]\nname = "f"\nsources = ["f.c"]\n', None),
        ('[tool.setuptools]\npackages = []\nscript-files = ["f.sh"]\n', None),
        ('[tool.setuptools.data-files]\netc = ["f.conf"]\n', None),
        ("", f"{_SETUP}ext_modules=[Extension('f', ['f.c'])])\n"),
        ("", f"{_SETUP}py_modules=['a'], packages=['b'])\n"),
    ],
    ids=["extension", "script", "data-file", "setup-extension", "setup-modules"],
)
def test_the_line_says_what_was_read_not_what_a_wheel_holds(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, more: str, setup: str | None
) -> None:
    """The wheel of each has a file, which no reading of the project finds."""
    root = _project(tmp_path, "setuptools.build_meta", more)
    names = ["f.c", "f.sh", "f.conf"]
    if setup is not None:
        (root / "pyproject.toml").write_bytes(b"[build-system]\nrequires = []\n")
        (root / "setup.cfg").write_bytes(b"[egg_info]\ntag_build =\n")
        (root / "setup.py").write_text(setup, encoding="utf-8")
        (root / "b").mkdir()
        (root / "src").mkdir()  # where setuptools then looks for packages alone
        names += ["a.py", "b/__init__.py"]
    for name in names:
        (root / name).write_bytes(b"")
    _merkle, files, cleanup = get_wheel_files(root)
    cleanup()
    assert not files and _said(caplog) == [f"DIR={root}: {_LINE}"]


@pytest.mark.parametrize("backend", ["hatchling.build", "pdm.backend"])
def test_files_left_out_of_a_clone_are_not_none_found(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, backend: str
) -> None:
    root = tmp_path / "clone"
    root.mkdir()
    (tmp_path / "away.py").write_bytes(b"")
    more = (
        "[tool.hatch.build.targets.wheel.force-include]\n'../away.py' = 'away.py'\n"
        + _BYPASS
        if backend == "hatchling.build"
        else "[tool.pdm.build]\nincludes = ['../away.py']\n"
    )
    _project(root, backend, more)
    unseen = UnseenPayload()
    with reading_remote_clone(
        str(root), trust_model_files=False, url="https://e.org/x"
    ):
        _merkle, files, cleanup = get_wheel_files(root, unseen=unseen)
    cleanup()
    assert not files and unseen.outside and "outside the downloaded" in caplog.text
    assert not _said(caplog)


@pytest.mark.parametrize(
    "backend", ["hatchling.build", "flit_core.buildapi", "poetry.core.masonry.api"]
)
def test_a_discoverer_that_failed_has_its_own_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, backend: str
) -> None:
    _merkle, files, _cleanup = get_wheel_files(_project(tmp_path, backend))
    assert not files and "file discovery failed" in caplog.text
    assert not _said(caplog)


def test_a_list_not_read_is_not_an_empty_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    error = FileListNotReadError("stopped", pitloom_code="over-cap")
    call = create_autospec(list_files, side_effect=error)
    monkeypatch.setattr(_models_wheel_dispatch, "list_files", call)
    _merkle, files, _cleanup = get_wheel_files(_project(tmp_path, "pdm.backend"))
    assert not files and call.called and not _said(caplog)


def test_a_build_hooks_list_says_it_and_no_later_run_repeats_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    root = _project(tmp_path, *_EMPTY["hatchling"])
    get_wheel_files(root, assume_backend="hatchling", inside_build=True)
    assert len(_said(caplog)) == 1
    argv = ["loom", "project", str(root), "--offline", "-o", str(tmp_path / "o.json")]
    monkeypatch.setattr("sys.argv", argv)
    assert main() == 0
    # Said once per project in a process: the command says it no second time.
    assert _LINE not in capsys.readouterr().err
    assert len(_said(caplog)) == 1


def test_a_project_that_ships_nothing_on_purpose_has_one_info_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``packages = []``: the command line shows it without ``-v``, and warns of
    nothing."""
    root = _project(
        tmp_path, "setuptools.build_meta", "[tool.setuptools]\npackages = []\n"
    )
    argv = ["loom", "project", str(root), "--offline", "-o", str(tmp_path / "o.json")]
    monkeypatch.setattr("sys.argv", argv)
    assert main() == 0
    err = capsys.readouterr().err.splitlines()
    assert [line for line in err if _LINE in line] == [
        f"INFO: DIR={root}: {_LINE} [file-discovery-unusable]"
    ]
    assert not [line for line in err if line.startswith("WARNING:")]


@pytest.mark.parametrize("built", [True, False])
def test_a_build_that_lists_the_files_is_said_after_a_list_not_read(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    built: bool,
) -> None:
    """Else only the line says that there is no list, where the SBOM has one."""
    root = _project(tmp_path, "setuptools.build_meta", package=True)

    def stopped(*_args: object) -> None:
        raise FileListNotReadError("made-up", pitloom_code="over-cap")

    given: tuple[list[object], object] | None = ([], print) if built else None
    monkeypatch.setattr(_models_wheel_dispatch, "list_files", stopped)
    monkeypatch.setattr(
        _models_wheel_dispatch, "_try_build_and_read", lambda *_a, **_k: given
    )
    settings = BuildSettings(True, 60)
    if built:
        assert _discover_included_files(root, build=settings) == given
    else:
        with pytest.raises(FileListNotReadError):
            _discover_included_files(root, build=settings)
    said = [r.getMessage() for r in caplog.records if "read from the build" in r.msg]
    assert len(said) == built


def test_a_list_that_was_read_is_not_said_to_be_the_build_s(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A discoverer that gave up has its own line, and the build's says why."""
    root = _project(tmp_path, "setuptools.build_meta", package=True)
    monkeypatch.setattr(_models_wheel_dispatch, "list_files", lambda *_a: None)
    given: tuple[list[object], object] = ([], print)
    monkeypatch.setattr(
        _models_wheel_dispatch, "_try_build_and_read", lambda *_a, **_k: given
    )
    found = _discover_included_files(root, build=BuildSettings(True, 60))
    assert found == given and "read from the build" not in caplog.text
