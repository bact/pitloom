# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What Pitloom's own process does, done in this one: the functions it calls,
what it answers, and the options and ends that no test process has.

Coverage counts no line that a process of its own runs, and a real process
cannot be made to meet each of these.

See also: ``test_own_process.py``, which starts it.
"""

from __future__ import annotations

import faulthandler
import io
import json
import logging
import os
import sys
import tempfile
import warnings
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest import mock

import pytest

from pitloom.core import (
    _discovery_run,
    _models_wheel_unlistable,
    _own_process_child,
    _stderr_relay,
    bounded_run,
    own_process,
    stdout_guard,
)
from pitloom.core._models_wheel import get_wheel_files
from pitloom.core._models_wheel_types import take_discovery_failure
from pitloom.core._own_process_records import log_levels, say_again
from pitloom.core._package_on_first_use import run_packages_on_first_use
from pitloom.core._project_code import ProjectCode
from pitloom.core.clone_mark import reading_remote_clone, remote_clone_root
from pitloom.core.discovery_limit import FileListNotReadError
from pitloom.core.internal_error import InternalError
from pitloom.core.process_memory import limit_own_memory
from pitloom.core.unseen_payload import UnseenPayload, collecting
from pitloom.core.vcs_ask import RepositoryFilterError
from pitloom.extract.project import _license_files_check as check
from pitloom.extract.project import _pdm_version_process
from pitloom.extract.project import pdm as pdm_module
from pitloom.extract.project.pyproject import read_pyproject
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import CodedValueError
from tests._linear_time import assert_linear_time

pytestmark = [pytest.mark.platform, pytest.mark.own_process]


@pytest.fixture(name="here")
def _here(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Have what is asked answered in this process; the functions called."""
    called: list[str] = []

    def run(asked: bytes, *_rest: object) -> bounded_run.Captured:
        given = json.loads(asked)
        called.append(given["function"].rpartition(":")[2])
        found = json.dumps(_own_process_child.answer(given)).encode("ascii")
        return bounded_run.Captured(0, _own_process_child.READY + found, b"", 0, False)

    monkeypatch.setattr(own_process, "_run", run)
    return called


def _project(root: Path, backend: str, more: str = "") -> Path:
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "__init__.py").write_bytes(b'"""D."""\n__version__ = "2"\n')
    (root / "docs" / "x").mkdir(parents=True)
    (root / "docs" / "x" / "LICENSE").write_bytes(b"")
    path = root / "pyproject.toml"
    path.write_text(
        f'[build-system]\nrequires = []\nbuild-backend = "{backend}"\n'
        f'[project]\nname = "pkg"\n{more}',
        encoding="utf-8",
    )
    return path


def _files(root: Path, unseen: UnseenPayload | None = None) -> list[str]:
    _merkle, files, cleanup = get_wheel_files(root, unseen=unseen)
    cleanup()
    return [one.distribution_path for one in files or []]


_BACKENDS = {
    "hatchling": ("hatchling.build", 'version = "1"\n'),
    "setuptools": ("setuptools.build_meta", 'version = "1"\n'),
    "pdm": ("pdm.backend", 'version = "1"\n'),
    "flit": ("flit_core.buildapi", 'dynamic = ["version", "description"]\n'),
}


@pytest.mark.parametrize("backend", _BACKENDS)
def test_the_files_listed(here: list[str], tmp_path: Path, backend: str) -> None:
    _project(tmp_path, *_BACKENDS[backend])
    assert _files(tmp_path, UnseenPayload()) == ["pkg/__init__.py"]
    assert _files(tmp_path) == ["pkg/__init__.py"]
    assert here == ["list_asked"] * 2


def test_the_clone_that_is_read_crosses(here: list[str], tmp_path: Path) -> None:
    """A file outside it is left out there, which is known here."""
    root = tmp_path / "clone"
    (tmp_path / "away.py").write_bytes(b"")
    _project(
        root,
        "hatchling.build",
        'version = "1"\n[tool.hatch.build.targets.wheel]\nbypass-selection = true\n'
        "force-include = {'../away.py' = 'away.py'}\n",
    )
    unseen = UnseenPayload()
    with reading_remote_clone(str(root), url="https://example.org/x"):
        assert _files(root, unseen) == ["pkg/__init__.py"]
    assert here == ["list_asked"] and unseen.outside


def test_a_list_that_is_not_read_there_is_not_read_here(
    here: list[str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _project(tmp_path, *_BACKENDS["setuptools"])
    (tmp_path / "setup.cfg").write_text(
        f"[x]\na = {'x' * 40_000}\nb = %(a)s%(a)s\n", encoding="utf-8"
    )
    unseen = UnseenPayload()
    assert _files(tmp_path, unseen) == [] and here == ["list_asked"]
    assert unseen.not_listed is not None
    assert [getattr(r, CODE_ATTR, None) for r in caplog.records] == ["over-cap"]


def test_a_directory_refused_there_is_known_here(
    here: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The mode of a directory keeps out no administrator, so it is said."""
    _project(tmp_path, *_BACKENDS["hatchling"])
    monkeypatch.setattr(
        _models_wheel_unlistable,
        "_refuses_listing",
        lambda path: Path(path).name == "pkg",
    )
    noted: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        _discovery_run, "note_listed", lambda paths: noted.append(tuple(paths))
    )
    unseen = UnseenPayload()
    assert _files(tmp_path, unseen) == ["pkg/__init__.py"] and here
    assert [Path(path).name for path in noted[0]] == ["pkg"]
    assert unseen.excludes is not None and not unseen.excludes("other")


def test_a_directory_is_noted_only_where_any_is() -> None:
    _models_wheel_unlistable.note_listed(["not kept"])
    with _models_wheel_unlistable.noting_listings():
        assert _models_wheel_unlistable.noted_listings() == []
        _models_wheel_unlistable.note_listed(["kept"])
        assert _models_wheel_unlistable.noted_listings() == ["kept"]


@pytest.mark.parametrize("code", ["over-cap", "file-discovery-unusable"])
def test_why_a_list_was_not_read_and_a_failure_are_taken_over(code: str) -> None:
    listed: dict[str, Any] = {
        "files": None,
        "failed": True,
        "not_read": None,
        "refused": [],
        "excluded": None,
        "outside": False,
        "carried": [],
    }
    taken: Any = _discovery_run._taken  # pylint: disable=protected-access
    take_discovery_failure()
    with collecting(UnseenPayload()):
        assert taken(listed) is None
    assert take_discovery_failure()
    with pytest.raises(FileListNotReadError) as raised:
        taken({**listed, "not_read": ("a note", code)})
    assert (raised.value.note, raised.value.pitloom_code) == ("a note", code)


# --- license-files -----------------------------------------------------------

_COSTLY = "docs/**/LICENSE"


@pytest.mark.parametrize("backend", ["flit", "hatchling"])
def test_a_costly_pattern_that_is_accepted(
    here: list[str], tmp_path: Path, backend: str
) -> None:
    name, version = _BACKENDS[backend]
    path = _project(tmp_path, name, f'{version}license-files = ["{_COSTLY}"]\n')
    assert read_pyproject(path, quiet=True)[0].name == "pkg"
    assert here[0] == "refusal"


@pytest.mark.parametrize("backend", ["flit", "hatchling"])
def test_a_costly_pattern_that_is_refused(
    here: list[str], tmp_path: Path, backend: str
) -> None:
    name, version = _BACKENDS[backend]
    path = _project(tmp_path, name, f'{version}license-files = ["../**/x"]\n')
    with pytest.raises(CodedValueError, match="license-files"):
        read_pyproject(path)
    assert here == ["refusal"]


def test_no_memory_is_no_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def none_left(*_args: object, **_options: object) -> None:
        raise MemoryError

    monkeypatch.setattr(
        check, "StandardMetadata", SimpleNamespace(from_pyproject=none_left)
    )
    asked = {"patterns": [_COSTLY], "project_dir": str(tmp_path), "flit": False}
    with pytest.raises(MemoryError):
        check.refusal(asked)


# --- a version of PDM's ------------------------------------------------------

_PDM_VERSION = (
    f'license-files = ["{_COSTLY}"]\n'
    'dynamic = ["version"]\n[tool.pdm.version]\nsource = "file"\npath = "{}"\n'
)


@pytest.mark.parametrize(
    ("path", "version"), [("pkg/__init__.py", "2"), ("none.py", None)]
)
def test_a_pdm_version_beside_a_costly_pattern(
    here: list[str], tmp_path: Path, path: str, version: str | None
) -> None:
    project = _project(tmp_path, "pdm.backend", _PDM_VERSION.format(path))
    assert read_pyproject(project)[0].version == version
    assert here == ["refusal", "resolve_asked"]


def test_a_failure_there_is_said_as_one_here(
    here: list[str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """In the system's words, without the path of the file."""
    given = _PDM_VERSION.format("gone.py")
    read_pyproject(_project(tmp_path / "a", "pdm.backend", given))
    plain = given.partition("\n")[2]  # without a costly pattern
    read_pyproject(_project(tmp_path / "b", "pdm.backend", plain))
    assert here == ["refusal", "resolve_asked"]
    there, own = (r.getMessage().partition(": ")[2] for r in caplog.records)
    assert there == own and "gone.py" not in there


def _raises(error: Exception) -> Any:
    def refuses(*_args: object, **_options: object) -> None:
        raise error

    return refuses


def _resolved(root: Path, code: str) -> tuple[str, dict[str, Any]]:
    return _pdm_version_process.resolved_once(
        logging.getLogger("pitloom.test"),
        root,
        "file",
        {"path": "pkg/__init__.py"},
        ProjectCode(code),
        over_limit="not read",
        quiet=True,
    )


def test_a_filter_of_the_repository_is_refused_on_both_sides(
    here: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pdm_module, "resolved", _raises(RepositoryFilterError()))
    with pytest.raises(RepositoryFilterError):
        _resolved(tmp_path, ProjectCode.UNUSED.value)
    assert here == ["resolve_asked"]


@pytest.mark.parametrize("code", list(ProjectCode))
def test_without_a_process_a_version_is_resolved_here_only_if_code_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: ProjectCode
) -> None:
    """So the project's own code gives it, as it was allowed to."""
    _project(tmp_path, "pdm.backend", _PDM_VERSION.format("pkg/__init__.py"))
    refused = own_process.NotStartedError("no")
    monkeypatch.setattr(_pdm_version_process, "call_in_own_process", _raises(refused))
    if code.runs:
        assert _resolved(tmp_path, code.value)[0] == "2"
    else:
        with pytest.raises(own_process.NotStartedError):
            _resolved(tmp_path, code.value)


# --- the process -------------------------------------------------------------


def told(argument: Mapping[str, Any]) -> str | None:
    if "internal" in argument:
        raise InternalError(argument["internal"])
    log = logging.getLogger("other")
    log.debug("not at that level")
    try:
        raise ValueError("why")
    except ValueError:
        log.warning("%s", argument["x"], exc_info=True)
    print("on stdout")
    return remote_clone_root()


def _asked(**argument: str) -> _own_process_child.Asked:
    return _own_process_child.Asked(
        path=[],
        function=f"{__name__}:told",
        argument=argument,
        clone=None,
        said=[("a", "b")],
        surface="cli",
        levels=(logging.INFO, logging.INFO, True),
        seconds=600.0,
        memory_limit=None,
        runs_project_code=True,
    )


@contextmanager
def _descriptors(tmp_path: Path) -> Iterator[None]:
    """Descriptors 1 and 2 on two files of *tmp_path*, and back."""
    kept = [os.dup(n) for n in (1, 2)]
    for n, name in ((1, "out"), (2, "err")):
        opened = os.open(tmp_path / name, os.O_WRONLY | os.O_CREAT)
        os.dup2(opened, n)
        os.close(opened)
    try:
        yield
    finally:
        for n, saved in zip((1, 2), kept, strict=True):
            os.dup2(saved, n)
            os.close(saved)


@pytest.mark.parametrize("text", [True, False], ids=["text-file", "other"])
def test_the_answer_is_alone_on_stdout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: bool
) -> None:
    with _descriptors(tmp_path):
        # Closed before descriptor 1 is given back.
        # pylint: disable-next=consider-using-with
        stdout: Any = open(1, "w", encoding="utf-8", closefd=False)  # noqa: SIM115
        monkeypatch.setattr(sys, "stdout", stdout if text else io.StringIO())
        light = mock.Mock(spec=run_packages_on_first_use)
        monkeypatch.setattr(_own_process_child, "run_packages_on_first_use", light)
        limited = mock.Mock(spec=limit_own_memory)
        monkeypatch.setattr(_own_process_child, "limit_own_memory", limited)
        asked = {**_asked(x="said"), "memory_limit": 9 if text else None}
        try:
            with warnings.catch_warnings():
                # The file that a process at its limit writes to stays open.
                warnings.simplefilter("ignore", ResourceWarning)
                _own_process_child.main(cast("Any", asked), light=text)
                faulthandler.cancel_dump_traceback_later()
        finally:
            stdout.close()
    assert light.call_count == int(text)
    assert limited.call_args_list == ([mock.call(9)] if text else [])
    out = (tmp_path / "out").read_bytes()
    assert out.startswith(_own_process_child.READY)
    found = json.loads(out[len(_own_process_child.READY) :])
    [(name, level, said, attrs)] = found.pop("records")
    assert (name, level, attrs) == ("other", logging.WARNING, {})
    assert said.startswith("said\nTraceback") and said.endswith("ValueError: why")
    assert found == {"value": None, "said": [], "internal": None}
    printed = (tmp_path / "err").read_bytes()
    assert printed.split() == ([b"on", b"stdout"] if text else [])


def test_an_internal_error_is_answered() -> None:
    before = log_levels()
    found = _own_process_child.answer(_asked(internal="a bug"))
    assert (found["internal"], found["value"]) == ("a bug", None)
    assert log_levels() == before


def test_a_record_below_the_level_here_is_not_said(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        caplog.handler.setLevel(logging.NOTSET)  # the logger's level is asked
        say_again([("other", n, str(n), {}) for n in (logging.INFO, logging.ERROR)])
    assert caplog.messages == [str(logging.ERROR)]


@pytest.mark.parametrize("optimize", [0, 2])
def test_the_options_of_this_interpreter_are_given_on(
    monkeypatch: pytest.MonkeyPatch, optimize: int
) -> None:
    flags = SimpleNamespace(
        dont_write_bytecode=bool(optimize), optimize=optimize, utf8_mode=1
    )
    stand_in = SimpleNamespace(
        executable="python",
        flags=flags,
        pycache_prefix="cache" if optimize else None,
        warnoptions=["error", "ignore::ResourceWarning"] if optimize else [],
    )
    monkeypatch.setattr(own_process, "sys", stand_in)
    command = own_process._command()  # pylint: disable=protected-access
    given = ["-B", "-OO", "-X", "pycache_prefix=cache"] if optimize else []
    warned = ["-W", "error", "-W", "ignore::ResourceWarning"] if optimize else []
    assert command[:-2] == ["python", "-I", *given, "-X", "utf8=1", *warned]


def test_without_a_temporary_directory_the_environment_is_this_ones(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stand_in = SimpleNamespace(mkdtemp=_raises(OSError("disk full")))
    monkeypatch.setattr(own_process, "tempfile", stand_in)
    environment = own_process._environment  # pylint: disable=protected-access
    with environment(own_temp=True) as given, environment(own_temp=False) as plain:
        assert given == plain
    assert tempfile.gettempdir()


def test_a_process_that_the_system_does_not_end_is_said_to_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    refused = bounded_run.NotStopped("still there")
    monkeypatch.setattr(bounded_run, "capture_started", _raises(refused))
    with pytest.raises(own_process.TooLongError) as raised:
        own_process.call_in_own_process("json:dumps", {}, 60.0, path=[])
    assert not raised.value.stopped


def test_a_process_without_a_stdin_is_asked_nothing() -> None:
    proc: Any = SimpleNamespace(stdin=None)
    own_process._feed(proc, b"asked")  # pylint: disable=protected-access
    assert proc.stdin is None


# --- the standard output while the project's code runs here ------------------


@pytest.mark.parametrize("missing", [None, 1, 2], ids=["none", "stdout", "stderr"])
def test_a_descriptor_that_is_not_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing: int | None
) -> None:
    """Without a standard error what is printed goes nowhere; without a
    standard output nothing is moved."""
    is_open = stdout_guard._is_open  # pylint: disable=protected-access
    assert not is_open(-1)
    monkeypatch.setattr(stdout_guard, "_is_open", lambda n: n != missing and is_open(n))
    monkeypatch.setattr(sys, "stdout", None)
    with _descriptors(tmp_path):
        with stdout_guard.printing_to_stderr():
            os.write(1, b"within")
        os.write(1, b"after")
    out = (tmp_path / "out").read_bytes()
    err = (tmp_path / "err").read_bytes()
    assert out == (b"withinafter" if missing == 1 else b"after")
    assert err == (b"within" if missing is None else b"")


@pytest.mark.parametrize("ends", ["\n", "\r\n"], ids=["posix", "windows"])
@pytest.mark.parametrize("written", ["\r", "\n", "\\", "x"], ids=repr)
def test_an_output_is_passed_on_in_linear_time(
    monkeypatch: pytest.MonkeyPatch, ends: str, written: str
) -> None:
    monkeypatch.setattr(_stderr_relay, "_LINE_END", ends)
    assert_linear_time(
        lambda text: _stderr_relay.pass_on(io.BytesIO(text.encode()), io.StringIO()),
        lambda n: written * n,
    )
