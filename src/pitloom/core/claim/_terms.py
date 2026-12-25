# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The closed words and the change steps a claim is read with, shared by
the readers of a claim string and of a claim record.

See also: :mod:`pitloom.core.claim._string` and
:mod:`pitloom.core.claim._fields` (the readers).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, TypeVar

from pitloom.core.claim._records import ChangeSteps
from pitloom.core.claim._vocab import CHANGE_KINDS

if TYPE_CHECKING:
    from pitloom.core.claim._vocab import ChangeKind

__all__ = ["change_kinds", "change_steps", "vocabulary_member"]

_T = TypeVar("_T", bound=str)


def vocabulary_member(value: str, vocabulary: tuple[_T, ...]) -> _T | None:
    """*value* as the member of *vocabulary* it equals, else ``None``."""
    for member in vocabulary:
        if member == value:
            return member
    return None


def change_kinds(items: Iterable[str]) -> tuple[tuple[ChangeKind, ...], int]:
    """The step kinds of *items*, in order, and how many items were bad (not
    a kind, or a kind given before)."""
    kinds: list[ChangeKind] = []
    bad = 0
    for item in items:
        kind = vocabulary_member(item, CHANGE_KINDS)
        if kind is None or kind in kinds:
            bad += 1
        else:
            kinds.append(kind)
    return tuple(kinds), bad


def change_steps(
    written: str | None, kinds: tuple[ChangeKind, ...]
) -> ChangeSteps | None:
    """The change of *written* and *kinds*; ``None`` when there is neither
    (every kind was bad: an empty change is never made)."""
    if written is None and not kinds:
        return None
    return ChangeSteps(written=written, kinds=kinds)
