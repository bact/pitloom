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

from typing import cast

from pitloom.core.claim import (
    Claim,
    ClaimText,
    StandIn,
    StandInTechnique,
    claim_string,
    parse_claim_string,
)

__all__ = [
    "ClaimEntry",
    "LegacyEntry",
    "StandInText",
    "entry_claims",
    "stand_in_text",
]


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
    (:mod:`pitloom.core.field_conflict`). A ``str`` operation gives a plain
    ``str``, so an entry edited afterwards has no claim. Make one only with
    :meth:`of`."""

    claim: Claim

    @classmethod
    def of(cls, text: str, claim: Claim) -> LegacyEntry:
        """*text*, today's entry of *claim*."""
        entry = cls(text)
        entry.claim = claim
        return entry


def entry_claims(text: ClaimText) -> tuple[Claim, ...] | None:
    """The claims of *text*: a :class:`ClaimEntry`'s own; one parsed from
    any other claim string, or ``None`` when it does not read whole."""
    if isinstance(text, ClaimEntry):
        return text.claims
    parsed = parse_claim_string(text, field="")
    if parsed.problems:
        return None
    return (parsed.claim,)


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
