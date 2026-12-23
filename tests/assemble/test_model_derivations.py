# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a model was derived from a base model, in SPDX 3.0.1: one
``descendantOf`` per base model, its comment ``derivation: <word>``; an
adapter's base also a ``dependsOn`` of scope ``runtime``; the relation of
each base from the statements naming it, else a Hub tag, else the one of
every base; a tag naming no stated base said once.

See also: :mod:`pitloom.assemble.spdx3.model_derivations` (the map) and
:mod:`tests.assemble.test_ai_base_models_several` (several base models).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import base_model_lineage_from
from pitloom.assemble.spdx3.model_derivations import (
    DERIVATION_EDGES,
    derivation_edges,
    fold_derivations,
)
from pitloom.assemble.spdx3.relationship_edges import PROPOSED, SPDX_3_0_1, EdgeSpec
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

from ._base_lineage import context, lineage, said

_DESC = spdx3.RelationshipType.descendantOf
_DEPENDS = spdx3.RelationshipType.dependsOn
_VARIANT = spdx3.RelationshipType.hasVariant
_TAG = "model-field-conflict/base-relation-tag"


@pytest.mark.parametrize(
    "word", ["finetune", "adapter", "quantized", "merge", "converted"]
)
def test_each_relation_is_descendant_of_with_its_word(word: str) -> None:
    edges = derivation_edges([word])
    assert edges[0] == EdgeSpec(_DESC, comment=f"derivation: {word}")
    assert DERIVATION_EDGES[(word, SPDX_3_0_1)][0] == edges[0]


def test_only_the_3_0_1_column_is_written() -> None:
    """The proposed column is the ideal, read by no route; a version with
    no column falls back to a commented ``descendantOf``."""
    assert {version for _, version in DERIVATION_EDGES} == {SPDX_3_0_1, PROPOSED}
    assert derivation_edges(["merge"]) == derivation_edges(["merge"], SPDX_3_0_1)
    assert derivation_edges(["merge"], PROPOSED) == [EdgeSpec("mergedFrom")]
    assert derivation_edges(["merge"], "spdx-3.1") == [
        EdgeSpec(_DESC, comment="derivation: merge")
    ]


@pytest.mark.parametrize(
    ("relations", "comment"),
    [
        ((), None),
        ((" ",), None),
        (("converted", "quantized"), "derivation: quantized, converted"),
        (("zeta", "merge", "alpha"), "derivation: merge, alpha, zeta"),
    ],
    ids=["none", "blank", "map-order", "others-sorted-last"],
)
def test_the_comment_names_each_relation_in_a_stable_order(
    relations: tuple[str, ...], comment: str | None
) -> None:
    assert derivation_edges(relations)[0] == EdgeSpec(_DESC, comment=comment)


def test_a_comma_in_a_word_is_escaped() -> None:
    """Else the word reads as two."""
    (edge,) = derivation_edges(["odd, finetune"])
    assert edge.comment == "derivation: odd\\u002c finetune"


@pytest.mark.parametrize(
    ("comment", "folded"),
    [
        ("derivation: b; derivation: a, b", "derivation: a, b"),
        (
            "note; derivation: converted; x: y; derivation: distill, finetune; z",
            "note; derivation: finetune, converted, distill; x: y; z",
        ),
        ("derivation: b, a", "derivation: b, a"),
        ("x: b; y", "x: b; y"),
        ("derivation: ; derivation: ", ""),
        ("derivation: \\u002c; derivation: a", "derivation: \\u002c, a"),
    ],
    ids=["twice", "among-others", "one-part", "no-part", "no-word", "escaped"],
)
def test_the_derivation_parts_of_a_comment_are_one(comment: str, folded: str) -> None:
    assert fold_derivations(comment) == folded
    assert fold_derivations(folded) == folded


def test_a_known_word_is_read_in_any_case() -> None:
    """On every route: a statement's, a tag's, a caller's one relation."""
    for model in (
        AiModelMetadata(base_model_relations_at={0: (" Adapter",)}),
        AiModelMetadata(base_model_relations={"org/a": "ADAPTER"}),
        AiModelMetadata(base_model_relation="Adapter "),
    ):
        model.name, model.base_models = "m", ["org/a"]
        assert lineage(model)[0][0] == ("org/a", "derivation: adapter")


@pytest.mark.parametrize(
    ("stated", "of_file", "comment"),
    [
        (("distill",), False, "derivation: merge, distill"),
        (("distill",), True, "derivation: merge, distill"),
        (("converted",), False, "derivation: merge, converted"),
        (("converted",), True, "derivation: converted"),
        (("adapter", "distill"), False, "derivation: adapter, distill"),
    ],
    ids=["unknown", "unknown-of-a-file", "a-card-s", "a-source-s", "known"],
)
def test_a_tag_stands_beside_an_unknown_word_only(
    stated: tuple[str, ...], of_file: bool, comment: str
) -> None:
    """``converted`` is known of a GGUF file's own source only."""
    model = AiModelMetadata(
        name="m",
        base_models=["org/a"],
        base_model_details={0: BaseDetail(False)} if of_file else {},
        base_model_relations_at={0: stated},
        base_model_relations={"org/a": "merge"},
    )
    assert lineage(model)[0][0] == ("org/a", comment)


def test_only_an_adapter_runs_on_its_base() -> None:
    """The exact ``dependsOn`` has no comment."""
    assert derivation_edges(["adapter", "converted"]) == [
        EdgeSpec(_DESC, comment="derivation: adapter, converted"),
        EdgeSpec(_DEPENDS, scope=spdx3.LifecycleScopeType.runtime),
        EdgeSpec(_VARIANT, reverse=True),
    ]
    for word in ("finetune", "quantized", "merge", "other"):
        assert [e.rel_type for e in derivation_edges([word])] == [_DESC]


def test_an_adapter_s_base_is_a_runtime_dependency_of_the_model() -> None:
    """The ``dependsOn`` is a LifecycleScopedRelationship, scope
    ``runtime``, between two ``ai_AIPackage`` (dependsOn binds no end
    type: any Element), beside the ``descendantOf``."""
    model = AiModelMetadata(
        name="m", base_models=["org/a"], base_model_relation="adapter"
    )
    edges, exporter = lineage(model)
    assert edges == [("org/a", "derivation: adapter"), ("org/a", None)]
    rels = [o for o in exporter.object_set.objects if isinstance(o, spdx3.Relationship)]
    (depends,) = [r for r in rels if r.relationshipType == _DEPENDS]
    assert isinstance(depends, spdx3.LifecycleScopedRelationship)
    assert depends.scope == spdx3.LifecycleScopeType.runtime
    packages = {
        require_spdx_id(o)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.ai_AIPackage)
    }
    assert {depends.from_, *depends.to} <= packages
    assert all(
        not isinstance(r, spdx3.LifecycleScopedRelationship)
        for r in rels
        if r.relationshipType == _DESC
    )


def test_a_statement_s_relation_is_on_its_base_only() -> None:
    """A card's relation of the bases it names, ``converted`` of a GGUF
    source; a base no statement relates has no comment, and a stated
    relation stands over a tag's."""
    model = AiModelMetadata(
        name="m",
        base_models=["org/a", "org/b", "https://huggingface.co/org/a", "org/c"],
        base_model_relations_at={0: ("converted",), 2: ("quantized",)},
        base_model_relations={"org/a": "finetune", "org/c": "merge"},
    )
    assert lineage(model)[0] == [
        ("org/a", "derivation: quantized, converted"),
        ("org/b", None),
        ("org/c", "derivation: merge"),
    ]


def test_a_statement_naming_several_relates_each() -> None:
    """A card's id naming two releases the file states puts the card's
    relation on both."""
    hub = "https://huggingface.co/org/a"
    model = AiModelMetadata(
        name="m",
        base_models=[hub, hub, "org/a"],
        base_model_details={
            0: BaseDetail(False, "v1", repo=True),
            1: BaseDetail(False, "v2", repo=True),
        },
        base_model_relations_at={2: ("quantized",)},
    )
    assert [comment for _, comment in lineage(model)[0]] == [
        "derivation: quantized",
        "derivation: quantized",
    ]


@pytest.mark.parametrize(
    ("tags", "said_lines"),
    [
        ({"org/a": "finetune"}, []),
        (
            {"org/renamed": "quantized", "org/gone": "merge"},
            [
                "FORMAT=unknown FILE=m: 2 Hub relation tag(s) name no base model "
                "the model states, the first org/renamed; its relation is on no edge"
            ],
        ),
    ],
    ids=["matched", "two-unmatched"],
)
def test_a_tag_naming_no_stated_base_is_said_once(
    caplog: pytest.LogCaptureFixture,
    tags: dict[str, str],
    said_lines: list[str],
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(name="m", base_models=["org/a"], base_model_relations=tags)
    edges, _ = lineage(model)
    assert edges == [("org/a", tags.get("org/a") and "derivation: finetune")]
    assert said(caplog, _TAG) == said_lines
    caplog.clear()
    lineage(model, run_from=1)  # a fragment: the base document said it
    assert said(caplog, _TAG) == []


def test_only_a_conversion_is_a_variant_of_its_base() -> None:
    assert derivation_edges(["converted"]) == [
        EdgeSpec(_DESC, comment="derivation: converted"),
        EdgeSpec(_VARIANT, reverse=True),
    ]
    for word in ("finetune", "adapter", "quantized", "merge", "other"):
        assert _VARIANT not in [e.rel_type for e in derivation_edges([word])]


def test_a_converted_model_descends_from_its_original_which_has_it_as_variant() -> None:
    """``converted descendantOf original`` and ``original hasVariant
    converted``: SPDX 3.0.1's hasVariant says every ``to`` is a variant of
    the ``from``."""
    model = AiModelMetadata(
        name="m",
        base_models=["org/a"],
        base_model_relations_at={0: ("converted",)},
    )
    _, exporter = lineage(model)
    names = {
        require_spdx_id(o): str(o.name)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.ai_AIPackage)
    }
    found = sorted(
        (
            names[str(r.from_)],
            str(r.relationshipType).rsplit("/", 1)[-1],
            [names[str(t)] for t in r.to],
            r.comment,
        )
        for r in exporter.object_set.objects
        if isinstance(r, spdx3.Relationship)
    )
    assert found == [
        ("m", "descendantOf", ["org/a"], "derivation: converted"),
        ("org/a", "hasVariant", ["m"], None),
    ]


def test_a_variant_another_rule_drew_is_not_drawn_twice() -> None:
    """An edge the document holds already (a folder's ``hasVariant``, an
    earlier drawing) is kept as it is, not drawn a second time."""
    model = AiModelMetadata(
        name="m",
        base_models=["org/a"],
        base_model_relations_at={0: ("converted",)},
    )
    _, exporter = lineage(model)
    pkg = next(
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.ai_AIPackage) and o.name == "m"
    )
    before = _relationships(exporter)
    base_model_lineage_from(require_spdx_id(pkg), "m", model, context(exporter))
    assert len(before) == 2
    assert _relationships(exporter) == before


def _relationships(exporter: Spdx3JsonExporter) -> list[str]:
    return sorted(
        require_spdx_id(o)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Relationship)
    )
