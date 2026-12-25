# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Provenance entries that keep their claims, and stand-in marks.

A :class:`ClaimEntry` is a claim string (a
:class:`~pitloom.core.claim.ClaimText`) that keeps the claims it was
written from, one or more of one field, so a location of several keys and
a field two sources state reach the JSON record whole; the project-metadata
writers make one through :func:`pitloom.core.legacy_entry.claims_entry`. A
:class:`StandInText` is the mark of a stand-in value (no claim), held under
its field.

See also: :mod:`pitloom.core.claim._text` (the marker of a claim string).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from typing import Any, Final, cast

from pitloom.core.agrees_left_out import say_bad_reason_class
from pitloom.core.claim import (
    Claim,
    ClaimText,
    StandIn,
    StandInTechnique,
    claim_string,
    parse_claim_string,
)
from pitloom.core.claim.class_problems import blocking, class_problems

__all__ = [
    "ClaimEntry",
    "LegacyEntry",
    "StandInText",
    "edited_entry",
    "entry_claims",
    "joined_records",
    "stand_in_text",
]

#: The numbers of a location, split from the text around them.
_NUMBERS_RE: Final = re.compile(r"([0-9]+)")


class ClaimEntry(ClaimText):
    """A :class:`ClaimText` that keeps the claims it was written from
    (:attr:`claims`, one or more, of one field): its text is their claim
    strings joined by a line feed (none holds one), and a reader takes the
    claims, never the text (:func:`entry_claims`). Make one only with
    :meth:`of`."""

    claims: tuple[Claim, ...]

    @classmethod
    def of(cls, claims: tuple[Claim, ...]) -> ClaimEntry:
        """The entry of *claims*, at least one."""
        entry = cls("\n".join(claim_string(claim) for claim in claims))
        entry.claims = claims
        return entry


class LegacyEntry(str):
    """An entry of today's form (no :class:`ClaimText`: every reader of an
    entry takes it for the plain string it is) that keeps the one *claim*
    it was printed from, for the conflict record of its field
    (:mod:`pitloom.core.field_conflict`), and the claims *beside* it: what
    other sources state of the field that *claim* says more than, each with
    its own value. A ``str`` operation gives a plain
    ``str``, so an entry edited afterwards has no claim. Make one only with
    :meth:`of`."""

    claim: Claim
    beside: tuple[Claim, ...]

    @classmethod
    def of(cls, text: str, claim: Claim, beside: tuple[Claim, ...] = ()) -> LegacyEntry:
        """*text*, today's entry of *claim*, with those *beside* it."""
        entry = cls(text)
        entry.claim = claim
        entry.beside = beside
        return entry


def entry_claims(text: ClaimText) -> tuple[Claim, ...] | None:
    """The claims of *text*: a :class:`ClaimEntry`'s own; one parsed from
    any other claim string, or ``None`` when it does not read whole. A
    claim written from these has the class of its reason, so a bad class the
    string holds (a library caller's) is said here, where it goes."""
    if isinstance(text, ClaimEntry):
        return text.claims
    parsed = parse_claim_string(text, field="")
    if blocking(parsed.problems):
        return None
    bad = class_problems(parsed.problems)
    if bad:
        rules = ", ".join(sorted({found.code for found in bad}))
        say_bad_reason_class(parsed.claim, rules)
    return (parsed.claim,)


def edited_entry(
    entry: str, edit: Callable[[Claim], Claim], today: Callable[[str], str]
) -> str:
    """*entry* with *edit* made to the first claim it keeps, the one of its
    value, and *today* to the text of today's form
    (:class:`LegacyEntry`). A library caller's plain words, and a claim
    string that does not read whole, are given back as they are: a ``str``
    operation on either would make other words of them."""
    if isinstance(entry, LegacyEntry):
        return LegacyEntry.of(today(entry), edit(entry.claim), entry.beside)
    claims = entry_claims(entry) if isinstance(entry, ClaimText) else None
    if not claims:
        return entry
    return ClaimEntry.of((edit(claims[0]), *claims[1:]))


class StandInText(str):
    """The mark of a stand-in value under its field: the text is its
    ``stand-in-`` technique. Make one only with :func:`stand_in_text`."""

    __slots__ = ()

    @property
    def technique(self) -> StandInTechnique:
        """The stand-in technique this mark holds."""
        return cast("StandInTechnique", str(self))


def stand_in_text(stand_in: StandIn) -> StandInText:
    """The mark of *stand_in* (:class:`StandInText`)."""
    return StandInText(stand_in.technique)


def joined_records(items: Iterable[tuple[str, Any]]) -> dict[str, Any]:
    """The records of *items*, each a key and a claim's JSON record or a list
    of them, by key: those of one key (two keys that differ as read can be
    written alike) in one list, sorted once, in the order of their
    locations, each number in one by its value (``#/datasets/2`` before
    ``#/datasets/10``)."""
    found: dict[str, list[Any]] = {}
    for key, record in items:
        found.setdefault(key, []).append(record)
    records: dict[str, Any] = {}
    for key, held in found.items():
        records[key] = held[0]
        if len(held) > 1:
            flat: list[Any] = []
            for one in held:
                flat += one if isinstance(one, list) else [one]
            records[key] = sorted(flat, key=_place)
    return records


def _place(record: Any) -> tuple[list[Any], str]:
    """Where *record* sorts: by its location, then by its text. A number is
    compared by its length, then its digits: none is too long to read."""
    location = record.get("location") if isinstance(record, dict) else None
    place: list[Any] = _NUMBERS_RE.split(json.dumps(location))
    for at in range(1, len(place), 2):
        digits = place[at].lstrip("0")
        place[at] = (len(digits), digits)
    return place, json.dumps(record, sort_keys=True)
