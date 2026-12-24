# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the record of ``base_model_relation``
(:mod:`pitloom.core.base_model_conflict`): each relation stands by the
statement of the source that states it, a card's before a Hub tag's.

See also: tests/core/test_base_model_conflict.py (``base_model``) and
tests/core/test_base_model_conflict_links.py (each record against the
links of the SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import mark_read, with_caller_bases
from pitloom.core.base_model_conflict import base_model_conflicts
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_model_statements import BaseStatement, RelationStatements
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from tests._base_model_steps import (
    Row,
    Step,
    Steps,
    claims_in,
    conflicts_of,
    met,
    read_model,
    records_of,
)

_ALL, _ONE, _GONE = cm.COEXISTING, cm.SELECTED, cm.PASSED_OVER
_CARD, _HUB = "README.md", "Hugging Face Hub API"
_HERE = "tests/core/test_base_model_conflict_relation.py"
_CALLER = "tests/_base_model_steps.py"
_URL_A = "https://huggingface.co/org/a"
_OF_A = "of the base model org/a"

caller, card, related, tags = Steps.caller, Steps.card, Steps.related, Steps.tags


def entered(entry: str) -> Step:
    """A library caller's own *entry* of the relation."""

    def step(model: AiModelMetadata, _: Path) -> None:
        model.provenance["base_model_relation"] = entry

    return step


@pytest.mark.parametrize(
    ("steps", "rule", "rows"),
    [
        pytest.param(
            [tags("org/a", "finetune", "quantized", "finetune", "finetune")],
            "source-order",
            [(_ONE, "finetune", _HUB, [_HUB]), (_GONE, "quantized", _HUB, [])],
            id="first-tag",
        ),
        pytest.param(
            [
                tags("org/a", "finetune", "quantized"),
                card("base_model: org/A\nbase_model_relation: quantized"),
            ],
            "source-order",
            [(_ONE, "quantized", _CARD, [_HUB]), (_GONE, "finetune", _HUB, [])],
            id="card-states-the-second",
        ),
        pytest.param(
            [
                tags("org/a", "finetune", "quantized"),
                card("base_model: org/a\nbase_model_relation: distill"),
            ],
            "source-order",
            [
                (_ALL, "distill", _CARD, []),
                (_ALL, "finetune", _HUB, []),
                (_GONE, "quantized", _HUB, []),
            ],
            id="a-word-the-hub-lacks-stands-beside",
        ),
        pytest.param(
            [
                tags("org/a", "finetune", "quantized", card="distill"),
                card("base_model: org/a\nbase_model_relation: distill"),
            ],
            "source-order",
            [
                (_ALL, "distill", _CARD, [_CARD]),
                (_ALL, "finetune", _HUB, []),
                (_GONE, "quantized", _HUB, []),
            ],
            id="two-cards-agree",
        ),
        pytest.param(
            [
                tags("org/a", "finetune", "quantized", card="distill"),
                card("base_model: org/a\nbase_model_relation: merge"),
            ],
            "source-order",
            [
                (_ALL, "distill", _CARD, []),
                (_ALL, "merge", _CARD, []),
                (_GONE, "finetune", _HUB, []),
                (_GONE, "quantized", _HUB, []),
            ],
            id="two-cards-differ",
        ),
        pytest.param(
            [tags("org/a", "finetune", "quantized", card="distill"), related({})],
            "source-order",
            [
                (_ONE, "finetune", _HUB, []),
                (_GONE, "distill", _CARD, []),
                (_GONE, "quantized", _HUB, []),
            ],
            id="caller-drops-the-card-s",
        ),
        pytest.param(
            [
                tags("org/a", "finetune", "quantized"),
                card("base_model: org/b\nbase_model_relation: merge"),
            ],
            "source-order",
            [(_ONE, "finetune", _HUB, []), (_GONE, "quantized", _HUB, [])],
            id="card-of-another-base",
        ),
    ],
)
def test_the_record_of_the_relation(
    tmp_path: Path, steps: list[Step], rule: str, rows: list[Row]
) -> None:
    model = met(tmp_path, read_model("org/a"), *steps)
    assert records_of(model)[-1] == ("base_model_relation", rule, rows)


def test_a_caller_s_relation_stands_by_the_caller_s_claim(tmp_path: Path) -> None:
    """The one its entry has, or, with none, one made for it, with the
    caller's own words; never the claim of a card that states another."""
    own = caller_claim("base_model_relation", "own")
    for entry, note in ((None, None), ("words", "words"), (claims_entry(own), "own")):
        steps: list[Step] = [
            tags("org/a", "finetune", "quantized", card="distill"),
            related({0: ("merge",)}),
        ]
        if entry is not None:
            steps.append(entered(entry))
        model = met(tmp_path, read_model("org/a"), *steps)
        assert records_of(model) == [
            (
                "base_model_relation",
                "source-order",
                [
                    (_ONE, "merge", _HERE if note == "own" else _CALLER, []),
                    (_GONE, "distill", _CARD, []),
                    (_GONE, "finetune", _HUB, []),
                    (_GONE, "quantized", _HUB, []),
                ],
            )
        ]
        stands = conflicts_of(model)[0].candidates[0].claim
        assert stands.note == ", ".join(filter(None, [note, _OF_A]))
        held = [c for c in claims_in(model, "base_model_relation") if c.note == note]
        assert [c.asserter for c in held if c.kind == cm.KIND_CALLER] == ["sbom-author"]


@pytest.mark.parametrize("replaced", [False, True])
def test_a_model_file_s_relation_stands_by_the_file_s_claim(
    tmp_path: Path, replaced: bool
) -> None:
    """*replaced*: a caller's own entry took its place."""
    model = read_model("org/a")
    model.base_model_details = {0: BaseDetail(False, organization="org")}
    model.base_model_relations_at = {0: ("converted",)}
    mark_read(model)
    model = met(tmp_path, model, tags("org/a", "finetune", "quantized"))
    (tag,) = claims_in(model, "base_model_relation")
    source = cm.SourceRef(label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT)
    of_file = replace(tag, source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED)
    model.provenance["base_model_relation"] = (
        "mine" if replaced else claims_entry(tag, of_file)
    )
    _, rule, rows = records_of(with_caller_bases(model))[-1]
    label = _CALLER if replaced else "m.gguf"
    assert (rule, rows[0]) == ("source-order", (_ONE, "converted", label, []))
    (record,) = conflicts_of(with_caller_bases(model))
    words = f"mine, {_OF_A}" if replaced else _OF_A
    assert record.candidates[0].claim.note == words


@pytest.mark.parametrize(
    ("base", "named"),
    [
        ("org/a", "org/a"),
        ("https://u:s3cret@h.co/org/a", "https://***:***@h.co/org/a"),
        ("https://h.co/a?token=hf_s3cret", "https://h.co/a?token=***"),
        ("org/" + "z" * 2000, ""),
    ],
    ids=["id", "user-info", "query", "long"],
)
def test_the_note_that_names_a_base_model_masks_and_cuts_it(
    tmp_path: Path, base: str, named: str
) -> None:
    """Of one linked to and of one not: no check of the SBOM's values reads
    a credential in the words of a note."""
    steps = [tags(base, "finetune", "quantized", "finetune")]
    found = met(tmp_path, read_model(base), *steps)
    (record,) = conflicts_of(found)
    notes = [str(one.claim.note) for one in record.candidates]
    gone = met(tmp_path, read_model(base), *steps, caller(None))
    ((claim),) = base_model_conflicts(gone, own_name_key(gone)).unlinked
    assert claim.source == record.candidates[0].claim.source
    if len(base) > 1024:
        assert notes[0].startswith("of the base model org/zz")
        assert len(notes[0]) == len("of the base model ") + 1024
        named = notes[0].removeprefix("of the base model ")
    assert notes == [f"of the base model {named}"] * 2
    want = f"finetune, quantized of the base model {named}, which is not linked"
    assert claim.note == want


def test_two_spellings_of_one_base_have_one_record_of_its_relation(
    tmp_path: Path,
) -> None:
    """Of every statement of either; the ``Note`` of each has the first
    spelling, of the base model linked to."""
    model = read_model("org/a", _URL_A)
    model.base_model_relation_conflicts = ()
    found = met(tmp_path, model, tags("org/a", "finetune", "quantized"))
    tag = found.base_model_relation_conflicts[0].statements[0]
    assert tag.claim.source is not None
    source = replace(tag.claim.source, location="#/tags/9")
    found.base_model_relation_conflicts = (
        found.base_model_relation_conflicts[0],
        RelationStatements(
            _URL_A, (BaseStatement("adapter", replace(tag.claim, source=source)),)
        ),
    )
    (record,) = conflicts_of(found)
    assert [(c.claim.value, c.claim.note) for c in record.candidates] == [
        ("finetune", _OF_A),
        ("quantized", _OF_A),
        ("adapter", _OF_A),
    ]


def test_a_relation_stands_by_the_first_tag_that_states_it(tmp_path: Path) -> None:
    steps = tags("org/a", "finetune", "quantized", "finetune")
    (found,) = conflicts_of(met(tmp_path, read_model("org/a"), steps))
    source = found.candidates[0].claim.source
    assert source is not None and source.location == "#/tags/3"
