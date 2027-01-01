# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom env`` says once, also in a run whose listing fails, which environment
it describes.

See also: tests/extract/test_env_active.py (what is read of another one).
"""

from __future__ import annotations

import errno
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_env_sbom
from pitloom.extract import env, env_left_out

pytestmark = pytest.mark.platform

_OWN = (
    "INFO: FILE={}: the Python Pitloom runs in; its environment is described; to "
    "describe another, activate that one alone and run again"
)
_OTHER = (
    "INFO: FILE={}: Python of the active environment, not the one Pitloom runs "
    "in; the active environment is described [environment-ambiguous]"
)

_PASSED_OVER = (
    "WARNING: DIR={}: {} names it as the active environment, but it holds no "
    "Python; passed over [environment-unreadable/no-python]"
)


_GONE = (
    "ERROR: loom env: DIR={}: {} names it as the active environment, but {}; "
    "no environment described [environment-unreadable]"
)


def _patch_runs(monkeypatch: pytest.MonkeyPatch, run: object) -> None:
    """Have *run* stand for every program the environment is asked by."""
    monkeypatch.setattr(env, "run_timed", run)
    monkeypatch.setattr(env_left_out, "run_timed", run)


def _environment(folder: Path) -> str:
    python = folder / env.INTERPRETERS[0]
    python.parent.mkdir(parents=True)
    python.write_bytes(b"")
    return str(python)


@pytest.fixture(autouse=True)
def _none_active(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    monkeypatch.delenv("CONDA_PREFIX", raising=False)


@pytest.fixture(name="other")
def _other(tmp_path: Path) -> str:
    return _environment(tmp_path / "other")


def _answers(
    monkeypatch: pytest.MonkeyPatch,
    python: str | None,
    outcome: object,
    told: object = None,
) -> list[list[str]]:
    """``pipdeptree`` names *python* (or no interpreter) on stderr, then prints
    *outcome*, exits with an error (its code) or cannot be started; *told* is its
    outcome with ``--python``, when another. Return the listings asked for."""
    asked: list[list[str]] = []
    stderr = b"" if python is None else f"(resolved python: {python})\n".encode()

    def run(argv: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        if "pipdeptree" not in argv:  # the search path of the interpreter
            return subprocess.CompletedProcess(argv, 0, b'["/nowhere"]')
        asked.append(argv)
        now = outcome if told is None or "--python" not in argv else told
        if isinstance(now, OSError):
            raise now
        if isinstance(now, int):
            raise subprocess.CalledProcessError(now, argv, stderr=stderr + b"no")
        assert isinstance(now, bytes)
        return subprocess.CompletedProcess(argv, 0, now, stderr)

    _patch_runs(monkeypatch, run)
    return asked


def _run(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str, list[str]]:
    monkeypatch.setattr(sys, "argv", ["loom", "env", "--offline", "-o", "-"])
    status = main()
    out, err = capsys.readouterr()
    return status, out, err.splitlines()


@pytest.mark.parametrize(
    ("outcome", "error"),
    [
        (b"[]", ""),
        (b"no JSON", "output is not JSON"),
        (b"{}", "is not its --json list"),
        (3, "exited with code 3"),
        (PermissionError(13, "denied"), "could not run"),
    ],
    ids=["read", "not-json", "not-a-list", "exit", "not-started"],
)
@pytest.mark.parametrize(
    ("active", "named"),
    [("none", False), ("own", True), ("own", False), ("other", True), ("other", False)],
    ids=["none", "own-named", "own", "other-named", "other"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_every_run_says_once_which_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    other: str,
    outcome: object,
    error: str,
    named: bool,
    active: str,
) -> None:
    """Before the error, if any; stdout holds the SBOM alone."""
    python = other if active == "other" else _environment(tmp_path / "own")
    if active != "other":
        monkeypatch.setattr(sys, "executable", python)
    if active != "none":
        monkeypatch.setenv("VIRTUAL_ENV", str(Path(python).parent.parent))
    asked = _answers(monkeypatch, python if named else None, outcome)
    status, out, lines = _run(monkeypatch, capsys)
    assert status == (1 if error else 0)
    line = (_OTHER if active == "other" else _OWN).format(python)
    assert [one for one in lines if "FILE=" in one] == [line]
    assert bool(out) is not bool(error)
    assert json.dumps(python)[1:-1] not in out
    again = active == "other" and not named and isinstance(outcome, bytes)
    assert len(asked) == (2 if again else 1)
    if error:
        assert error in next(one for one in lines[lines.index(line) :] if "ERR" in one)


@pytest.mark.parametrize(
    ("told", "error"),
    [(3, "exited with code 3"), (PermissionError(13, "denied"), "could not run")],
    ids=["exit", "not-started"],
)
def test_it_is_said_before_the_second_listing_fails(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    other: str,
    told: object,
    error: str,
) -> None:
    monkeypatch.setenv("VIRTUAL_ENV", str(Path(other).parent.parent))
    _answers(monkeypatch, None, b"[]", told)
    status, _out, lines = _run(monkeypatch, capsys)
    assert (status, lines[0]) == (1, _OTHER.format(other))
    assert error in lines[1] and lines[1].endswith("[environment-unreadable]")


def test_a_failed_listing_that_names_its_python_is_believed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    other: str,
) -> None:
    """Over the variable."""
    monkeypatch.setenv("VIRTUAL_ENV", str(Path(other).parent.parent))
    named = _environment(tmp_path / "named")
    _answers(monkeypatch, named, 3)
    assert _run(monkeypatch, capsys)[2][0] == _OTHER.format(named)


def test_pitlooms_own_under_another_name_is_its_own(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    other: str,
) -> None:
    """Another environment (``CONDA_PREFIX``) after it does not count."""
    own = _environment(tmp_path / "own")
    spelt = os.path.join(os.path.dirname(own), "python-of-pitloom")
    monkeypatch.setattr(sys, "executable", spelt)
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path / "own"))
    monkeypatch.setenv("CONDA_PREFIX", str(Path(other).parent.parent))
    _answers(monkeypatch, None, b"[]")
    status, _out, lines = _run(monkeypatch, capsys)
    assert (status, lines[0]) == (0, _OWN.format(own))


def test_a_python_that_does_not_know_its_path_is_not_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "executable", "")
    _answers(monkeypatch, None, PermissionError(13, "denied"))
    status, _out, lines = _run(monkeypatch, capsys)
    assert (status, len(lines)) == (1, 1)
    assert "could not run pipdeptree" in lines[0]
    assert lines[0].endswith("[environment-unreadable]")


def test_the_library_says_it_through_logging(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _answers(monkeypatch, None, b"[]")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        generate_env_sbom(offline=True)
    said = [r for r in caplog.records if "is described" in r.getMessage()]
    assert [r.levelno for r in said] == [logging.INFO]


@pytest.mark.parametrize("variable", ["VIRTUAL_ENV", "CONDA_PREFIX"])
def test_an_environment_without_a_python_is_named(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variable: str,
) -> None:
    folder = tmp_path / "broken"
    folder.mkdir()
    own = _environment(tmp_path / "own")
    monkeypatch.setattr(sys, "executable", own)
    monkeypatch.setenv(variable, str(folder))
    _answers(monkeypatch, None, b"[]")
    status, _out, lines = _run(monkeypatch, capsys)
    assert (status, lines[:2]) == (
        0,
        [_PASSED_OVER.format(folder, variable), _OWN.format(own)],
    )


@pytest.mark.parametrize("before", [False, True], ids=["alone", "after-another"])
@pytest.mark.parametrize("kind", ["gone", "file", "under-a-file"])
@pytest.mark.parametrize("variable", ["VIRTUAL_ENV", "CONDA_PREFIX"])
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_no_other_is_described_for_one_that_is_gone(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    other: str,
    variable: str,
    kind: str,
    before: bool,
) -> None:
    """Neither Pitloom's own nor the one ``CONDA_PREFIX`` names, and nothing is
    asked of ``pipdeptree``."""
    folder = tmp_path / "broken"
    why = "there is no such directory"
    if kind == "file":
        folder.write_bytes(b"")
        why = "it is not a directory"
    elif kind == "under-a-file":
        # Windows calls this no such directory.
        folder.write_bytes(b"")
        folder = folder / "venv"
        if os.name != "nt":
            why = f"it cannot be looked at ({os.strerror(errno.ENOTDIR)})"
    empty = tmp_path / "empty"
    empty.mkdir()
    if variable == "VIRTUAL_ENV":
        monkeypatch.setenv("CONDA_PREFIX", str(Path(other).parent.parent))
    elif before:
        monkeypatch.setenv("VIRTUAL_ENV", str(empty))
    monkeypatch.setenv(variable, str(folder))
    asked = _answers(monkeypatch, None, b"[]")
    status, out, lines = _run(monkeypatch, capsys)
    assert (status, out, asked) == (1, "", [])
    assert lines[-1] == _GONE.format(folder, variable, why)
    passed_over = variable == "CONDA_PREFIX" and before
    assert lines[:-1] == (
        [_PASSED_OVER.format(empty, "VIRTUAL_ENV")] if passed_over else []
    )


def test_the_next_one_is_described(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    other: str,
) -> None:
    """Also when ``pipdeptree`` names it; one not looked at is not named."""
    broken = str(tmp_path / "broken")
    os.mkdir(broken)
    monkeypatch.setenv("VIRTUAL_ENV", broken)
    monkeypatch.setenv("CONDA_PREFIX", str(Path(other).parent.parent))
    _answers(monkeypatch, other, b"[]")
    lines = _run(monkeypatch, capsys)[2]
    assert lines[:2] == [
        _PASSED_OVER.format(broken, "VIRTUAL_ENV"),
        _OTHER.format(other),
    ]
    monkeypatch.setenv("VIRTUAL_ENV", str(Path(other).parent.parent))
    monkeypatch.setenv("CONDA_PREFIX", broken)
    assert not [one for one in _run(monkeypatch, capsys)[2] if "passed over" in one]


def test_a_folder_where_the_python_is_expected_is_not_passed_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``pipdeptree`` tries whatever is there, and fails."""
    python = tmp_path / "odd" / env.INTERPRETERS[0]
    python.mkdir(parents=True)
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path / "odd"))
    _answers(monkeypatch, None, 1)
    status, _, lines = _run(monkeypatch, capsys)
    assert status == 1
    assert lines[0] == _OTHER.format(python)
    assert not any("passed over" in line for line in lines)


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps a current directory")
@pytest.mark.parametrize("variable", ["VIRTUAL_ENV", "CONDA_PREFIX"])
def test_a_relative_environment_in_a_directory_that_is_gone(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variable: str,
) -> None:
    """What it holds is not known: no line says that it has no Python."""
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()
    monkeypatch.setenv(variable, "other")
    status, _, (line,) = _run(monkeypatch, capsys)
    assert status == 1
    assert line.startswith("ERROR: loom env: DIR=.: could not read for resolving")
