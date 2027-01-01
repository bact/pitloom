# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Poetry dependency whose ``python`` or ``platform`` has many alternatives:
poetry-core's simplifier, which is costly for them, is not
asked, and the requirement means the same.

See also: test_poetry_requirements.py (what is simplified, and how).
"""

from __future__ import annotations

import dataclasses
import logging
from typing import Any

import pytest
from packaging.requirements import Requirement
from poetry.core.constraints.version import Version, parse_constraint

from pitloom.core.discovery_limit import one_run
from pitloom.extract.project import _poetry_requirements
from pitloom.extract.project._poetry_requirements import (
    SIMPLIFIED_MARKER_CAP,
    poetry_requirement,
)
from tests._linear_time import assert_linear_time

_LINE = (
    "REQUIREMENT=a: larger than the 1024-part marker-simplification cap; "
    "its marker kept as stated"
)


def _ranges(count: int, more: str = "") -> str:
    """*count* alternatives; with *more* each keeps two parts, else one."""
    return " || ".join(f">=3.{2 * n}{more},<3.{2 * n + 1}" for n in range(count))


def _unequal(count: int) -> str:
    return " || ".join(f"!=a{n},!=b{n}" for n in range(count))


@pytest.fixture(name="asked", autouse=True)
def _asked(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The alternatives of each marker poetry-core is asked to simplify."""
    core = _poetry_requirements._poetry_core()  # pylint: disable=protected-access
    assert core is not None
    asked: list[int] = []

    def parse(text: str) -> Any:
        asked.append(text.count(" or ") + 1)
        assert asked[-1] <= 32, "over the cap"
        return core.parse_marker(text)

    told = core._replace(parse_marker=parse)
    monkeypatch.setattr(_poetry_requirements, "_poetry_core", lambda: told)
    return asked


@pytest.fixture(name="wider_constraint_cap")
def _wider_constraint_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    """One alternative over the marker cap is all "!=": the constraint cap,
    as low, would leave it out."""
    cap = dataclasses.replace(_poetry_requirements.CONSTRAINT_CAP, limit=2000)
    monkeypatch.setattr(_poetry_requirements, "CONSTRAINT_CAP", cap)


@pytest.mark.usefixtures("wider_constraint_cap")
@pytest.mark.parametrize(
    ("key", "value", "count", "over"),
    [
        ("python", _ranges(10, ".1"), 10, False),
        ("python", _ranges(11, ".1"), 11, True),
        ("python", _ranges(32), 32, False),
        ("python", _ranges(33), 33, True),
        ("platform", _unequal(10), 10, False),
        ("platform", _unequal(11), 11, True),
        # Not all "!=", which the constraint cap counts.
        ("platform", ",".join(f"!=a{n}" for n in range(1026)), 1, True),
    ],
    ids=[
        "ways-at",
        "ways-over",
        "many-at",
        "many-over",
        "platform-at",
        "platform-over",
        "one-long-alternative",
    ],
)
def test_a_marker_over_the_cap_is_kept_as_stated(
    caplog: pytest.LogCaptureFixture,
    asked: list[int],
    key: str,
    value: str,
    count: int,
    over: bool,
) -> None:
    assert SIMPLIFIED_MARKER_CAP.limit == 1024
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = poetry_requirement("a", {"version": "*", key: value}, quiet=True)
        assert not caplog.messages
        with one_run():
            for _ in range(2):
                assert poetry_requirement("a", {"version": "*", key: value}) == found
    assert found is not None and (count in asked) is not over
    assert caplog.messages == ([_LINE] if over else [])


def test_a_dependency_that_is_skipped_has_no_marker_to_keep(
    caplog: pytest.LogCaptureFixture,
) -> None:
    given = {"version": "*", "python": _ranges(33), "platform": 5}
    assert poetry_requirement("a", given) is None
    assert len(caplog.messages) == 1 and "kept as stated" not in caplog.text


@pytest.mark.parametrize(("parts", "over"), [(6, False), (7, True)])
def test_the_alternatives_of_a_part_as_poetry_core_reads_it_count(
    parts: int, over: bool
) -> None:
    """Three each: 3 ** 6 is within the cap, 3 ** 7 is not."""
    core = _poetry_requirements._poetry_core()  # pylint: disable=protected-access
    assert core is not None
    told = core._replace(parse_marker=lambda _text: "a or b or c")
    is_too_wide = _poetry_requirements._is_too_wide  # pylint: disable=protected-access
    assert is_too_wide(told, " or ".join(["x and y"] * parts)) is over


def test_the_kept_marker_holds_for_the_same_versions() -> None:
    stated = _ranges(12, ".1")
    found = poetry_requirement("a", {"version": "*", "python": stated})
    assert found is not None
    marker = Requirement(found).marker
    assert marker is not None and " or " in found
    read = parse_constraint(stated)
    versions = [f"3.{minor}.{patch}" for minor in range(26) for patch in (0, 1, 5)]
    held = {
        full: marker.evaluate(
            {"python_full_version": full, "python_version": full.rpartition(".")[0]}
        )
        for full in versions
    }
    assert held == {full: read.allows(Version.parse(full)) for full in versions}
    assert set(held.values()) == {True, False}


def test_an_or_within_a_value_joins_no_alternatives() -> None:
    """The halves of the text are no markers to poetry-core."""
    given = {"version": "*", "platform": "a and b or c"}
    assert poetry_requirement("a", given) == 'a; sys_platform == "a and b or c"'


@pytest.mark.parametrize("part", ["x or ", "x and ", "(x and y) or ", "( ", "x"])
def test_whether_a_marker_is_too_wide_takes_linear_time(part: str) -> None:
    """But for what poetry-core takes, which the cap bounds."""
    core = _poetry_requirements._poetry_core()  # pylint: disable=protected-access
    assert core is not None
    told = core._replace(parse_marker=lambda text: text)
    is_too_wide = _poetry_requirements._is_too_wide  # pylint: disable=protected-access
    assert_linear_time(
        lambda text: is_too_wide(told, text), lambda n: part * (n // len(part))
    )
