# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A derived value takes the weakest basis among its inputs."""

from __future__ import annotations

import pytest

from pitloom.core.claim import Claim, SourceRef, claim_problems
from pitloom.core.claim.derived_basis import DERIVED_BASES, derived_basis
from pitloom.core.internal_error import InternalError


@pytest.mark.parametrize(
    ("inputs", "basis"),
    [
        (("measured",), "measured"),
        (("measured", "measured"), "measured"),
        (("declared",), "declared"),
        (("measured", "declared"), "declared"),
        (("declared", "measured"), "declared"),
    ],
    ids=["read", "all-read", "stated", "one-stated", "one-stated-first"],
)
def test_the_weakest_input_gives_the_basis(inputs: tuple[str, ...], basis: str) -> None:
    assert derived_basis(inputs) == basis
    assert derived_basis(iter(inputs)) == basis  # a generator too


@pytest.mark.parametrize(
    "inputs",
    [
        (),
        ("detected",),
        ("measured", "inferred"),
        ("not-measured",),
        ("Declared",),
        (None, "measured"),  # a claim with no basis: not ordered with a str
        ("declared", 1),
    ],
    ids=["none", "detected", "inferred", "not-measured", "case", "no-basis", "int"],
)
def test_no_input_or_an_unruled_one_is_refused(inputs: tuple[object, ...]) -> None:
    with pytest.raises(InternalError, match="rests on no such inputs"):
        derived_basis(inputs)  # type: ignore[arg-type]


@pytest.mark.parametrize("basis", DERIVED_BASES)
def test_each_basis_it_gives_is_one_a_derived_claim_may_have(basis: str) -> None:
    claim = Claim(
        field="parameter_count",
        source=SourceRef(label="m.gguf", kind="artifact-content"),
        asserter="sbom-tool",
        method="derived",
        technique="element-count",
        basis=derived_basis((basis,)),
    )
    assert not claim_problems(claim)
