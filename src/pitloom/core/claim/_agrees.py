# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The sources that agree with a claim, in its string and in its record.

A claim that stands lists each source that gave the same value
(:attr:`pitloom.core.claim._records.Claim.agrees`). The claim string
writes their labels under the key ``Agrees``, placed after ``Basis`` as
the ruled example has it, several joined by ``", "`` as the keys of a
tuple ``Location`` are (:func:`agrees_labels`); read back, the text of
that key is one label (:func:`agrees_of_text`), so the other facets, and
the split of several labels, come back from the record only. The record
holds a list ``agrees`` of objects with the key names of a claim record
(:func:`agrees_records`, :func:`parse_agrees`).

See also: :mod:`pitloom.core.claim._string` (the string and the record of
a claim), :mod:`pitloom.core.claim._fields` (the reader of a record) and
:mod:`pitloom.core.claim._check` (the rules an entry must meet).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import fields
from typing import Final, TypeVar

from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._records import Agreeing, UnreadAgreeing
from pitloom.core.claim._vocab import (
    ASSERTERS,
    BASES,
    METHOD_CLASSES,
    SOURCE_KINDS,
)
from pitloom.core.provenance import provenance_json_text

__all__ = [
    "AGREES_KEY",
    "AGREES_VOCABULARIES",
    "agrees_labels",
    "agrees_of_text",
    "agrees_records",
    "entry_values",
    "parse_agrees",
]

_T = TypeVar("_T", bound=str)

#: The key of the list in a claim record.
AGREES_KEY: Final = "agrees"

#: The keys of an entry whose value is a member of a closed vocabulary.
AGREES_VOCABULARIES: Final[Mapping[str, tuple[str, ...]]] = {
    "kind": SOURCE_KINDS,
    "asserter": ASSERTERS,
    "basis": BASES,
    "method": METHOD_CLASSES,
}
#: Every key of an entry: the fields of :class:`Agreeing`, as named.
_ENTRY_KEYS: Final[frozenset[str]] = frozenset(field.name for field in fields(Agreeing))


def entry_values(entry: Agreeing) -> dict[str, str | None]:
    """Each key of *entry* with its value, sorted by key; ``None`` for a
    facet not set."""
    return {
        "asserter": entry.asserter,
        "basis": entry.basis,
        "kind": entry.kind,
        "method": entry.method,
        "source": entry.source,
        "technique": entry.technique,
        "tool": entry.tool,
    }


def agrees_labels(agrees: tuple[Agreeing, ...]) -> tuple[str, ...]:
    """The values of the key ``Agrees`` of a claim string: the label of
    each of *agrees*, in order."""
    return tuple(entry.source for entry in agrees)


def agrees_of_text(text: str | None) -> tuple[Agreeing, ...]:
    """What the key ``Agrees`` of a claim string gives back: one entry
    whose label is *text*, the whole text of the key (the labels of
    several sources stay joined, as a ``Location`` of several keys does);
    none for ``None``."""
    if text is None:
        return ()
    return (Agreeing(source=text),)


def agrees_records(agrees: tuple[Agreeing, ...]) -> list[dict[str, str]]:
    """*agrees* as the list of a claim record: one object per entry, in
    order, with the keys that are set, sorted, each value through
    :func:`pitloom.core.provenance.provenance_json_text`."""
    records: list[dict[str, str]] = []
    for entry in agrees:
        record: dict[str, str] = {}
        for key, value in entry_values(entry).items():
            if value is not None:
                record[key] = provenance_json_text(value)
        records.append(record)
    return records


class _EntryReader:
    """The values of one object of ``agrees`` at *place*, with the
    problems met added to *problems*."""

    def __init__(
        self, entry: Mapping[object, object], place: str, problems: list[ClaimProblem]
    ) -> None:
        self.place = place
        self.problems = problems
        self.values: dict[str, object] = {}
        ordered = sorted(entry.items(), key=lambda item: str(item[0]))
        for index, (key, value) in enumerate(ordered):
            if key in _ENTRY_KEYS:
                self.values[str(key)] = value
            else:
                problems.append(problem("unknown-key", f"{place}.key[{index}]"))

    def text(self, key: str) -> str | None:
        """The string value of *key*; another type is a problem and reads
        as ``None``."""
        if key not in self.values:
            return None
        value = self.values[key]
        if isinstance(value, str):
            return value
        self.problems.append(problem("value-not-string", f"{self.place}.{key}"))
        return None

    def term(self, key: str, vocabulary: tuple[_T, ...]) -> _T | None:
        """The value of *key* when it is a member of *vocabulary*; one
        outside it is a problem and reads as ``None``."""
        found = self.text(key)
        if found is None:
            return None
        for member in vocabulary:
            if member == found:
                return member
        self.problems.append(problem("value-not-in-list", f"{self.place}.{key}"))
        return None


def _entry(item: object, place: str, problems: list[ClaimProblem]) -> Agreeing | None:
    """The entry *item*, an object of ``agrees`` as read, holds; ``None``,
    with a problem, for no object or one with no ``source`` text."""
    if not isinstance(item, Mapping):
        problems.append(problem("entry-not-object", place))
        return None
    reader = _EntryReader(item, place, problems)
    if "source" not in reader.values:
        problems.append(problem("key-missing", f"{place}.source"))
        return None
    source = reader.text("source")
    if source is None:
        return None
    return Agreeing(
        source=source,
        kind=reader.term("kind", SOURCE_KINDS),
        asserter=reader.term("asserter", ASSERTERS),
        basis=reader.term("basis", BASES),
        method=reader.term("method", METHOD_CLASSES),
        technique=reader.text("technique"),
        tool=reader.text("tool"),
    )


def _unread(found: list[ClaimProblem]) -> UnreadAgreeing:
    return UnreadAgreeing(source="", codes=tuple(one.code for one in found))


def parse_agrees(
    record: Mapping[str, object],
    problems: list[ClaimProblem],
    *,
    keep_unread: bool = False,
) -> tuple[Agreeing, ...]:
    """The entries the list ``agrees`` of *record*, a claim record as read
    from JSON, holds, in order, the problems met added to *problems*, each
    at ``agrees`` or ``agrees[<i>]`` (``.<key>`` for a value,
    ``.key[<n>]`` for the n-th key, sorted, when it is not an entry's).
    None when the key is absent. Problems: a value that is no list
    (``list-not-array``) or an empty one (``list-empty``); an item that is
    no object, or has no ``source`` (left out); an unknown key, a value
    that is no string, or outside the closed vocabulary of its key (left
    out of the entry).

    With *keep_unread*, none of those is added to *problems*: the whole
    entry (or the value that is no list, or empty) is one
    :class:`UnreadAgreeing` that holds their codes, so the rest of the claim
    reads."""
    if AGREES_KEY not in record:
        return ()
    value = record[AGREES_KEY]
    if not isinstance(value, list) or not value:
        code = "list-empty" if isinstance(value, list) else "list-not-array"
        met = [problem(code, AGREES_KEY)]
        if keep_unread:
            return (_unread(met),)
        problems += met
        return ()
    found: list[Agreeing] = []
    for index, item in enumerate(value):
        met = []
        entry = _entry(item, f"{AGREES_KEY}[{index}]", met)
        if keep_unread and met:
            found.append(_unread(met))
            continue
        problems += met
        if entry is not None:
            found.append(entry)
    return tuple(found)
