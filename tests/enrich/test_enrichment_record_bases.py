# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the ``enrichment/2`` record names of a card's base models and its
relation: each value the run records, by the claim its model has of it, and
no value the run leaves out.

See also: tests/enrich/test_enrichment_record.py (the whole record) and
tests/core/test_base_model_words.py (which words are recorded).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import ClaimText
from pitloom.core.claim.entry import entry_claims
from pitloom.core.model_name_cap import cap_model_name
from pitloom.enrich.readme import ReadmeEnricher
from tests._enrichment import found_fields

pytestmark = pytest.mark.platform  # a card written and read

_BASE = "base_model"
_RELATION = "base_model_relation"
_LONG = "x" * 2000
_CUT = cap_model_name(_LONG)


@pytest.mark.parametrize("held", [None, ["org/held"]], ids=["no-base", "caller"])
@pytest.mark.parametrize(
    ("card", "want", "change"),
    [
        (
            "base_model: org/a\nbase_model_relation: Finetune\n",
            [(_BASE, "org/a"), (_RELATION, "finetune")],
            ("form",),
        ),
        (
            "base_model: org/a\nbase_model_relation: Distill\n",
            [(_BASE, "org/a"), (_RELATION, "Distill")],
            (),
        ),
        (
            f"base_model: org/a\nbase_model_relation: {_LONG}\n",
            [(_BASE, "org/a"), (_RELATION, _CUT)],
            ("cut",),
        ),
        (
            "base_model: [UNKNOWN, org/a, none, 5, org/none]\n",
            [(_BASE, "org/a"), (_BASE, "org/none")],
            (),
        ),
        ("base_model: N/A\nbase_model_relation: unknown\n", [], ()),
        ("base_model: m\nbase_model_relation: none\n", [], ()),
        ("base_model_relation: merge\n", [(_RELATION, "merge")], ()),
    ],
    ids=[
        "hub-word",
        "other-word",
        "cut-word",
        "left-out",
        "placeholder",
        "itself",
        "relation-only",
    ],
)
def test_each_recorded_value_has_the_claim_of_its_entry(
    card: str,
    want: list[tuple[str, str]],
    change: tuple[str, ...],
    held: list[str] | None,
    tmp_path: Path,
) -> None:
    (tmp_path / "README.md").write_text(f"---\n{card}---\n", encoding="utf-8")
    model = AiModelMetadata(name="m", base_models=held)
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    assert found_fields(result) == want
    for added in result.fields:
        entry = model.provenance[added.field]
        assert isinstance(entry, ClaimText)
        stated = [
            dataclasses.replace(claim, field=added.field, value=None)
            for claim in entry_claims(entry) or ()
        ]
        assert stated.count(dataclasses.replace(added.claim, value=None)) == 1
        if added.field == _RELATION:
            steps = added.claim.change
            assert (steps.kinds if steps else ()) == change


def test_none_beside_a_caller_s_base_models_adds_no_field(tmp_path: Path) -> None:
    """The caller's stay, so the card's ``none`` is in the conflict record."""
    (tmp_path / "README.md").write_text("---\nbase_model: none\n---\n", "utf-8")
    alone, stated = (
        AiModelMetadata(name="m"),
        AiModelMetadata(name="m", base_models=["o/x"]),
    )
    fields = [
        found_fields(ReadmeEnricher().enrich(model, model_dir=tmp_path))
        for model in (alone, stated)
    ]
    assert fields == [[(_BASE, "")], []]
    assert (alone.base_models, stated.base_models) == ([], ["o/x"])
    assert not alone.base_model_conflicts and stated.base_model_conflicts
