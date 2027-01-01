# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Poetry constraint with more exclusions than the cap is not given to
poetry-core, and the dependency is kept.

See also: :mod:`tests.extract.project.test_poetry_marker_cap`.
"""

from __future__ import annotations

import logging
import time
from typing import Any

import pytest

from pitloom.extract.project._poetry_requirements import (
    CONSTRAINT_CAP,
    poetry_requirement,
)

_CAP = "REQUIREMENT=a: larger than the 1024-part version-constraint cap; its "


def _excluding(count: int) -> str:
    return ",".join(f"!=1.{index}" for index in range(count))


def _platforms(count: int) -> str:
    return ",".join(f"!=os{index}" for index in range(count))


@pytest.mark.parametrize(
    ("constraint", "requirement", "said"),
    [
        (_excluding(20_000), "a", ["version constraint"]),
        (
            {"version": _excluding(4097), "extras": ["x"]},
            "a[x]",
            ["version constraint"],
        ),
        (
            {"version": "1.0", "python": _excluding(20_000)},
            "a==1.0",
            ["python marker"],
        ),
        (
            {"version": "1.0", "platform": _platforms(20_000)},
            "a==1.0",
            ["platform marker"],
        ),
        (
            {"version": _excluding(1025), "python": _excluding(1025)},
            "a",
            ["version constraint", "python marker"],
        ),
        # A git source's version is not read.
        (
            {"git": "https://example.org/a", "version": _excluding(4097)},
            "a @ git+https://example.org/a",
            [],
        ),
    ],
    ids=["string", "table", "python", "platform", "both", "git"],
)
def test_over_the_cap(
    caplog: pytest.LogCaptureFixture,
    constraint: Any,
    requirement: str,
    said: list[str],
) -> None:
    started = time.monotonic()
    with caplog.at_level(logging.WARNING):
        assert poetry_requirement("a", constraint) == requirement
    assert time.monotonic() - started < 30
    assert [r.getMessage() for r in caplog.records] == [
        f"{_CAP}{what} left out" for what in said
    ]


def test_a_dependency_that_is_skipped_has_nothing_left_out(
    caplog: pytest.LogCaptureFixture,
) -> None:
    given = {"path": "../a", "python": _excluding(1025)}
    assert poetry_requirement("a", given) is None
    assert len(caplog.messages) == 1 and "left out" not in caplog.text


def test_at_the_cap_and_quiet(caplog: pytest.LogCaptureFixture) -> None:
    assert CONSTRAINT_CAP.limit == 1024
    with caplog.at_level(logging.WARNING):
        constraint = {"version": "*", "platform": _platforms(1024)}
        at_cap = poetry_requirement("a", constraint, quiet=True)
        assert poetry_requirement("a", _excluding(4097), quiet=True) == "a"
        assert poetry_requirement("a", 3, quiet=True) is None
    assert at_cap is not None and at_cap.count("!=") == 1024
    assert not caplog.records
