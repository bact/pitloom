# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Refuse an entry Pitloom writes from a library caller's claim when the
claim to write breaks a rule: a coded error that names the rule, never the
:class:`~pitloom.core.internal_error.InternalError` of Pitloom's own writers.
The claim to write is checked, not the caller's: a facet Pitloom writes over
is not refused.

See also: :mod:`pitloom.core.agrees_left_out` (a bad entry of ``agrees``,
which is left out instead) and :mod:`pitloom.core.legacy_entry` (the
writers).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping

from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_agrees
from pitloom.core.claim.class_problems import blocking
from pitloom.core.claim.entry import ClaimEntry, StandInText, entry_claims
from pitloom.core.legacy_entry import claims_entry, needs_source
from pitloom.messages import CodedValueError
from pitloom.messages.claims import (
    CLAIM_INVALID_ENTRY,
    ENTRY_CONTRADICTS_LINE,
    ENTRY_NO_CLAIM_LINE,
)

__all__ = [
    "caller_entry",
    "contradicting_entry",
    "given_claims",
    "invalid_entry",
    "is_no_entry",
    "refuse_text",
]


def invalid_entry(claim_field: str, rules: str, file: str = "") -> CodedValueError:
    """The error of an entry of *claim_field* that breaks *rules*, naming
    *file* when known."""
    return CodedValueError(
        CLAIM_INVALID_ENTRY,
        file=file or "-",
        claim_field=claim_field,
        broken_rules=rules,
    )


def contradicting_entry(
    claim_field: str, claim: cm.Claim, licence: str
) -> CodedValueError:
    """The error of a library caller's *claim*, the entry of *claim_field*,
    whose value is another licence than *licence*, the one it was given for."""
    return CodedValueError(
        CLAIM_INVALID_ENTRY,
        line=ENTRY_CONTRADICTS_LINE,
        file=claim.source.label if claim.source else "-",
        claim_field=claim_field,
        claimed_license=claim.value,
        license=licence,
    )


def is_no_entry(entry: object) -> bool:
    """Whether *entry* states nothing: ``None`` or blank, as no entry at
    all."""
    return entry is None or (isinstance(entry, str) and not entry.strip())


def refuse_text(provenance: Mapping[str, object], file: str = "") -> None:
    """Refuse a library caller's free text: check that each entry of
    *provenance* (of what *file* describes) is a claim string or the mark of a
    stand-in; a blank one is no entry.

    Raises:
        pitloom.messages.CodedValueError: One is not (``claim-invalid/entry``).
    """
    for field, entry in provenance.items():
        if isinstance(entry, (cm.ClaimText, StandInText)) or is_no_entry(entry):
            continue
        raise _text_entry(field, file)


def _text_entry(claim_field: str, file: str = "") -> CodedValueError:
    """The error of an entry of *claim_field* that is no claim."""
    return CodedValueError(
        CLAIM_INVALID_ENTRY,
        line=ENTRY_NO_CLAIM_LINE,
        file=file or "-",
        claim_field=claim_field,
    )


def given_claims(
    entry: str | None, claim_field: str, file: str = ""
) -> tuple[cm.Claim, ...]:
    """The claims of *entry*, of *claim_field*, which a library caller may
    have set, each of one given as its string of that field; none of no entry
    (``None`` or blank). An error names the source of the claim, else *file*.

    Raises:
        pitloom.messages.CodedValueError: *entry* is text, or a claim string
            that does not read whole (``claim-invalid/entry``).
    """
    if is_no_entry(entry):
        return ()
    if not isinstance(entry, cm.ClaimText):
        raise _text_entry(claim_field, file)
    claims = entry_claims(entry)
    if not claims:
        parsed = cm.parse_claim_string(entry, field=claim_field)
        codes = {found.code for found in blocking(parsed.problems)}
        source = parsed.claim.source
        named = source.label if source else file
        raise invalid_entry(claim_field, ", ".join(sorted(codes)), named)
    if not isinstance(entry, ClaimEntry):  # a string does not say its field
        return tuple(dataclasses.replace(one, field=claim_field) for one in claims)
    return claims


def _checked(claim: cm.Claim, file: str | None, of: str) -> cm.Claim:
    sound = kept_agrees(claim, file)
    codes = {found.code for found in cm.claim_problems(sound)}
    if sound.source is None and needs_source(sound):
        codes.add("source-missing")
    if codes:
        named = file or (sound.source.label if sound.source else "")
        raise invalid_entry(of or sound.field, ", ".join(sorted(codes)), named)
    return sound


def caller_entry(
    *claims: cm.Claim,
    held: Iterable[cm.Claim] = (),
    file: str | None = None,
    of: str = "",
) -> ClaimEntry:
    """:func:`~pitloom.core.legacy_entry.claims_entry` for *claims* made
    from what a library caller may have set, each less a bad entry of
    ``agrees`` (:func:`~pitloom.core.agrees_left_out.kept_agrees`), *held*
    as they are. The error names the field *of*, the caller's entry the
    claims were made from, where it is not their own.

    Raises:
        pitloom.messages.CodedValueError: One of *claims* breaks a rule, or
            has no source where an entry needs one (``claim-invalid/entry``).
    """
    return claims_entry(*(_checked(claim, file, of) for claim in claims), held=held)
