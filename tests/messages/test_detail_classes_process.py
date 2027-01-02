# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``DETAIL_EXC`` cases of the process that lists a project's files: one
that does not start, that runs no Pitloom, or that ends without an answer.
Each is the detail of the coded ``WARNING:`` of the file discovery. So is why
a version is not resolved there, of its own ``WARNING:``.

See also: tests/messages/test_detail_classes.py (the harness and the
meta-tests).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pitloom.core import own_process
from tests.messages.test_detail_classes import (
    Case,
    Env,
    Outcome,
    case_id,
    cli,
    make_env,
    prove,
)

pytestmark = [pytest.mark.platform, pytest.mark.own_process]

_FILE = "src/pitloom/core/own_process.py"


def _project(env: Env) -> Outcome:
    """``loom project`` on a Flit project."""
    root = env.tmp / "p"
    root.mkdir()
    (root / "demo.py").write_bytes(b'"""D."""\n__version__ = "1"\n')
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = []\nbuild-backend = "flit_core.buildapi"\n'
        b'[project]\nname = "demo"\nversion = "1"\ndescription = "d"\n'
    )
    return cli(env, "project", root, "--offline", "-o", env.tmp / "o.json")


def _frozen(env: Env) -> Outcome:
    """A program that is no Python interpreter."""
    env.monkeypatch.setattr(sys, "frozen", True, raising=False)
    return _project(env)


def _gone(env: Env) -> Outcome:
    """An interpreter that is no longer there."""
    env.monkeypatch.setattr(sys, "executable", str(env.tmp / "no-python"))
    return _project(env)


def _other(env: Env) -> Outcome:
    """A program that is not Pitloom."""
    env.monkeypatch.setattr(own_process, "_BOOT", "print('x')")
    return _project(env)


def _ended(env: Env) -> Outcome:
    """A process the system ended."""
    code = "import os; os.write(1, b'pitloom-answer\\n'); os._exit(9)"
    env.monkeypatch.setattr(own_process, "_BOOT", code)
    return _project(env)


def _large(env: Env) -> Outcome:
    """A process that holds too much memory."""
    env.monkeypatch.setattr(own_process, "held_bytes", lambda _pid: 1 << 40)
    return _project(env)


def _version(env: Env) -> Outcome:
    """A PDM version, read beside a pattern that may take long to match, from
    a file that is not there."""
    root = env.tmp / "p"
    root.mkdir()
    (root / "demo.py").write_bytes(b"")
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = []\nbuild-backend = "pdm.backend"\n'
        b'[project]\nname = "demo"\ndynamic = ["version"]\n'
        b'license-files = ["**/demo.py"]\n'
        b'[tool.pdm.version]\nsource = "file"\npath = "demo.py"\n'
    )
    return cli(env, "project", root, "--offline", "-o", env.tmp / "o.json")


def _not_started(function: str, trigger: object) -> Case:
    return Case(
        "NotStartedError",
        ("pitloom.core.own_process", "NotStartedError"),
        (_FILE, function),
        "detail",
        trigger,  # type: ignore[arg-type]
        code="file-discovery-unsafe",
    )


CASES = [
    _not_started("_command", _frozen),
    _not_started("_run", _gone),
    _not_started("call_in_own_process", _other),
    Case(
        "ProcessEndedError",
        ("pitloom.core.own_process", "ProcessEndedError"),
        (_FILE, "call_in_own_process"),
        "detail",
        _ended,
        code="file-discovery-unusable",
    ),
    Case(
        "ProcessEndedError",
        ("pitloom.core.own_process", "ProcessEndedError"),
        (_FILE, "_watch.look"),
        "detail",
        _large,
        code="file-discovery-unusable",
    ),
    Case(
        "_FailedInProcessError",
        ("pitloom.extract.project._pdm_version_process", "_FailedInProcessError"),
        (
            "src/pitloom/extract/project/_pdm_version_process.py",
            "_resolved",
        ),
        "detail",
        _version,
        code="dynamic-field-unusable",
    ),
]


@pytest.mark.parametrize("case", CASES, ids=[case_id(c) for c in CASES])
def test_a_detail_class_is_said_by_its_kind(
    case: Case,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    prove(case, make_env(tmp_path, monkeypatch, capsys, caplog))
