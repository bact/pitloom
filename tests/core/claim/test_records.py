# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the records of the claim model: frozen, hashable, and every
default means "not written".

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._records`, ``test_vocab.py``.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from pitloom.core.claim import _records
from pitloom.core.claim._defaults import FIELD_DEFAULTS
from pitloom.core.claim._problems import ClaimProblem
from pitloom.core.claim._records import (
    Agreeing,
    Candidate,
    ChangeSteps,
    Claim,
    ConflictRecord,
    Grade,
    SourceOutcome,
    SourceRef,
    StandIn,
)
from pitloom.core.claim._string import ParsedClaim
from pitloom.core.internal_error import InternalError

_SOURCE = SourceRef(label="LICENSE", kind="package-file")

#: One instance of each record, built with its required fields only.
_MINIMAL: tuple[object, ...] = (
    SourceRef(label="pyproject.toml"),
    ChangeSteps(),
    Agreeing(source="LICENSE"),
    Claim(field="license"),
    StandIn(field="name", technique="stand-in-name", value="unknown"),
    SourceOutcome(source=_SOURCE, outcome="failed"),
    Candidate(claim=Claim(field="license", value="MIT"), status="passed-over"),
    Grade((0, 1), "compatible"),
    ConflictRecord(field="license", candidates=()),
)


def test_every_record_has_a_minimal_instance() -> None:
    assert sorted(type(r).__name__ for r in _MINIMAL) == sorted(_records.__all__)


@pytest.mark.parametrize("record", _MINIMAL, ids=lambda r: type(r).__name__)
def test_record_is_frozen_and_hashable(record: object) -> None:
    field = dataclasses.fields(record)[0].name  # type: ignore[arg-type]
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(record, field, "x")
    assert hash(record) == hash(dataclasses.replace(record))  # type: ignore[type-var]


@pytest.mark.parametrize("record", _MINIMAL, ids=lambda r: type(r).__name__)
def test_defaults_mean_not_written(record: object) -> None:
    for f in dataclasses.fields(record):  # type: ignore[arg-type]
        if f.default is not dataclasses.MISSING:
            assert f.default is None or f.default == (), f.name


def test_method_none_differs_from_read() -> None:
    assert Claim(field="license") != Claim(field="license", method="read")


def test_candidate_carries_why_it_was_passed_over() -> None:
    """The rule that shut a candidate out is its own, apart from its
    claim's ``rule`` and ``reason``: the example of the ruling (step 8
    Q13-b)."""
    claim = Claim(field="license", value="GPL-2.0-only", rule="variant-default")
    plain = Candidate(claim=claim, status="passed-over")
    ruled = dataclasses.replace(plain, eligibility_rule="not-comparable")
    assert (plain.eligibility_rule, plain.claim.rule) == (None, "variant-default")
    assert (ruled.eligibility_rule, ruled.claim) == ("not-comparable", claim)
    assert len({plain, ruled}) == 2


@pytest.mark.parametrize(
    ("given", "rule", "eligibility_rule"),
    [
        ({"rule": "not-comparable"}, None, "not-comparable"),
        ({"rule": "variant-default"}, "variant-default", None),
        ({"rule": None, "reason": "near-miss"}, None, None),
        ({}, None, None),
    ],
    ids=["shut-out", "claims-own", "reason", "neither"],
)
def test_a_licence_candidate_given_by_its_facets(
    given: dict[str, Any], rule: str | None, eligibility_rule: str | None
) -> None:
    """The call ``_license_claims_conflict`` makes until it passes a
    claim: the same candidate as from one."""
    claim = Claim(
        field="license",
        value="MIT",
        basis="detected",
        rule=rule,
        reason=given.get("reason"),
    )
    assert Candidate(
        value="MIT", status="passed-over", slot=None, basis="detected", **given
    ) == Candidate(claim=claim, status="passed-over", eligibility_rule=eligibility_rule)
    with pytest.raises(InternalError, match="its facets"):
        Candidate(claim=claim, status="passed-over", value="MIT")


def test_claim_kind_follows_its_source() -> None:
    assert Claim(field="license").kind is None
    assert Claim(field="license", source=SourceRef(label="LICENSE")).kind is None
    assert Claim(field="license", source=_SOURCE).kind == "package-file"


def test_claim_fields_cover_every_key() -> None:
    keys = {
        "source",
        "package",
        "asserter",
        "method",
        "technique",
        "tool",
        "reference",
        "basis",
        "reason",
        "budget",
        "count",
        "change",
        "superseded",
        "rule",
        "value",
        "note",
        "resolutions",
        "expansions",
        "agrees",
    }
    names = {f.name for f in dataclasses.fields(Claim)}
    assert names == keys | {"field", "element"}


@pytest.mark.parametrize(
    ("record", "field"),
    [
        (ClaimProblem("empty-string", "grammar", ""), "place"),
        (ParsedClaim(claim=Claim(field="f")), "problems"),
        (FIELD_DEFAULTS[0], "fixed"),
    ],
    ids=["claim-problem", "parsed-claim", "field-default"],
)
def test_the_other_records_are_frozen(record: object, field: str) -> None:
    """The records of the string and of the defaults are frozen too."""
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(record, field, None)
