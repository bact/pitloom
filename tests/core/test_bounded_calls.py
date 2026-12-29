# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The bounds of :func:`pitloom.core.bounded_calls.bounded_calls`.

See also: tests/assemble/test_pypi_no_answer.py (its use for PyPI).
"""

from __future__ import annotations

import subprocess
import sys
import threading
import time

import pytest

from pitloom.core.bounded_calls import CallLimits, NoAnswerError, bounded_calls

#: Seconds no call here comes near.
_LONG = 60.0


@pytest.mark.parametrize(
    ("script", "asked"),
    [
        ("---+", "---"),
        ("--+---+", "--+---"),
        ("--e---+", "--e---"),
        ("--+--e--", "--+--e--"),
        ("---", "---"),
        ("--", "--"),
        ("", ""),
    ],
    ids=["at-once", "answer-between", "error-between", "never", "last", "few", "none"],
)
def test_only_calls_in_a_row_without_an_answer_stop_it(script: str, asked: str) -> None:
    """``-`` a call with no answer, ``+`` an answer, ``e`` an error."""
    made: list[int] = []

    def call(place: int) -> int:
        made.append(place)
        if script[place] == "-":
            raise NoAnswerError
        if script[place] == "e":
            raise ValueError(place)
        return place

    found = bounded_calls(range(len(script)), call, CallLimits(1, _LONG, 3))
    assert made == list(range(len(asked)))
    assert found.stopped is asked.endswith("---")
    assert found.answers == {i: i for i, end in enumerate(asked) if end == "+"}
    assert list(found.errors) == [i for i, end in enumerate(asked) if end == "e"]


def test_the_calls_made_do_not_grow_with_the_keys() -> None:
    made: list[int] = []

    def call(key: int) -> None:
        made.append(key)
        raise NoAnswerError

    limits = CallLimits(4, _LONG, 8)
    assert bounded_calls(range(1000), call, limits).stopped
    assert limits.stop_after <= len(made) < limits.stop_after + limits.at_once


def test_a_call_running_when_it_stops_is_waited_for() -> None:
    silent: list[threading.Thread] = []
    ready = threading.Event()

    def call(key: str) -> str:
        if key == "silent":
            silent.append(threading.current_thread())
            ready.set()
            raise NoAnswerError
        assert ready.wait(_LONG)
        silent[0].join()
        return key

    keys = ["late", "silent", "not asked"]
    found = bounded_calls(keys, call, CallLimits(2, _LONG, 1))
    assert found.stopped and found.answers == {"late": "late"}


def test_a_call_past_its_limit_got_no_answer() -> None:
    """Its answer, come late, is not used, and frees no place twice."""
    release, ended = threading.Event(), threading.Event()

    def call(key: str) -> str:
        if key == "slow":
            assert release.wait(_LONG)
            ended.set()
        elif key == "next":
            release.set()
            assert ended.wait(_LONG)
        return key

    began = time.monotonic()
    found = bounded_calls(["slow", "next", "last"], call, CallLimits(1, 1.0, 2))
    assert time.monotonic() - began < _LONG
    assert "slow" not in found.answers and not found.stopped
    assert found.answers["last"] == "last"


def test_a_call_left_behind_does_not_hold_the_exit() -> None:
    code = (
        "import time\n"
        "from pitloom.core.bounded_calls import CallLimits, bounded_calls\n"
        "found = bounded_calls([1], lambda _: time.sleep(600), CallLimits(1, .05, 1))\n"
        "print(found.stopped)\n"
    )
    run = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, timeout=120, check=True
    )
    assert run.stdout.split() == [b"True"]
