# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PDM's version is resolved in its own process once in a run.

See also: test_pdm.py (what is resolved).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import discovery_limit
from pitloom.core._project_code import ProjectCode
from pitloom.core.own_process import TooLongError
from pitloom.extract.project import _pdm_version_process, pdm

_LOG = logging.getLogger("pitloom.tests.pdm")


def _resolve(root: Path, settings: dict[str, Any], quiet: bool) -> str:
    try:
        return _pdm_version_process.resolved_once(
            _LOG,
            root,
            "file",
            settings,
            ProjectCode.UNUSED,
            over_limit="version not recorded",
            quiet=quiet,
        )[0]
    except discovery_limit.DiscoveryTimeoutError:
        return "stopped"


@pytest.mark.parametrize(
    "quiet",
    [(False, True), (True, False), (False, False), (True, True)],
    ids=["loud-first", "quiet-first", "loud", "quiet"],
)
@pytest.mark.parametrize("stopped", [False, True], ids=["found", "stopped"])
def test_one_resolution_in_a_run(
    stopped: bool,
    quiet: tuple[bool, bool],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls: list[object] = []

    def answers(*args: object, **_options: object) -> Any:
        calls.append(args)
        if stopped:
            raise TooLongError(stopped=True)
        return {"version": "1.2", "options": {}}

    monkeypatch.setattr(_pdm_version_process, "call_in_own_process", answers)

    with discovery_limit.one_run():
        found = [_resolve(tmp_path, {}, one) for one in quiet]
    assert found == ["stopped" if stopped else "1.2"] * 2
    assert len(calls) == 1
    assert len(caplog.records) == int(stopped and not all(quiet))


def test_other_settings_in_a_run_are_resolved_anew(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def answers(_name: str, asked: Any, *_args: object, **_options: object) -> Any:
        return {"version": asked["settings"]["v"], "options": {}}

    monkeypatch.setattr(_pdm_version_process, "call_in_own_process", answers)
    with discovery_limit.one_run():
        assert [_resolve(tmp_path, {"v": v}, False) for v in "12"] == ["1", "2"]


@pytest.mark.parametrize("stopped", [False, True])
def test_a_process_that_did_not_end_is_said_to_run(
    stopped: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def answers(*_args: object, **_options: object) -> Any:
        raise TooLongError(stopped=stopped)

    monkeypatch.setattr(_pdm_version_process, "call_in_own_process", answers)
    assert _resolve(tmp_path, {}, False) == "stopped"
    assert ("process is still running" in caplog.text) is not stopped


@pytest.mark.parametrize("own_process", [False, True], ids=["here", "own"])
def test_a_failure_is_the_answer_of_the_whole_run(
    own_process: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[object] = []

    def fails(*args: object, **_options: object) -> Any:
        calls.append(args)
        if len(calls) == 1:
            raise OSError("once")
        return ("1.2", {})

    monkeypatch.setattr(_pdm_version_process, "call_in_own_process", fails)
    monkeypatch.setattr(pdm, "resolved", fails)
    with discovery_limit.one_run():
        for quiet in (True, False):
            with pytest.raises(OSError, match="once"):
                _pdm_version_process.resolved_once(
                    _LOG,
                    tmp_path,
                    "file",
                    {},
                    ProjectCode.UNUSED,
                    own_process=own_process,
                    over_limit="version not recorded",
                    quiet=quiet,
                )
    assert len(calls) == 1
