# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom env`` says once in every run, a failed one too, which environment it
describes.

See also: tests/extract/test_env_active.py (what is read of another one).
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_env_sbom
from pitloom.extract import env

pytestmark = pytest.mark.platform

_OWN = (
    "INFO: FILE={}: the Python Pitloom runs in, no other active environment "
    "found; its environment is described; to describe another, activate it and "
    "run again"
)
_OTHER = (
    "INFO: FILE={}: Python of the active environment, not the one Pitloom runs "
    "in; the active environment is described [environment-ambiguous]"
)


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
    monkeypatch: pytest.MonkeyPatch, python: str | None, outcome: object
) -> None:
    """``pipdeptree`` names *python* (or no interpreter) on stderr, then prints
    *outcome*, exits with an error (its code) or cannot be started."""
    stderr = b"" if python is None else f"(resolved python: {python})\n".encode()

    def run(argv: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        if "pipdeptree" not in argv:  # the search path of the interpreter
            return subprocess.CompletedProcess(argv, 0, b'["/nowhere"]')
        if isinstance(outcome, OSError):
            raise outcome
        if isinstance(outcome, int):
            raise subprocess.CalledProcessError(outcome, argv, stderr=stderr + b"no")
        assert isinstance(outcome, bytes)
        return subprocess.CompletedProcess(argv, 0, outcome, stderr)

    monkeypatch.setattr(subprocess, "run", run)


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
@pytest.mark.parametrize("named", [True, False], ids=["named", "not-named"])
@pytest.mark.parametrize("active", ["none", "own", "other"])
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
    _answers(monkeypatch, python if named and active != "none" else None, outcome)
    monkeypatch.setattr(sys, "argv", ["loom", "env", "--offline", "-o", "-"])
    assert main() == (1 if error else 0)
    out, err = capsys.readouterr()
    lines = err.splitlines()
    line = (_OTHER if active == "other" else _OWN).format(python)
    assert [one for one in lines if "FILE=" in one] == [line]
    assert bool(out) is not bool(error)
    assert python not in out and "own" + os.sep not in out
    if error:
        assert error in next(one for one in lines[lines.index(line) :] if "ERR" in one)


def test_the_library_says_it_through_logging(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _answers(monkeypatch, None, b"[]")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        generate_env_sbom(offline=True)
    said = [r for r in caplog.records if "is described" in r.getMessage()]
    assert [r.levelno for r in said] == [logging.INFO]
