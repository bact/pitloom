# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Git that does not answer within the time limit: one ``WARNING:`` names the
limit, and nothing is taken from another source in the answer's place.

See also: :mod:`tests.core.test_vcs_ask`, :mod:`tests.core.test_timed_run`.
"""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import Any, NoReturn

import pytest

from pitloom.core import _models_wheel_poetry, discovery_limit, vcs_ask
from pitloom.core._project_code import ProjectCode
from pitloom.core.discovery_limit import (
    DiscoveryTimeoutError,
    FileListNotReadError,
)
from pitloom.extract.project import _pdm_version_process, pdm
from pitloom.extract.project.pyproject import read_pyproject
from tests._git_http_server import git

pytestmark = pytest.mark.platform

_CAP = "larger than the 120-second version-control-query cap"
_PDM = """\
[build-system]
requires = ["pdm-backend"]
build-backend = "pdm.backend"
[project]
name = "demo"
dynamic = ["version"]
[tool.pdm.version]
source = "scm"
"""


def _times_out(*_args: object, **_kwargs: object) -> NoReturn:
    raise subprocess.TimeoutExpired("git", 120)


def _fails(*_args: object, **_kwargs: object) -> NoReturn:
    raise subprocess.CalledProcessError(1, "git")


@pytest.fixture(name="project")
def _project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A PDM project whose version a file of its own also states."""
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "__about__.py").write_bytes(b'__version__ = "9.9"\n')
    (tmp_path / "pyproject.toml").write_text(_PDM, encoding="utf-8")
    git(tmp_path, "init", "-q")
    return tmp_path


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if _CAP in r.getMessage()]


@pytest.mark.parametrize("quiet", [False, True])
def test_no_version_is_guessed_where_git_does_not_answer(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    quiet: bool,
) -> None:
    monkeypatch.setattr(vcs_ask, "run_timed", _times_out)
    with caplog.at_level(logging.WARNING), discovery_limit.one_run():
        metadata, _config = read_pyproject(project / "pyproject.toml", quiet=quiet)
        read_pyproject(project / "pyproject.toml", quiet=quiet)
    assert metadata.version is None
    said = _said(caplog)  # once in a run, however often it reads; not when quiet
    assert [s.endswith("; version not recorded") for s in said] == [True] * (not quiet)


def test_each_folder_and_outcome_of_a_run_has_a_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    told = [(tmp_path / name, what) for name in "ab" for what in ("one", "two")]
    with discovery_limit.one_run():
        for folder, outcome in told * 2:
            vcs_ask.say_unanswered(folder, outcome)
    said = [(str(folder), outcome) for folder, outcome in told]
    assert len(caplog.messages) == len(said)
    for line, (shown, outcome) in zip(caplog.messages, said, strict=True):
        assert shown in line and line.endswith(f"; {outcome}")


@pytest.mark.parametrize("source", ["scm", "file"])
def test_a_discovery_past_its_limit_guesses_no_scm_version(
    project: Path, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    def past(*_args: object, **_kwargs: object) -> NoReturn:
        raise DiscoveryTimeoutError(1, pitloom_code="over-cap")

    monkeypatch.setattr(pdm, "resolved", past)
    data = {"tool": {"pdm": {"version": {"source": source, "path": "demo/x"}}}}
    (project / "demo" / "x").write_bytes(b"")
    found = pdm.resolve_pdm_dynamic_version(project, data, ["version"])
    assert found == (None, pdm.PDM_UNANSWERED if source == "scm" else None)


def test_the_process_of_its_own_says_that_git_did_not_answer(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = {
        "project_dir": str(project),
        "source": "scm",
        "settings": {"source": "scm"},
        "code": ProjectCode.LEFT_OUT.value,
    }
    monkeypatch.setattr(vcs_ask, "run_timed", _times_out)
    answered = _pdm_version_process.resolve_asked(asked)
    monkeypatch.setattr(
        _pdm_version_process, "call_in_own_process", lambda *_a, **_k: answered
    )
    with pytest.raises(vcs_ask.RepositoryUnansweredError):
        _pdm_version_process.resolved_once(
            logging.getLogger("pitloom"),
            project,
            "scm",
            {"source": "scm"},
            ProjectCode.LEFT_OUT,
            over_limit="x",
            quiet=False,
        )


def test_poetry_lists_no_file_where_git_does_not_say_what_it_ignores(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    (project / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\ndescription = "d"\n'
        '[build-system]\nrequires = ["poetry-core"]\n'
        'build-backend = "poetry.core.masonry.api"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(vcs_ask, "run_timed", _times_out)
    with pytest.raises(FileListNotReadError), caplog.at_level(logging.WARNING):
        _models_wheel_poetry.discover(project, code=ProjectCode.LEFT_OUT)
    (said,) = _said(caplog)
    assert said.endswith("; file list not read")


def test_no_tracked_file_is_listed_where_git_does_not_answer(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(vcs_ask, "run_timed", _fails)
    assert vcs_ask.tracked_files(project) is None
    assert not caplog.records
    monkeypatch.setattr(vcs_ask, "run_timed", _times_out)
    with caplog.at_level(logging.WARNING):
        with pytest.raises(vcs_ask.RepositoryUnansweredError):
            vcs_ask.tracked_files(project)
    (said,) = _said(caplog)
    assert said.endswith("; file list not read")


@pytest.mark.parametrize("said", [0, 1])
def test_pdm_backend_gets_the_answers_of_its_own_call(
    project: Path, monkeypatch: pytest.MonkeyPatch, said: int
) -> None:
    """Without the user's variables for Git, but those naming a program, and in
    the language that pdm-backend reads."""
    given: dict[str, Any] = {}

    def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        given.update(kwargs, command=command)
        return subprocess.CompletedProcess(command, said, b" out\n", b"\xff\n")

    monkeypatch.setattr(vcs_ask, "run_timed", run)
    monkeypatch.setenv("GIT_DIR", "elsewhere")
    monkeypatch.setenv("GIT_SSH", "ssh")
    monkeypatch.setenv("LC_ALL", "fr_FR.UTF-8")
    if said:
        monkeypatch.delenv("PYTHONPATH", raising=False)
    else:
        monkeypatch.setenv("PYTHONPATH", "a/x-build-env-y/b")
    # pylint: disable-next=protected-access
    answer = vcs_ask._timed_call(["git"], project, {"A": "1"})
    assert answer == (said, "out", "\udcff")
    env = given["env"]
    assert "GIT_DIR" not in env and env["GIT_SSH"] == "ssh" and env["A"] == "1"
    assert (env["LC_ALL"], env["LANG"], env["HGPLAIN"]) == ("C", "", "1")
    assert env.get("PYTHONPATH") == (None if said else "")
    assert given["check"] is False


def test_a_timeout_of_the_project_s_own_code_is_not_git_s(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Where the project's code runs, a program it starts may time out: the
    resolution failed, and the version is read from elsewhere."""
    monkeypatch.setattr(pdm, "resolved", _times_out)
    monkeypatch.setattr(pdm, "resolved_once", _times_out)
    data = {"tool": {"pdm": {"version": {"source": "scm"}}}}
    with caplog.at_level(logging.WARNING):
        found = pdm.resolve_pdm_dynamic_version(
            project, data, ["version"], allow_build=True
        )
    assert found == (None, None)
    assert not _said(caplog)
    assert "PDM dynamic version not resolved" in caplog.text


@pytest.mark.parametrize(
    ("error", "raised"),
    [
        (subprocess.TimeoutExpired("git", 120), vcs_ask.RepositoryTimeoutError),
        (NotADirectoryError("x"), NotADirectoryError),
        (OSError("x"), OSError),
    ],
    ids=["timeout", "not-a-directory", "other"],
)
@pytest.mark.parametrize("winerror", [None, 267], ids=["posix", "msys2"])
def test_what_pdm_backend_gets_when_a_program_does_not_run(
    error: Exception,
    raised: type[Exception],
    winerror: int | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.version import scm

    def fails(*_args: object, **_kwargs: object) -> NoReturn:
        if winerror is not None:
            error.winerror = winerror  # type: ignore[attr-defined]
        raise error

    monkeypatch.setattr(vcs_ask, "run_timed", fails)
    monkeypatch.setattr(vcs_ask, "path_lookup", lambda _name: "/x/git")
    if winerror == 267 and isinstance(error, NotADirectoryError):
        raised = subprocess.SubprocessError
    with vcs_ask.ask_for_pdm(), pytest.raises(raised) as caught:
        # pylint: disable-next=protected-access
        scm._subprocess_call(["git", "rev-parse", "HEAD"])
    if raised is subprocess.SubprocessError:
        assert "unsupported MSYS2 git binary at git." in str(caught.value)


@pytest.mark.parametrize(
    "error",
    [subprocess.TimeoutExpired("git", 120), NotADirectoryError("x")],
    ids=["timeout", "not-a-directory"],
)
def test_what_another_caller_of_pdm_backend_gets_is_unchanged(
    error: Exception, monkeypatch: pytest.MonkeyPatch
) -> None:
    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.version import scm

    def fails(*_args: object) -> NoReturn:
        raise error

    monkeypatch.setattr(scm, "_subprocess_call", fails)
    with vcs_ask.ask_for_pdm():
        pass
    with pytest.raises(type(error)) as caught:
        # pylint: disable-next=protected-access
        scm._subprocess_call(["git", "rev-parse", "HEAD"])
    assert caught.value is error


def test_a_timeout_in_the_resolution_s_own_code_is_a_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def times_out(*_args: object) -> NoReturn:
        raise subprocess.TimeoutExpired("project-tool", 1)

    monkeypatch.setattr(pdm, "resolved", times_out)
    asked = {
        "project_dir": str(tmp_path),
        "source": "scm",
        "settings": {},
        "code": ProjectCode.UNUSED.value,
    }
    answer = _pdm_version_process.resolve_asked(asked)
    assert list(answer) == ["failed"]


@pytest.mark.parametrize("slow", [1, 2], ids=["first-read", "second-read"])
def test_git_s_limit_is_said_once_whichever_read_meets_it(
    slow: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls: list[object] = []

    def answers(*_args: object) -> tuple[str, dict[str, object]]:
        calls.append(None)
        if len(calls) == slow:
            raise vcs_ask.RepositoryTimeoutError("git", 1, pitloom_code="over-cap")
        return "1.2", {}

    monkeypatch.setattr(pdm, "resolved", answers)
    data = {"tool": {"pdm": {"version": {"source": "scm"}}}}
    with discovery_limit.one_run():
        found = [
            pdm.resolve_pdm_dynamic_version(
                tmp_path, data, ["version"], quiet=quiet, allow_build=False
            )
            for quiet in (False, True)
        ]
    # The first read's answer is the run's: a later one is not asked.
    assert len(calls) == 1
    assert found[0] == found[1]
    assert len(_said(caplog)) == int(slow == 1)
