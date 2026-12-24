# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Hub relation tags naming one base model the card states with two
relations, the card stating none: the first tag's relation, in tag order,
is on the edge; one ``INFO:`` per model names the base model and the
relation kept; a ``conflict/1`` record of ``base_model_relation`` holds
each tag's relation, the first first.

See also: :mod:`tests.assemble.test_model_derivations_surfaces` (a tag
naming no stated base) and :mod:`tests.extract.remote.test_hub_route_claims`
(the relation's claim).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_models import (
    CARD_NO_BASE_DRAWN_NOTE,
    CARD_STATES_NO_BASE_NOTE,
)
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import conflict_candidates, record_of
from pitloom.extract.remote.huggingface import read_huggingface
from tests._author_routes import CREATED
from tests._conflicts import held_as
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

_OWN = "acme/model"
_CODE = "model-field-conflict/base-relation-tags"
_TAG = "Source: Hugging Face Hub API | Kind: registry | Location: #/tags/{} "
_SAYS = (
    "| Asserter: other-party | Method: parsed | Technique: tag-prefix | Basis: inferred"
)


def _run(
    card: dict[str, Any], tags: list[str], caplog: pytest.LogCaptureFixture
) -> tuple[list[str | None], list[dict[str, Any]], list[str]]:
    """The comments of the ``descendantOf`` edges, the candidates of each
    ``base_model_relation`` conflict record and the coded lines said."""
    caplog.set_level(logging.INFO, logger="pitloom")
    with _patch_hf_calls(
        card_data=card, hub_info={"id": _OWN, "author": "acme", "tags": tags}
    ):
        text = generate_model_sbom(_OWN, creation_metadata=CREATED)
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    comments = [
        e.get("comment") for e in graph if e.get("relationshipType") == "descendantOf"
    ]
    statements = [
        json.loads(e["statement"])
        for e in graph
        if e.get("type") == "Annotation" and '"kind":"conflict"' in e["statement"]
    ]
    records = [s for s in statements if s["field"] == "base_model_relation"]
    said = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == _CODE
    ]
    return comments, records, said


@pytest.mark.parametrize(
    ("tags", "kept", "other"),
    [
        (
            ["base_model:quantized:O/B", "base_model:finetune:o/b"],
            "quantized",
            "finetune",
        ),
        (
            ["base_model:finetune:o/b", "base_model:quantized:O/B"],
            "finetune",
            "quantized",
        ),
        (["base_model:merge:o/b", "base_model:adapter:o/b"], "merge", "adapter"),
    ],
    ids=["two-spellings", "two-spellings-reversed", "one-spelling-twice"],
)
def test_the_first_tag_s_relation_is_kept_and_said(
    tags: list[str], kept: str, other: str, caplog: pytest.LogCaptureFixture
) -> None:
    comments, records, said = _run({"base_model": "o/b"}, tags, caplog)
    assert comments == [f"derivation: {kept}"]
    (record,) = records
    assert record["candidates"] == [
        {"role": "declared", "source": _TAG.format(0) + _SAYS, "value": kept},
        {"role": "declared", "source": _TAG.format(1) + _SAYS, "value": other},
    ]
    (line,) = said
    assert "state two relations of 1 base model(s), the first o/b" in line
    assert line.endswith(f"the first tag's kept: '{kept}'")


def test_each_base_model_with_two_relations_has_its_record_said_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    tags = [
        "base_model:quantized:o/a",
        "base_model:finetune:o/b",
        "base_model:merge:O/A",
        "base_model:adapter:O/B",
    ]
    comments, records, said = _run({"base_model": ["o/a", "o/b"]}, tags, caplog)
    assert sorted(c or "" for c in comments) == [
        "derivation: finetune",
        "derivation: quantized",
    ]
    assert [[c["value"] for c in r["candidates"]] for r in records] == [
        ["quantized", "merge"],
        ["finetune", "adapter"],
    ]
    (line,) = said
    assert "of 2 base model(s), the first o/a" in line


def _hub_model(
    word: str, tags: list[str], bases: list[str] | None = None
) -> AiModelMetadata:
    """The Hub model whose card states *word* of *bases* and one dataset."""
    card = {"base_model": bases or ["o/b"], "base_model_relation": word}
    card["datasets"] = ["o/d"]
    info = {"id": _OWN, "author": "acme", "tags": tags}
    with _patch_hf_calls(card_data=card, hub_info=info):
        return read_huggingface(_OWN)


@pytest.mark.parametrize(
    ("tags", "gone"),
    [
        (["quantized:o/b", "finetune:O/B"], ["finetune"]),
        # A tag that repeats the first's relation, and one that repeats
        # another's: each has a place of its own.
        (["quantized:o/b", "finetune:o/b", "quantized:O/B"], ["finetune", "quantized"]),
        (["quantized:o/b", "merge:o/b", "merge:o/b"], ["merge", "merge"]),
    ],
    ids=["two", "the-first-repeated", "another-repeated"],
)
def test_the_first_tag_is_the_one_selected(tags: list[str], gone: list[str]) -> None:
    info = {"id": _OWN, "tags": [f"base_model:{tag}" for tag in tags]}
    with _patch_hf_calls(card_data={"base_model": "o/b"}, hub_info=info):
        model = read_huggingface(_OWN)
    (held,) = model.base_model_relation_conflicts
    assert held_as(held) == (
        [(cm.SELECTED, "quantized"), *((cm.PASSED_OVER, word) for word in gone)],
        cm.RULE_SOURCE_ORDER,
    )
    record = record_of(held)
    assert record is not None and record.field == "base_model_relation"
    for index, one in enumerate(record.candidates):
        assert (one.claim.asserter, one.claim.basis) == (cm.OTHER_PARTY, cm.INFERRED)
        assert one.claim.source is not None
        assert one.claim.source.location == f"#/tags/{index}"
    assert {c["role"] for c in conflict_candidates([held])} == {"declared"}


def _relation_claims(model: AiModelMetadata) -> list[tuple[str, str]]:
    """The kind of source and the location of each relation claim."""
    entry = model.provenance["base_model_relation"]
    assert isinstance(entry, cm.ClaimText)
    claims = [c.source for c in entry_claims(entry) or ()]
    return [(str(s.kind), str(s.location)) for s in claims if s is not None]


_CARD_CLAIM = ("card", "#/base_model_relation")


@pytest.mark.parametrize(
    ("word", "tags", "claims", "role", "cites"),
    [
        (
            "distill",
            ["x", "base_model:adapter:o/z", "base_model:finetune:O/B"],
            [_CARD_CLAIM, ("registry", "#/tags/2")],
            "finetunedOn",
            "#/tags/2",
        ),
        # No GGUF source's: a word the Hub does not define.
        (
            "converted",
            ["base_model:adapter:o/b"],
            [_CARD_CLAIM, ("registry", "#/tags/0")],
            "finetunedOn",
            "#/tags/0",
        ),
        (
            "none",
            ["base_model:FineTune:o/b"],
            [("registry", "#/tags/0")],
            "finetunedOn",
            "#/tags/0",
        ),
        ("distill", ["base_model:finetune:o/z"], [_CARD_CLAIM], "trainedOn", None),
        (
            "Finetune",
            ["base_model:adapter:o/b"],
            [_CARD_CLAIM],
            "finetunedOn",
            "#/base_model_relation",
        ),
    ],
    ids=[
        "unknown-and-tag",
        "a-card-s-converted-and-tag",
        "tag-in-another-case",
        "unknown-and-another-s-tag",
        "known-in-another-case",
    ],
)
def test_a_card_s_word_beside_a_tag(
    word: str,
    tags: list[str],
    claims: list[tuple[str, str]],
    role: str,
    cites: str | None,
) -> None:
    """A word the Hub does not define stands beside a tag's relation of the
    base model, each with its claim; the known one implies the datasets'
    role, at its own source."""
    model = _hub_model(word, tags)
    assert _relation_claims(model) == claims
    (dataset,) = model.datasets
    assert dataset.relationship_type == role
    entry = str(dataset.metadata.provenance.get("relationship_type", ""))
    assert (cites or "") in entry
    assert ("(Hub tag only)" in entry) == ("/tags/" in str(cites))


def test_an_unknown_word_beside_the_tags_of_two_bases(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Each base model's first tag has its claim; a disagreement of tags
    that are drawn is recorded."""
    tags = ["base_model:merge:o/b", "base_model:adapter:o/a", "base_model:merge:o/a"]
    bases = ["o/a", "o/b", "o/c"]
    model = _hub_model("distill", tags, bases)
    assert _relation_claims(model) == [
        _CARD_CLAIM,
        ("registry", "#/tags/0"),
        ("registry", "#/tags/1"),
    ]
    card = {"base_model": bases, "base_model_relation": "distill"}
    comments, records, said = _run(card, tags, caplog)
    assert sorted(str(c) for c in comments if c) == [
        "derivation: adapter, distill",
        "derivation: distill",
        "derivation: merge, distill",
    ]
    assert len(records) == len(said) == 1


@pytest.mark.parametrize(
    ("bases", "note"),
    [
        ({"base_model": "UNKNOWN"}, CARD_NO_BASE_DRAWN_NOTE),
        ({"base_model": "none"}, CARD_STATES_NO_BASE_NOTE),
        ({"base_model": []}, CARD_STATES_NO_BASE_NOTE),
        ({"base_model": "Acme/Model"}, CARD_NO_BASE_DRAWN_NOTE),
    ],
    ids=["placeholder", "none", "empty-list", "itself"],
)
@pytest.mark.parametrize(
    ("word", "tag", "sources", "role"),
    [
        ("adapter", None, ["card"], "finetunedOn"),
        ("finetune", "base_model:merge:o/b", ["card"], "finetunedOn"),
        ("distill", None, ["card"], "trainedOn"),
        ("distill", "base_model:merge:o/b", ["card", "registry"], "trainedOn"),
    ],
    ids=["known", "known-and-tag", "unknown", "unknown-and-tag"],
)
def test_the_relation_of_a_card_that_names_no_base_model_is_recorded(
    bases: dict[str, Any],
    note: str,
    word: str,
    tag: str | None,
    sources: list[str],
    role: str,
) -> None:
    """Of none, and noted so, as a local card's is; its role of the
    datasets too."""
    card = {**bases, "base_model_relation": word, "datasets": ["o/d"]}
    info = {"id": _OWN, "author": "acme", "tags": [tag] if tag else []}
    with _patch_hf_calls(card_data=card, hub_info=info):
        model = read_huggingface(_OWN)
        text = generate_model_sbom(_OWN, creation_metadata=CREATED)
    assert model.extra_data["hf.base_model_relation"] == word
    assert [kind for kind, _ in _relation_claims(model)] == sources
    entry = model.provenance["base_model_relation"]
    assert isinstance(entry, cm.ClaimText)
    claims = entry_claims(entry) or ()
    assert [c.note for c in claims] == [note, None][: len(claims)]
    assert [d.relationship_type for d in model.datasets] == [role]
    assert "descendantOf" not in text


@pytest.mark.parametrize("bases", [{}, {"base_model": None}], ids=["absent", "null"])
@pytest.mark.parametrize("tag", ["x", "base_model:o/b"], ids=["no-tag", "tag"])
def test_a_relation_with_no_base_model_is_the_card_s_unless_a_tag_names_one(
    bases: dict[str, Any], tag: str
) -> None:
    card = {**bases, "base_model_relation": "adapter", "datasets": ["o/d"]}
    with _patch_hf_calls(card_data=card, hub_info={"id": _OWN, "tags": [tag]}):
        model = read_huggingface(_OWN)
    entry = model.provenance.get("base_model_relation")
    role = model.datasets[0].relationship_type
    if tag != "x":
        assert (entry, role) == (None, "trainedOn")
        return
    assert isinstance(entry, cm.ClaimText)
    notes = [(c.source and c.source.kind, c.note) for c in entry_claims(entry) or ()]
    assert notes == [("card", CARD_NO_BASE_DRAWN_NOTE)]
    assert role == "finetunedOn"
    assert model.extra_data["hf.base_model_relation"] == "adapter"


def test_a_cut_word_says_so() -> None:
    model = _hub_model("x" * 2000, [])
    assert "Change: cut" in model.provenance["base_model_relation"]


@pytest.mark.parametrize(
    ("card", "tags"),
    [
        # The card states the relation: no tag's is on the edge.
        (
            {"base_model": "o/b", "base_model_relation": "adapter"},
            ["base_model:quantized:O/B", "base_model:finetune:o/b"],
        ),
        # One relation in two spellings.
        (
            {"base_model": "o/b"},
            ["base_model:quantized:O/B", "base_model:quantized:o/b"],
        ),
        # Tags naming no base model the card states.
        (
            {"base_model": "o/c"},
            ["base_model:quantized:O/B", "base_model:finetune:o/b"],
        ),
        # No card base model.
        ({}, ["base_model:quantized:O/B", "base_model:finetune:o/b"]),
    ],
    ids=["card-relation", "one-relation", "no-stated-base", "no-card-base"],
)
def test_no_record_without_two_relations_on_an_edge(
    card: dict[str, Any], tags: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    _, records, said = _run(card, tags, caplog)
    assert records == []
    assert said == []
