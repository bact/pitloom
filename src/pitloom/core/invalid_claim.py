# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Refuse a library caller's claim that breaks a rule where Pitloom writes
another claim from it: a coded error that names the rule, never the
:class:`~pitloom.core.internal_error.InternalError` of Pitloom's own writers.

See also: :mod:`pitloom.core.agrees_left_out` (a bad entry of ``agrees``,
which is left out instead) and :mod:`pitloom.core.legacy_entry` (the
writers).
"""

from __future__ import annotations

from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_agrees
from pitloom.core.legacy_entry import needs_source
from pitloom.messages import CodedValueError
from pitloom.messages.claims import CLAIM_INVALID_ENTRY

__all__ = ["NO_CLAIM", "checked_claim", "invalid_entry"]

#: The rule an entry with no claim breaks, where one is needed.
NO_CLAIM = "no-claim"


def invalid_entry(claim_field: str, rules: str, file: str = "") -> CodedValueError:
    """The error of an entry of *claim_field* that breaks *rules*, naming
    *file* when known."""
    return CodedValueError(
        CLAIM_INVALID_ENTRY,
        file=file or "-",
        claim_field=claim_field or "-",
        broken_rules=rules,
    )


def checked_claim(claim: cm.Claim, file: str | None = None) -> cm.Claim:
    """*claim*, less each bad entry of ``agrees``
    (:func:`~pitloom.core.agrees_left_out.kept_agrees`). For a claim of an
    entry to write another claim from, which a library caller may have set.

    Raises:
        pitloom.messages.CodedValueError: It breaks a rule, or has no source
            where an entry needs one (``claim-invalid/entry``).
    """
    sound = kept_agrees(claim, file)
    codes = {found.code for found in cm.claim_problems(sound)}
    if sound.source is None and needs_source(sound):
        codes.add("source-missing")
    if codes:
        named = file or (sound.source.label if sound.source else "")
        raise invalid_entry(sound.field, ", ".join(sorted(codes)), named)
    return sound
