# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The in-memory marker of a provenance value written in the claim form.

A provenance map (``field -> provenance string``) may hold strings of
two forms while the areas are wired one by one: today's (parsed by
:func:`pitloom.core.provenance.parse_provenance_value`) and the claim
string of
:func:`~pitloom.core.claim._string.claim_string`. A reader tells them
apart by type, never by the keys of the text: a :class:`ClaimText` is a
claim string, any other ``str`` is today's form. The one maker outside
this package is :func:`pitloom.core.legacy_entry.claim_entry` (the
content facts); the scanner relabels one through
:func:`pitloom.core.legacy_entry.relabel_entry`.

See also: :mod:`pitloom.core.claim._string` (the claim string) and
:mod:`pitloom.core.claim._fields` (the marker of a ``fields`` statement).
"""

from __future__ import annotations

from typing import cast

from pitloom.core.claim._records import Claim, SourceRef, StandIn
from pitloom.core.claim._string import claim_string, parse_claim_string
from pitloom.core.claim._vocab import StandInTechnique

__all__ = [
    "ClaimEntry",
    "ClaimText",
    "StandInText",
    "claim_text",
    "entry_claims",
    "relabel_claim_text",
    "stand_in_text",
]


class ClaimText(str):
    """A claim string (:func:`~pitloom.core.claim._string.claim_string`)
    held where a provenance string of today's form may be: the marker a
    reader dispatches on with ``isinstance``.

    Make one only with :func:`claim_text`. The marker is the type, and a
    ``str`` operation drops it: an f-string, ``+``, ``.strip()``,
    ``.replace()`` or a slice of a :class:`ClaimText` gives a plain
    ``str``, which every reader then takes for today's form. Pass the
    value on as it is; never rebuild it from its text."""

    __slots__ = ()


def claim_text(claim: Claim) -> ClaimText:
    """*claim* as its claim string, marked as one (:class:`ClaimText`)."""
    return ClaimText(claim_string(claim))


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


def _source_segment(label: str) -> str:
    """The ``Source`` segment a claim string writes for *label*."""
    return claim_string(Claim(field="", source=SourceRef(label=label)))


def relabel_claim_text(text: ClaimText, old: str, new: str) -> ClaimText:
    """*text* with its source label *old* (as read, unsanitised) written as
    *new*, still a :class:`ClaimText`; *text* itself when it does not parse
    whole or names another source.

    The parser checks the string; the ``Source`` segment, always first, is
    then replaced and the rest kept byte for byte: a value the sanitiser
    escaped is read back as its escape, so writing the parsed claim again
    would escape its backslash a second time."""
    parsed = parse_claim_string(text, field="")
    copied = _source_segment(old)
    if parsed.problems or not (text == copied or text.startswith(copied + " | ")):
        return text
    return ClaimText(_source_segment(new) + text[len(copied) :])
