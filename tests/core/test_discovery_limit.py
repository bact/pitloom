# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One limit on file discovery for all steps of a run, a new one for each run.

See also: ``tests/core/models_wheel/test_models_wheel_time_limit.py`` (a real
listing past it).
"""

from __future__ import annotations

import math
import re
import sys
import threading
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_project_sbom
from pitloom.core import _discovery_run, discovery_limit
from pitloom.core._project_code import ProjectCode
from pitloom.core.discovery_limit import (
    Allowed,
    Run,
    file_list_limit,
    first_in_run,
    kept_in_run,
    one_run,
    renew_run,
    spent,
    time_allowed,
)
from pitloom.core.internal_error import InternalError
from pitloom.core.own_process import TooLongError, call_in_own_process


def _step(seconds: float) -> float:
    """What a step may take that then takes *seconds*."""
    allowed = time_allowed().seconds
    spent(seconds)
    return allowed


def test_the_steps_of_a_run_share_a_limit_that_the_next_run_has_anew() -> None:
    with file_list_limit(10):
        for _run in range(2):
            with one_run():
                assert _step(7) == 10
                with one_run():  # a call within the run
                    assert _step(7) == 3
                assert time_allowed() == Allowed(0, 10)
        assert _step(7) == 10 and _step(7) == 10  # out of a run
    assert time_allowed().limit == discovery_limit.FILE_LIST_SECONDS == 120


def test_a_limit_given_within_a_run_holds_in_its_block() -> None:
    with file_list_limit(10), one_run():
        spent(4)
        with file_list_limit(5):
            assert time_allowed() == Allowed(5, 5)
        assert time_allowed() == Allowed(6, 10)


def test_a_step_that_raises_is_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter([100.0, 104.0])
    monkeypatch.setattr(discovery_limit, "monotonic", lambda: next(clock))
    with file_list_limit(10), one_run():
        with pytest.raises(KeyError), discovery_limit.spending():
            raise KeyError
        assert time_allowed().seconds == 6


def test_a_thread_has_its_own_run() -> None:
    found: list[float] = []

    def other() -> None:
        with file_list_limit(10), one_run():
            found.append(_step(1))

    with file_list_limit(10), one_run():
        spent(9)
        thread = threading.Thread(target=other)
        thread.start()
        thread.join()
        assert found == [10] and _step(0) == 1


@pytest.mark.parametrize(("used", "left"), [(9, 10), (10, 0)], ids=["left", "used-up"])
def test_the_next_target_has_the_limit_anew_unless_it_was_used_up(
    used: float, left: float
) -> None:
    with file_list_limit(10), one_run():
        spent(used)
        kept_in_run()["k"] = 1
        renew_run()
        assert time_allowed().seconds == left and kept_in_run() == {"k": 1}
    renew_run()  # out of a run, nothing
    assert not kept_in_run()


def test_a_run_goes_on_in_the_next_call_it_is_given_to() -> None:
    with file_list_limit(10):
        shared = Run()
        with one_run(shared):
            spent(9)
            assert first_in_run("k") and not first_in_run("k")
        with one_run(shared):
            assert time_allowed().seconds == 1 and not first_in_run("k")
        with one_run(), one_run(shared):  # the outer run is the one
            assert time_allowed().seconds == 10 and first_in_run("k")
    assert first_in_run("k") and first_in_run("k")  # out of a run, always


@pytest.mark.parametrize("seconds", [0, -1.0, math.nan])
def test_a_limit_that_is_none_is_refused(seconds: float) -> None:
    with pytest.raises(InternalError), file_list_limit(seconds):
        pass


def test_no_time_left_starts_no_process(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("pitloom.core.bounded_run.start", None)
    with pytest.raises(TooLongError):
        call_in_own_process("x:y", {}, 0.0, path=[])


@pytest.mark.parametrize(
    ("build", "seconds", "left"),
    [(None, 10, 6), (5, 10, 6), (10, 10, 6), (30, 30, 10)],
    ids=["no-build", "shorter", "equal", "longer"],
)
def test_a_build_the_user_allowed_has_its_own_limit(
    build: int | None, seconds: float, left: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = iter([100.0, 104.0])
    monkeypatch.setattr(discovery_limit, "monotonic", lambda: next(clock))
    listing = _discovery_run.Listing("pdm", Path(), ProjectCode.RUN_IN_BUILD, build)
    with file_list_limit(10), one_run():
        # pylint: disable-next=protected-access
        with _discovery_run._time_for(listing) as allowed:
            assert allowed == Allowed(seconds, seconds)
        assert time_allowed().seconds == left


def _command(project: Path, out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    argv = ["loom", "project", str(project), "--offline", "-o", str(out)]
    monkeypatch.setattr(sys, "argv", argv)
    assert main() == 0


def _library(project: Path, out: Path, _monkeypatch: pytest.MonkeyPatch) -> None:
    generate_project_sbom(project, output_path=out, offline=True)


@pytest.mark.parametrize("surface", [_command, _library], ids=["cli", "library"])
def test_each_call_of_a_surface_is_one_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    surface: Callable[[Path, Path, pytest.MonkeyPatch], None],
) -> None:
    """The metadata and the listing of two calls: each call shares, no more."""
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/__init__.py").write_bytes(b"")
    (tmp_path / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = []\nbuild-backend = "hatchling.build"\n'
        b'[project]\nname = "pkg"\nversion = "1"\nlicense-files = ["**/x"]\n'
    )
    allowed: list[float] = []

    def call(
        function: str, _argument: object, seconds: float, **_options: object
    ) -> object:
        allowed.append(seconds)
        spent(100)
        if function.endswith(":refusal"):
            return [None, None]
        raise TooLongError(stopped=True)

    for module in (
        "pitloom.core._discovery_run",
        "pitloom.extract.project._license_files_check",
    ):
        monkeypatch.setattr(f"{module}.call_in_own_process", call)
    monkeypatch.setattr(_discovery_run, "needs_process", lambda _code: True)
    for name in ("a", "b"):
        surface(tmp_path, tmp_path / f"{name}.json", monkeypatch)
    assert [round(seconds, 1) for seconds in allowed[::2]] == [120, 120]
    assert len(allowed) == 4 and all(19 < seconds <= 20 for seconds in allowed[1::2])


def test_the_pages_that_name_the_limit_name_this_one() -> None:
    root = Path(__file__).resolve().parents[2]
    named = {}
    for name in ("docs/allow-build.md", "docs/git-urls-behaviour.md"):
        text = (root / name).read_text(encoding="utf-8")
        found = re.findall(r"the (\d+)-second file-discovery cap", text)
        found += re.findall(r"(?:may take|after) (\d+)\s+seconds", text)
        named[name] = set(map(int, found))
    assert set(map(frozenset, named.values())) == {
        frozenset({int(discovery_limit.FILE_LIST_SECONDS)})
    }


def test_no_limit_is_said_once_for_a_project_however_it_is_spelt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.chdir(tmp_path)
    for spelt in (Path("."), tmp_path.resolve()):
        discovery_limit.say_no_limit(spelt, OSError("no process"))
    assert len(caplog.records) == 1
    discovery_limit.say_no_limit(tmp_path / "other", OSError("no process"))
    assert len(caplog.records) == 2
