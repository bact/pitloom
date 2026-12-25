# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the precedence of a recorded entry in the claim form
(:class:`~pitloom.core.claim.ClaimText`): ranked by its ``Basis``, in the
order of today's levels; any other string ranked as today.

See also: tests/core/test_evidence.py (today's form),
:mod:`pitloom.core.evidence`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.core.claim import (
    BASES,
    LEGACY_MAPPINGS,
    Claim,
    ClaimText,
    SourceRef,
    claim_string,
    parse_claim_string,
)
from pitloom.core.evidence import (
    _BASIS_RANK,
    _RANK,
    LEVEL_BASIS,
    OVER_DATASET_HASH_SIZE,
    Fact,
    _entry_rank,
    readable_basis,
    record_fact,
)

_FIELD = "verified_using"


def _claim(basis: str) -> ClaimText:
    """A claim string of *basis*, marked (as a writer will mark it)."""
    claim = Claim(
        field=_FIELD,
        source=SourceRef(label="data.bin", kind="artifact-content"),
        asserter="sbom-tool",
        method="derived",
        technique="content-hash",
        basis=basis,  # type: ignore[arg-type]
    )
    return ClaimText(claim_string(claim))


def test_the_basis_order_is_the_order_of_the_levels() -> None:
    """Both forms rank alike: each level as the basis it is written as, and
    each ``Evidence`` row of the legacy mapping as its basis; every basis
    has a rank, in the order of basis.md's precedence."""
    assert set(_BASIS_RANK) == set(BASES)
    for level, rank in _RANK.items():
        assert _BASIS_RANK[LEVEL_BASIS[level]] == rank, level
    rows = [row for row in LEGACY_MAPPINGS if row.family == "evidence"]
    assert len(rows) == 7
    for row in rows:
        assert row.basis is not None
        assert _BASIS_RANK[row.basis] == _RANK[row.legacy], row
    order = ["not-measured", "lower-bound", "declared", "measured"]
    assert [_BASIS_RANK[b] for b in order] == sorted(_BASIS_RANK[b] for b in order)
    assert len({_BASIS_RANK[b] for b in order}) == 4
    assert _BASIS_RANK["detected"] == _BASIS_RANK["inferred"] == _BASIS_RANK["declared"]


@pytest.mark.parametrize("basis", BASES)
def test_a_claim_string_ranks_by_its_basis(basis: str) -> None:
    assert _entry_rank(_claim(basis)) == _BASIS_RANK[basis]


@pytest.mark.parametrize(
    "entry",
    [
        "Source: data.bin | Basis: not-measured",
        claim_string(Claim(field=_FIELD, basis="not-measured")),
        "Source: data.bin | Evidence: measured_stat",
        "Source: data.bin | Evidence: not_measured | Reason: x",
    ],
    ids=["text", "unmarked-claim", "old-measured", "old-not-measured"],
)
def test_a_plain_string_ranks_as_declared(entry: str) -> None:
    """A string with no claim is a statement, whatever its text says: no
    guess from its keys, those of a claim or of the old form."""
    assert _entry_rank(entry) == _RANK["declared"]


@pytest.mark.parametrize(
    "entry",
    [
        ClaimText("Basis: known"),
        ClaimText("Basis: measured | Zzz: x"),
        ClaimText("Source: data.bin"),
        ClaimText(""),
    ],
    ids=["bad-basis", "bad-key", "no-basis", "empty"],
)
def test_a_claim_string_that_cannot_be_read_ranks_as_declared(entry: str) -> None:
    """The safe default of an entry with no level, as today."""
    assert _entry_rank(entry) == _RANK["declared"]


def test_the_readable_basis_needs_a_whole_string() -> None:
    assert readable_basis(parse_claim_string("Basis: measured", field="")) == (
        "measured"
    )
    assert readable_basis(parse_claim_string("Basis: measured | x", field="")) is None


def test_a_not_measured_claim_gives_way_to_a_declared_fact() -> None:
    """The misreading this fixes: a new-form ``not-measured`` entry ranked
    as declared and kept a declared fact out."""
    provenance: dict[str, str] = {_FIELD: _claim("not-measured")}
    values: list[str] = []
    entry = _claim("declared")
    record_fact(
        provenance, _FIELD, Fact.declared("ab", "p"), values.append, entry=entry
    )
    assert values == ["ab"]
    assert provenance == {_FIELD: entry}


@pytest.mark.parametrize(
    ("held", "replaced"),
    [("measured", False), ("declared", False), ("lower-bound", True)],
)
def test_a_held_claim_keeps_out_a_fact_of_its_rank_or_lower(
    held: str, replaced: bool
) -> None:
    entry = _claim("detected")
    provenance: dict[str, str] = {_FIELD: _claim(held)}
    record_fact(provenance, _FIELD, Fact.declared("ab", "p"), entry=entry)
    assert provenance == {_FIELD: entry if replaced else _claim(held)}
    kept: dict[str, str] = {_FIELD: _claim(held)}
    unread = Fact[str].not_measured("p", OVER_DATASET_HASH_SIZE)
    record_fact(kept, _FIELD, unread, entry=_claim("not-measured"))
    assert kept == {_FIELD: _claim(held)}
