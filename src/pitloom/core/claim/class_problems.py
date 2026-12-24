# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which problems of data read cost it: not those of the class beside a
reason. The class is derived from the reason by every printer, so a
missing, wrong or stray one loses nothing but itself.

See also: :func:`pitloom.core.claim.class_problems` (the class of a reason)
and :mod:`pitloom.core.claim._problems` (every problem code).
"""

from __future__ import annotations

from collections.abc import Iterable

from pitloom.core.claim._problems import ClaimProblem

__all__ = ["blocking", "class_problems"]

_PREFIX = "reason-class-"


def blocking(problems: Iterable[ClaimProblem]) -> tuple[ClaimProblem, ...]:
    """The problems of *problems* that cost what was read: all but those
    of a reason's class."""
    return tuple(p for p in problems if not p.code.startswith(_PREFIX))


def class_problems(problems: Iterable[ClaimProblem]) -> tuple[ClaimProblem, ...]:
    """The problems of *problems* that are of a reason's class."""
    return tuple(p for p in problems if p.code.startswith(_PREFIX))
