# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What poetry-core logs during file discovery reaches stderr only as a
tagged ``pitloom`` record (:mod:`pitloom.core._models_wheel_poetry_relay`).

See also: tests/core/models_wheel/test_models_wheel_poetry.py (discovery).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import pitloom
from pitloom.core import _models_wheel_poetry_relay as relay
from pitloom.core._models_wheel_poetry import discover
from pitloom.messages import RELAY_PREFIXES

_FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "fixtures"
    / "real-world-locks"
    / "poetry"
    / "pastel-0.2.1"
)
_SRC = Path(pitloom.__file__).resolve().parents[1]
_PREFIX = "poetry-core: "
_DEPRECATED = 'The "poetry.dev-dependencies" section is deprecated'


def test_prefix_is_a_known_relay_prefix() -> None:
    assert _PREFIX in RELAY_PREFIXES


def test_relay_logs_each_nonblank_line_as_a_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level("DEBUG", logger=relay.__name__):
        relay.relay_stderr_text("one\n\n  \ntwo\n", dropped=3)
    assert [(r.levelname, r.getMessage()) for r in caplog.records] == [
        ("WARNING", _PREFIX + "one"),
        ("WARNING", _PREFIX + "two"),
        ("DEBUG", "poetry-core: 3 more characters not kept"),
    ]


def test_discovery_relays_what_poetry_core_writes_to_stderr(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``logging.lastResort`` writes poetry-core's logged warning bare to
    ``sys.stderr``; the pytest capture handlers make the real logger skip
    it, so the write is made directly."""

    def fail(_self: object, _path: object) -> None:
        sys.stderr.write(_DEPRECATED + " and more.\n")
        raise ValueError("boom")

    monkeypatch.setattr("poetry.core.factory.Factory.create_poetry", fail)
    assert discover(_FIXTURE) is None
    texts = [r.getMessage() for r in caplog.records if r.name == relay.__name__]
    assert texts == [_PREFIX + _DEPRECATED + " and more."]
    assert _DEPRECATED not in capsys.readouterr().err


def test_a_thread_that_is_not_capturing_still_writes_to_stderr(
    capsys: pytest.CaptureFixture[str],
) -> None:
    done = threading.Event()

    def write() -> None:
        sys.stderr.write("other thread\n")
        done.set()

    with relay.relay_poetry_core_output():
        thread = threading.Thread(target=write)
        thread.start()
        assert done.wait(10)
        thread.join()
    assert "other thread" in capsys.readouterr().err


def test_cli_stderr_has_no_untagged_line(tmp_path: Path) -> None:
    project = tmp_path / "pastel"
    shutil.copytree(_FIXTURE, project)
    result = subprocess.run(
        [sys.executable, "-m", "pitloom", "project", str(project), "-o", "-"],
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(_SRC)},
        check=False,
        timeout=300,
    )
    lines = result.stderr.decode("utf-8").splitlines()
    assert [ln for ln in lines if _DEPRECATED in ln] == [
        "WARNING: " + _PREFIX + _DEPRECATED + " and will be removed in a future "
        'version. Use "poetry.group.dev.dependencies" instead.'
    ]
    assert all(ln.startswith(("ERROR: ", "WARNING: ", "INFO: ")) for ln in lines if ln)
