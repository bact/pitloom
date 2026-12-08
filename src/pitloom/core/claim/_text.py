# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The in-memory marker of a provenance value written in the claim form.

A provenance map (``field -> provenance string``) holds strings of two
forms while the areas are wired one by one: today's (parsed by
:func:`pitloom.core.provenance.parse_provenance_value`) and the claim
string of
:func:`~pitloom.core.claim._string.claim_string`. A reader tells them
apart by type, never by the keys of the text: a :class:`ClaimText` is a
claim string, any other ``str`` is today's form.

See also: :mod:`pitloom.core.claim._string` (the claim string) and
:mod:`pitloom.core.claim._fields` (the marker of a ``fields`` statement).
"""

from __future__ import annotations

from pitloom.core.claim._records import Claim
from pitloom.core.claim._string import claim_string

__all__ = ["ClaimText", "claim_text"]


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
