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

from pitloom.core.claim._records import Claim, SourceRef
from pitloom.core.claim._string import claim_string, parse_claim_string
from pitloom.core.claim.class_problems import blocking

__all__ = ["ClaimText", "claim_text", "relabel_claim_text"]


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


_SEPARATOR = " | "
_LISTED = "Listed: "
#: The segments of a source a string writes before its ``Listed``.
_BEFORE_LISTED = ("Kind: ", "Location: ", "Container: ")


def _source_segment(label: str) -> str:
    """The ``Source`` segment a claim string writes for *label*."""
    return claim_string(Claim(field="", source=SourceRef(label=label)))


def relabel_claim_text(
    text: ClaimText, old: str, new: str, listed: str | None = None
) -> ClaimText:
    """*text* with its source label *old* (as read, unsanitised) written as
    *new*, still a :class:`ClaimText`; *text* itself when it does not parse
    whole or names another source. The ``Listed`` of the old name goes
    with it: the new name's own, *listed*, is written in its place (none:
    no ``Listed``).

    The parser checks the string; the ``Source`` segment, always first, is
    then replaced and the rest kept byte for byte: a value the sanitiser
    escaped is read back as its escape, so writing the parsed claim again
    would escape its backslash a second time."""
    parsed = parse_claim_string(text, field="")
    copied = _source_segment(old)
    if blocking(parsed.problems) or not (
        text == copied or text.startswith(copied + " | ")
    ):
        return text
    named = Claim(field="", source=SourceRef(label=new, listed=listed))
    head = _source_segment(new)
    own = claim_string(named)[len(head) :].split(_SEPARATOR)[1:]
    rest = [
        part
        for part in text[len(copied) :].split(_SEPARATOR)[1:]
        if not part.startswith(_LISTED)
    ]
    before = 0
    while before < len(rest) and rest[before].startswith(_BEFORE_LISTED):
        before += 1
    return ClaimText(_SEPARATOR.join([head, *rest[:before], *own, *rest[before:]]))
