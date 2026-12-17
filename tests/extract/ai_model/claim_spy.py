# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A spy on the two printers of an entry, for the facets tests of the
model readers' typed claims (wiring step 3): every claim a reader writes
through :func:`~pitloom.core.legacy_entry.claim_entry` (the claim form) or
:func:`~pitloom.core.legacy_entry.legacy_claim_entry` (today's form, kept
by a licence and by a location of several keys), in order, with the string
it gave.

See also: tests/extract/ai_model/test_model_reader_claims.py,
test_model_reader_claims_keras.py, test_model_reader_claims_formats.py.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from pitloom.core import claim as cm
from pitloom.core import legacy_entry
from pitloom.core.claim.entry import ClaimEntry
from pitloom.extract.ai_model import _content_claims


@dataclass(frozen=True)
class Written:
    """One claim written and the entry it gave."""

    claim: cm.Claim
    entry: str


def spy_claims(monkeypatch: pytest.MonkeyPatch) -> list[Written]:
    """Every claim printed as an entry from now on, of either form:
    through :func:`~pitloom.core.legacy_entry.record_claim` and
    :func:`~pitloom.core.legacy_entry.record_legacy_claim` (which call the
    module's own printers) and the direct calls of the readers' helpers."""
    seen: list[Written] = []
    real_claim = legacy_entry.claim_entry
    real_legacy = legacy_entry.legacy_claim_entry
    real_claims = legacy_entry.claims_entry

    def spy_claim(claim: cm.Claim) -> cm.ClaimText:
        entry = real_claim(claim)
        seen.append(Written(claim, entry))
        return entry

    def spy_legacy(claim: cm.Claim, form: legacy_entry.LegacyForm) -> str:
        entry = real_legacy(claim, form)
        seen.append(Written(claim, entry))
        return entry

    def spy_many(*claims: cm.Claim) -> ClaimEntry:
        entry = real_claims(*claims)
        seen.extend(Written(claim, entry) for claim in claims)
        return entry

    for module, name, spy in (
        (legacy_entry, "claim_entry", spy_claim),
        (legacy_entry, "legacy_claim_entry", spy_legacy),
        (legacy_entry, "claims_entry", spy_many),
        (_content_claims, "claim_entry", spy_claim),
        (_content_claims, "claims_entry", spy_many),
    ):
        monkeypatch.setattr(module, name, spy)
    return seen


def facets(claim: cm.Claim) -> tuple[object, ...]:
    """The facets a site sets: the field, the source's label, kind and
    location, the asserter, the class, the technique, the basis and the
    change's kinds."""
    source = claim.source
    assert source is not None
    kinds = () if claim.change is None else claim.change.kinds
    return (
        claim.field,
        source.label,
        source.kind,
        source.location,
        claim.asserter,
        claim.method,
        claim.technique,
        claim.basis,
        kinds,
    )


def written(seen: list[Written], field: str) -> list[tuple[object, ...]]:
    """The facets of every claim of *field* written, in order, each checked
    against the claim model's rules."""
    found = [w.claim for w in seen if w.claim.field == field]
    for claim in found:
        assert not cm.claim_problems(claim)
    return [facets(claim) for claim in found]


def claim_of(seen: list[Written], field: str) -> cm.Claim:
    """The one claim of *field* written, checked against the claim model's
    rules: for a facet :func:`facets` does not list (a tool, a note)."""
    (claim,) = [w.claim for w in seen if w.claim.field == field]
    assert not cm.claim_problems(claim)
    return claim


def row(field: str, label: str, location: object, *rest: object) -> tuple[object, ...]:
    """The :func:`facets` of a claim of *field* read in the model file
    *label* at *location*; *rest*: the asserter, the class, the technique,
    the basis and the change's kinds, by default a plain read
    (``originator``, ``declared``)."""
    stated = ("originator", None, None, "declared", ())
    return (field, label, "artifact-content", location, *(rest or stated))


#: The facets, after the location, of a value Pitloom looked up for a code
#: the file states.
LOOKED_UP = ("sbom-tool", "derived", "code-lookup", "declared", ())
#: The same of a count Pitloom made.
COUNTED = ("sbom-tool", "derived", "element-count", "measured", ())
#: The same of a value the format's rules imply.
IMPLIED = ("sbom-tool", "synthesized", "format-implied", "inferred", ())
