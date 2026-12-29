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

from pitloom.core import base_model_conflict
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
from tests._claim_entries import words_entry

_ALL, _ONE, _GONE = cm.COEXISTING, cm.SELECTED, cm.PASSED_OVER
_CARD, _HUB, _GGUF = "README.md", "Hugging Face Hub API", "m.gguf"
_HERE = "tests/core/test_base_model_conflict_relation.py"
_CALLER = "tests/_base_model_steps.py"
_URL_A = "https://huggingface.co/org/a"
_OF_A = "of the base model org/a"

caller, card, related, tags = Steps.caller, Steps.card, Steps.related, Steps.tags


def entered(entry: str) -> Step:
    """A library caller's own *entry* of the relation, or the words of it."""
    if not isinstance(entry, cm.ClaimText):
        entry = words_entry("base_model_relation", entry, _CALLER)

    def step(model: AiModelMetadata, _: Path) -> None:
        model.provenance["base_model_relation"] = entry

    return step


def retagged(word: str) -> Step:
    """A library caller's *word* in the place of the first tag's."""

    def step(model: AiModelMetadata, _: Path) -> None:
        model.base_model_relations = {"org/a": word}

    return step


def converted(model: AiModelMetadata, _: Path) -> None:
    """The file states that the model was converted from its first base."""
    source = cm.SourceRef(label=_GGUF, kind=cm.KIND_ARTIFACT_CONTENT, location="k")
    claim = replace(claims_in(model, "base_model")[0], source=source)
    claim = replace(claim, field="base_model_relation")
    model.base_model_details = {0: BaseDetail(False, organization="org")}
    model.base_model_relations_at = {0: ("converted",)}
    model.provenance["base_model_relation"] = claims_entry(claim)
    mark_read(model)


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
        pytest.param(
            [tags("org/a", "finetune"), related({0: ("merge",)})],
            "source-order",
            [(_ONE, "merge", _CALLER, []), (_GONE, "finetune", _HUB, [])],
            id="caller-over-the-one-tag",
        ),
        pytest.param(
            [tags("org/a", "merge", card="distill"), related({0: ("merge",)})],
            "source-order",
            [(_ONE, "merge", _CALLER, [_HUB]), (_GONE, "distill", _CARD, [])],
            id="caller-as-the-tag-over-the-card",
        ),
        pytest.param(
            [tags("org/a", "finetune", card="distill")],
            "no-rule",
            [(_ALL, "distill", _CARD, []), (_ALL, "finetune", _HUB, [])],
            id="one-tag-beside-the-card-s",
        ),
        pytest.param(
            [
                tags("org/a", "finetune"),
                card("base_model: org/a\nbase_model_relation: quantized"),
            ],
            "source-order",
            [(_ONE, "quantized", _CARD, []), (_GONE, "finetune", _HUB, [])],
            id="a-hub-word-of-the-card-over-the-tag",
        ),
        pytest.param(
            [
                card("base_model: org/a\nbase_model_relation: distill"),
                related({0: ("merge",)}),
            ],
            "source-order",
            [(_ONE, "merge", _CALLER, []), (_GONE, "distill", _CARD, [])],
            id="caller-over-the-card-no-tag",
        ),
        pytest.param(
            [
                converted,
                card("base_model: org/a\nbase_model_relation: quantized"),
            ],
            "no-rule",
            [(_ALL, "converted", _GGUF, []), (_ALL, "quantized", _CARD, [])],
            id="file-and-card",
        ),
        pytest.param(
            [converted, related({0: ("merge",)}), entered("mine")],
            "source-order",
            [(_ONE, "merge", _CALLER, []), (_GONE, "converted", _GGUF, [])],
            id="caller-over-the-file",
        ),
        pytest.param(
            [tags("org/a", "finetune"), entered("mine"), retagged("merge")],
            "source-order",
            [(_ONE, "merge", _CALLER, []), (_GONE, "finetune", _HUB, [])],
            id="caller-changes-the-tag-s-word",
        ),
    ],
)
def test_the_record_of_the_relation(
    tmp_path: Path, steps: list[Step], rule: str, rows: list[Row]
) -> None:
    model = met(tmp_path, read_model("org/a"), *steps)
    assert records_of(model)[-1] == ("base_model_relation", rule, rows)


def test_a_caller_s_relation_stands_by_the_caller_s_claim(tmp_path: Path) -> None:
    """The one its entry has, or, with none, one made for it; never the claim
    of a card that states another."""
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
        words_entry("base_model_relation", "mine", _CALLER)
        if replaced
        else claims_entry(tag, of_file)
    )
    _, rule, rows = records_of(with_caller_bases(model))[-1]
    label = _CALLER if replaced else "m.gguf"
    assert (rule, rows[0]) == ("source-order", (_ONE, "converted", label, []))
    (record,) = conflicts_of(with_caller_bases(model))
    words = f"mine, {_OF_A}" if replaced else _OF_A
    assert record.candidates[0].claim.note == words


@pytest.mark.parametrize(
    "steps",
    [
        [tags("org/a", "finetune", "finetune")],
        [
            tags("org/a", "finetune"),
            card("base_model: org/a\nbase_model_relation: finetune"),
        ],
        [tags("org/a", "finetune"), related({0: ("finetune",)})],
        [converted, card("base_model: org/a")],
        [tags("org/z", "finetune", "quantized")],
    ],
    ids=["two-tags", "tag-and-card", "tag-and-caller", "file-alone", "of-no-base"],
)
def test_no_record_where_all_state_one_relation(
    tmp_path: Path, steps: list[Step]
) -> None:
    model = met(tmp_path, read_model("org/a"), *steps)
    assert not records_of(model)
    assert not base_model_conflicts(model, own_name_key(model)).agreed


def test_a_base_model_linked_to_is_in_no_note_of_one_that_is_not(
    tmp_path: Path,
) -> None:
    model = met(tmp_path, read_model("org/a"), tags("org/A", "finetune", "merge"))
    assert model.base_model_tag_relations
    assert not base_model_conflicts(model, own_name_key(model)).unlinked


def test_the_records_are_in_the_order_of_the_base_models(tmp_path: Path) -> None:
    """A tag's statement is read after a caller's of a later base model."""
    steps = [tags("org/a", "finetune", "merge"), related({1: ("merge",)})]
    model = met(tmp_path, read_model("org/a", "org/b"), *steps)
    tagged = model.base_model_tag_relations[0]
    model.base_model_tag_relations += (tagged._replace(base="org/b"),)
    notes = [r.candidates[0].claim.note for r in conflicts_of(model)]
    assert notes == [_OF_A, "of the base model org/b"]


def test_a_relation_of_a_base_model_known_by_its_display_name(tmp_path: Path) -> None:
    """The statement held names it as the file does, not as a repository."""
    model = read_model("llama-3")
    model.base_model_details = {0: BaseDetail(True, version="3.1")}
    mark_read(model)
    text = "base_model: llama-3\nbase_model_relation: quantized"
    found = met(tmp_path, model, card(text), related({0: ("merge",)}))
    fields = [
        (field, [row[:3] for row in rows]) for field, _, rows in records_of(found)
    ]
    assert fields == [
        ("base_model", [(_ALL, "llama-3", _GGUF), (_ALL, "llama-3", _CARD)]),
        (
            "base_model_relation",
            [(_ONE, "merge", _CALLER), (_GONE, "quantized", _CARD)],
        ),
    ]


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
    ((claim, note),) = base_model_conflicts(gone, own_name_key(gone)).unlinked
    assert claim.source == record.candidates[0].claim.source
    if len(base) > 1024:
        assert notes[0].startswith("of the base model org/zz")
        assert len(notes[0]) == len("of the base model ") + 1024
        named = notes[0].removeprefix("of the base model ")
    assert notes == [f"of the base model {named}"] * 2
    want = f"finetune, quantized of the base model {named}, which is not linked"
    assert note == want


def test_every_relation_to_a_base_not_linked_is_noted_by_its_source(
    tmp_path: Path,
) -> None:
    """A model file's, a card's and a caller's, each once, whatever the
    spelling; a word is masked and cut as a base model's name is."""
    model = read_model("org/a", _URL_A)
    model.base_model_relations_at = {0: ("converted",)}
    (claim, _) = claims_in(model, "base_model")
    of_file = replace(claim, field="base_model_relation")
    model.provenance["base_model_relation"] = claims_entry(of_file)
    mark_read(model)
    steps = [
        related({0: ("merge",)}),
        card("base_model: org/a\nbase_model_relation: 'https://u:s3cret@h.co/x'"),
        caller(["org/b"]),
    ]
    found = with_caller_bases(met(tmp_path, model, *steps))
    gone = base_model_conflicts(found, own_name_key(found)).unlinked
    assert [(one.kind, note) for one, note in gone] == [
        (kind, f"{word} of the base model org/a, which is not linked")
        for kind, word in (
            (cm.KIND_ARTIFACT_CONTENT, "converted"),
            (cm.KIND_CALLER, "merge"),
            (cm.KIND_CARD, "https://***:***@h.co/x"),
        )
    ]


def test_two_base_models_not_linked_have_a_note_each(tmp_path: Path) -> None:
    steps = [tags(base, "finetune") for base in ("org/x", "org/y", "ORG/X")]
    model = read_model("org/a")
    held: tuple[RelationStatements, ...] = ()
    for step in steps:
        model = met(tmp_path, model, step)
        held += model.base_model_tag_relations
    model.base_model_tag_relations = held
    gone = base_model_conflicts(model, own_name_key(model)).unlinked
    assert [note for _, note in gone] == [
        f"finetune of the base model {base}, which is not linked"
        for base in ("org/x", "org/y")
    ]


def test_two_spellings_of_one_base_have_one_record_of_its_relation(
    tmp_path: Path,
) -> None:
    """Of every statement of either; the ``Note`` of each has the first
    spelling, of the base model linked to."""
    model = read_model("org/a", _URL_A)
    found = met(tmp_path, model, tags("org/a", "finetune", "quantized"))
    first, second = found.base_model_tag_relations
    (tag,) = first.statements
    assert tag.claim.source is not None
    source = replace(tag.claim.source, location="#/tags/9")
    found.base_model_tag_relations = (
        first,
        second,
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


@pytest.mark.parametrize(
    ("value", "note"),
    [(None, "own"), ("finetune", "own"), ("adapter", None)],
    ids=["of-any", "of-it", "of-another"],
)
def test_a_caller_s_claim_is_of_the_relation_it_states(
    value: str | None, note: str | None
) -> None:
    own = replace(caller_claim("base_model_relation", "own"), value=value)
    model = AiModelMetadata(
        name="m", provenance={"base_model_relation": cm.claim_text(own)}
    )
    # pylint: disable-next=protected-access
    assert base_model_conflict._relation_claim(model, "finetune").note == note
