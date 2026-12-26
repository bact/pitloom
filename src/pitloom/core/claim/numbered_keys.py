# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The numbered keys of a claim, ``Resolution-<n>`` and ``Expansion-<n>``:
``n`` is the place of a licence operand as written, from 1.

A claim holds the values of one such key as :data:`NumberedValues`, pairs of
a number and a value in the order of the numbers. An operand with no step
has no pair, no segment in the string and no key in the JSON. The JSON is an
object with the number as its key (``{"2": "..."}``); RFC 8785 sorts its keys
as text (``"10"`` before ``"2"``), so the key gives the place, not the order.

See also: :mod:`pitloom.core.claim._string` (the grammar),
:mod:`pitloom.core.claim._fields` (the reader of a record) and
:mod:`pitloom.core.legacy_licence_entry` (the earlier form of the entry).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from typing import Final

from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.internal_error import InternalError
from pitloom.core.provenance import provenance_json_text

__all__ = [
    "NumberedValues",
    "check_numbered",
    "key_number",
    "numbered",
    "numbered_record",
    "parse_numbered",
]

#: The longest ``n`` read, in digits.
_MAX_NUMBER_DIGITS: Final = 6

#: Each number with its value, the numbers ascending, each once.
NumberedValues = tuple[tuple[int, str], ...]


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


def _is_pair(item: object) -> bool:
    """Whether *item* is a number that :func:`key_number` reads back and a
    text that is not empty."""
    if not isinstance(item, tuple) or len(item) != 2:
        return False
    number, value = item
    if isinstance(number, bool) or not isinstance(number, int):
        return False
    if not 0 < number < 10**_MAX_NUMBER_DIGITS:
        return False
    return isinstance(value, str) and value != ""


def check_numbered(values: NumberedValues) -> None:
    """Refuse *values* that could not be written and read back.

    Raises:
        pitloom.core.internal_error.InternalError: *values* is no tuple of
            pairs, a number is below 1, too long or no ``int``, a value is
            empty or no text, or the numbers do not ascend.
    """
    if not isinstance(values, tuple) or not all(map(_is_pair, values)):
        raise InternalError("numbered values: not a tuple of (number, text) pairs")
    numbers = [number for number, _ in values]
    if numbers != sorted(set(numbers)):
        raise InternalError("numbered values: the numbers do not ascend")


def numbered(stem: str, values: Iterable[tuple[int, str]]) -> Iterator[tuple[str, str]]:
    """``<stem>-<n>`` with its value, for each of *values*, in their order."""
    for number, value in values:
        yield f"{stem}-{number}", value


def numbered_record(values: NumberedValues) -> dict[str, str]:
    """*values* as the object of a claim record: the number as text, sorted
    as RFC 8785 sorts it, with its value through
    :func:`pitloom.core.provenance.provenance_json_text`."""
    held = {str(number): provenance_json_text(value) for number, value in values}
    return dict(sorted(held.items()))


def parse_numbered(
    held: object, key: str, problems: list[ClaimProblem]
) -> NumberedValues:
    """The values *held*, what a claim record holds at *key*, the problems
    met added to *problems*: no object (``map-not-object``) or an empty one
    (``map-empty``), at *key*; a key that is no number (``unknown-key``, at
    ``<key>.key[<i>]``), a value that is no string (``value-not-string``) or
    an empty one (``empty-string``), at ``<key>[<i>]``, ``i`` counting the
    keys from 0, sorted as text. Each of those is left out, the rest read."""
    if not isinstance(held, Mapping):
        problems.append(problem("map-not-object", key))
        return ()
    if not held:
        problems.append(problem("map-empty", key))
    found: dict[int, str] = {}
    ordered = sorted(held.items(), key=lambda item: str(item[0]))
    for index, (name, value) in enumerate(ordered):
        number = key_number(name) if isinstance(name, str) else None
        if number is None:
            problems.append(problem("unknown-key", f"{key}.key[{index}]"))
        elif not isinstance(value, str):
            problems.append(problem("value-not-string", f"{key}[{index}]"))
        elif not value:
            problems.append(problem("empty-string", f"{key}[{index}]"))
        else:
            found[number] = value
    return tuple(sorted(found.items()))
