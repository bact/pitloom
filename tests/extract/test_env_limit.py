# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A listing of an environment past the time limit is an error: no SBOM.

See also: :mod:`tests.core.test_timed_run`.
"""

from __future__ import annotations

import logging
import subprocess
import sys

import pytest

from pitloom.extract import env, env_left_out

_LIMIT = "no answer within 120 seconds, the environment-listing limit"


def _times_out(command: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
    raise subprocess.TimeoutExpired(command, 120)


def test_pipdeptree_past_the_limit(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The environment is said all the same."""
    monkeypatch.setattr(env, "run_timed", _times_out)
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    monkeypatch.delenv("CONDA_PREFIX", raising=False)
    with caplog.at_level(logging.INFO), pytest.raises(RuntimeError, match=_LIMIT):
        env.read_environment()
    assert any(sys.executable in r.getMessage() for r in caplog.records)


def test_an_interpreter_past_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Not ``[]``, which would check nothing the listing leaves out."""
    monkeypatch.setattr(env_left_out, "run_timed", _times_out)
    with pytest.raises(RuntimeError, match=_LIMIT) as raised:
        env_left_out.search_path("python-x")
    assert "python-x" in str(raised.value)
