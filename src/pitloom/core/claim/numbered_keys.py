# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The numbered keys of a claim, ``Resolution-<n>`` and ``Expansion-<n>``:
``n`` is the place of a licence operand as written, from 1.

A claim holds the values of one such key as a tuple, each at its place. The
number of an operand with no step is not used: the item at that place is
empty, no segment is written for it, and the JSON list holds an empty string,
so that the others keep their numbers.

See also: :mod:`pitloom.core.claim._string` (the grammar) and
:mod:`pitloom.core.legacy_licence_entry` (the earlier form of the entry).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from typing import Final

__all__ = ["by_place", "key_number", "numbered"]

#: The longest ``n`` the parser reads, in digits.
_MAX_NUMBER_DIGITS: Final = 6
#: The last place read where a number before it is not used: a short string
#: must not make a long tuple. A licence value that is read has at most 200
#: characters, so fewer operands than this.
_MAX_PLACE: Final = 100


def key_number(text: str) -> int | None:
    """The ``n`` of a numbered key: ASCII digits, no leading zero, at most
    :data:`_MAX_NUMBER_DIGITS` of them; else ``None``."""
    if (
        not text
        or len(text) > _MAX_NUMBER_DIGITS
        or not (text.isascii() and text.isdigit())
        or text[0] == "0"
    ):
        return None
    return int(text)


def numbered(stem: str, values: Iterable[str]) -> Iterator[tuple[str, str]]:
    """``<stem>-<n>`` with its value, for each of *values* that is not
    empty, *n* its place from 1."""
    for number, value in enumerate(values, start=1):
        if value:
            yield f"{stem}-{number}", value


def by_place(found: Mapping[int, str]) -> tuple[tuple[str, ...], int | None]:
    """The values *found*, by their ``n``, each at its place, empty for a
    number not used. When one is not used and the last is past
    :data:`_MAX_PLACE`: the values in the order of ``n`` with no place kept,
    and the first ``n`` that is not where it belongs."""
    numbers = sorted(found)
    last = numbers[-1] if numbers else 0
    if last > max(_MAX_PLACE, len(numbers)):
        gap = next(n for place, n in enumerate(numbers, start=1) if n != place)
        return tuple(found[number] for number in numbers), gap
    return tuple(found.get(number, "") for number in range(1, last + 1)), None
