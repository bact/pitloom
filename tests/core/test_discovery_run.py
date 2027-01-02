# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a listing in a process of its own is asked, what is said when it gives
no list, and what its answer leaves known here.

See also: test_discovery_child.py (that process's side), test_discovery_limit.py
(the time it has), ``models_wheel/test_models_wheel_time_limit.py`` (real ones).
"""

# pylint: disable=protected-access

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import _discovery_run
from pitloom.core._discovery_run import Listing, list_files
from pitloom.core._models_wheel_types import IncludedFile, failures_unsaid
from pitloom.core._project_code import ProjectCode
from pitloom.core.discovery_limit import (
    DiscoveryTimeoutError,
    file_list_limit,
    one_run,
    spent,
)
from pitloom.core.own_process import NotStartedError, TooLongError
from pitloom.core.unseen_payload import UnseenPayload, collecting

pytestmark = [pytest.mark.platform, pytest.mark.own_process]


def _listing(path: Path, code: ProjectCode = ProjectCode.UNUSED) -> Listing:
    return Listing("flit", path, code)


def _fails(monkeypatch: pytest.MonkeyPatch, error: Exception) -> dict[str, Any]:
    """Have the process give *error*; the options it was called with."""
    options: dict[str, Any] = {}

    def call(*_args: object, **given: object) -> object:
        options.update(given)
        raise error

    monkeypatch.setattr(_discovery_run, "call_in_own_process", call)
    return options


def _listed(**changes: Any) -> Any:
    """The answer of a listing that found nothing, but for *changes*."""
    nothing = {"failed": False, "not_read": None, "excluded": None, "outside": False}
    lists: dict[str, Any] = {"files": [], "refused": [], "carried": [], "absent": []}
    return {**nothing, **lists, **changes}


@pytest.mark.parametrize("code", [ProjectCode.UNUSED, ProjectCode.RUN])
@pytest.mark.parametrize("stopped", [True, False])
def test_a_listing_past_the_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    code: ProjectCode,
    stopped: bool,
) -> None:
    """The line names the whole limit, not what the run had left of it. Only
    what the project's own code writes is passed on as it is."""
    options = _fails(monkeypatch, TooLongError(stopped=stopped))
    with file_list_limit(10), one_run():
        spent(7)
        with pytest.raises(DiscoveryTimeoutError):
            list_files(_listing(tmp_path, code), list)
    assert options["runs_project_code"] is code.runs
    (line,) = caplog.messages
    assert "10-second" in line
    assert ("process is still running" in line) is not stopped


def test_without_a_process_it_is_listed_here_and_said(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """What the listing prints is not taken for the command's output."""
    found = [IncludedFile("a.py", "a.py")]

    def here() -> list[IncludedFile]:
        print("from the listing")
        return found

    _fails(monkeypatch, NotStartedError("no process"))
    assert list_files(_listing(tmp_path), here) is found
    out, err = capsys.readouterr()
    assert out == "" and "from the listing" in err
    (line,) = caplog.messages
    assert "no process" in line


def test_a_failure_is_said_there_only_where_it_is_here(tmp_path: Path) -> None:
    listing = _listing(tmp_path)
    assert _discovery_run._asked(listing)["says_failure"]
    with failures_unsaid():
        assert not _discovery_run._asked(listing)["says_failure"]


@pytest.mark.parametrize("files", [None, []], ids=["gave-up", "none"])
def test_a_list_without_files_is_not_one_given_up(files: list[Any] | None) -> None:
    assert _discovery_run._taken(_listed(files=files)) == files


def test_what_the_listing_put_on_the_path_is_put_on_it_here_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "path", ["a"])
    for _ in range(2):
        _discovery_run._taken(_listed(carried=["a", "b"]))
    assert sys.path == ["a", "b"]


@pytest.mark.parametrize(
    ("before", "listed"), [(False, False), (False, True), (True, False)]
)
def test_a_file_outside_the_clone_stays_known(before: bool, listed: bool) -> None:
    """One of an earlier listing too."""
    unseen = UnseenPayload()
    unseen.outside = before
    with collecting(unseen):
        _discovery_run._taken(_listed(outside=listed))
    assert unseen.outside is (before or listed)
