# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.base_model_conflict: what becomes of statements that
make no record, and what a record says beside its rule.

See also: test_base_model_conflict.py (the rows) and
test_base_model_conflict_relation.py (the relation to a base model).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.base_model_caller import with_caller_bases
from pitloom.core.base_model_conflict import (
    NONE_NOTE,
    OWN_BASE_NOTE,
    base_model_conflicts,
)
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_model_statements import BaseStatement
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich._readme_base_conflict import FILE_ONLY_NOTE
from tests._base_model_steps import (
    Step,
    Steps,
    claims_in,
    conflicts_of,
    met,
    read_model,
    records_of,
)
from tests._claim_entries import words_entry

caller, card, weights = Steps.caller, Steps.card, Steps.weights


def test_an_entry_the_caller_gave_that_has_no_claim_of_each_is_its_own() -> None:
    """No assembler hands one over (it settles the model first)."""
    model = read_model("org/a")
    (claim,) = claims_in(model, "base_model")
    other = replace(claim, source=cm.SourceRef(label="c.md", kind=cm.KIND_CARD))
    by_hand = words_entry("base_model", "by hand")
    twice = claims_entry(held=(claim, claim))
    for entry, words in ((by_hand, "by hand"), (twice, None)):
        model.provenance["base_model"] = entry
        model.base_model_conflicts = (BaseStatement("org/b", other),)
        (found,) = conflicts_of(model)
        stands, passed = (one.claim for one in found.candidates)
        assert (stands.asserter, stands.note) == (cm.SBOM_AUTHOR, words)
        assert passed.value == "org/b"


def test_one_value_left_is_no_conflict_and_says_who_agrees(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = read_model("org/a")
    (claim,) = claims_in(model, "base_model")
    other = replace(claim, source=cm.SourceRef(label="c.md", kind=cm.KIND_CARD))
    held = (BaseStatement("org/a", claim), BaseStatement("org/A", other))
    model.base_model_conflicts = held
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = base_model_conflicts(model, own_name_key(model))
    assert not found.records and not caplog.records
    ((stands),) = found.agreed
    assert (stands.field, stands.source) == ("base_model", claim.source)
    assert [one.source for one in stands.agrees] == ["c.md"]
    # One that is passed over stands for nothing.
    model.base_models, model.base_model_conflicts = None, held[:1]
    assert base_model_conflicts(model, own_name_key(model)) == ([], [], [])


@pytest.mark.handed_in_bad_data
def test_a_nameless_source_that_agrees_costs_no_record() -> None:
    """It alone is left out, said; those with a name stay."""
    model = read_model("org/a")
    (claim,) = claims_in(model, "base_model")
    nameless = replace(claim, source=cm.SourceRef(label=" ", kind=cm.KIND_CARD))
    named = replace(
        nameless,
        source=cm.SourceRef(label="c.md", kind=cm.KIND_CARD),
        agrees=(cm.Agreeing(source=""), cm.Agreeing(source="k")),
    )
    model.base_model_conflicts = (
        BaseStatement("org/A", nameless),
        BaseStatement("org/A", named),
        BaseStatement("org/b", replace(claim, asserter=cm.OTHER_PARTY)),
    )
    ((_, _, rows),) = records_of(model)
    assert [row[1:] for row in rows] == [
        ("org/a", "m.gguf", ["c.md", "k"]),
        ("org/b", "m.gguf", []),
    ]


def test_a_record_that_breaks_its_rules_is_said_and_left_out(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The claim a library caller gives of its base model has no ``Kind``."""
    model = read_model("org/a")
    model.base_models = ["org/b"]
    model.provenance["base_model"] = cm.ClaimText("Source: my notes")
    model = with_caller_bases(model)
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert not conflicts_of(model)
    (line,) = caplog.records
    code = getattr(line, "pitloom_code", None)
    assert code == "model-field-invalid/base-model-record"
    assert (
        "record of base_model breaks its rules (facet-missing, kind-missing)"
        in line.message
    )


def test_a_card_after_an_entry_that_breaks_its_rules_is_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A library caller's hand-written claims stay as they are, the card's
    after them; each record they break is said, and none is raised."""
    model = read_model("org/a")
    for field in ("base_model", "base_model_relation"):
        model.provenance[field] = cm.ClaimText("Source: my notes")
    model.base_model_relations_at = {0: ("merge",)}
    text = "base_model: [org/a, org/b]\nbase_model_relation: finetune"
    model = met(tmp_path, model, card(text))
    for field in ("base_model", "base_model_relation"):
        found = [one.source and one.source.label for one in claims_in(model, field)]
        assert found == ["my notes", "README.md"]
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert not conflicts_of(model)
    codes = [getattr(line, "pitloom_code", None) for line in caplog.records]
    assert codes == ["model-field-invalid/base-model-record"] * 2


@pytest.mark.parametrize(
    ("steps", "rule", "notes"),
    [
        pytest.param(
            [weights("gpt2"), caller(["org/z", "org/me"]), card("base_model: []")],
            "basis-order",
            [
                None,
                f"{NONE_NOTE}, passed over by strength",
                None,
                "passed over by source-order",
                OWN_BASE_NOTE,
            ],
            id="basis-order",
        ),
        pytest.param(
            [caller(["org/z"]), card("base_model: []")],
            "source-order",
            [None, f"{NONE_NOTE}, passed over by strength", None],
            id="source-order",
        ),
        pytest.param(
            [card("base_model: []")],
            "strength",
            [FILE_ONLY_NOTE, NONE_NOTE],
            id="strength",
        ),
    ],
)
def test_one_passed_over_by_another_rule_says_so(
    tmp_path: Path, steps: list[Step], rule: str, notes: list[str | None]
) -> None:
    (found,) = conflicts_of(met(tmp_path, read_model("org/a"), *steps))
    assert found.rules == (("base_model", rule),)
    said = {(c.claim.value, c.claim.note) for c in found.candidates}
    assert sorted(str(note) for _, note in said) == sorted(map(str, notes))
