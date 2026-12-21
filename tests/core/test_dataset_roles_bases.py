# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.dataset_roles with several base models: the role
follows each drawn base model's own relation (a Hub model's relation tags
state one per base model), citing that base model's tag, as the assembler
puts the relation on its ``descendantOf``.

See also: :mod:`tests.core.test_dataset_roles` (one relation, a local
card, the SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import base_model_lineage_from
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import base_relations, model_bases
from pitloom.core.dataset_roles import RELATION_ROLES, implied_dataset_role
from pitloom.core.legacy_entry import claims_entry
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract.remote.huggingface import read_huggingface
from tests.assemble._base_lineage import context, edges, lineage
from tests.core._dataset_roles_support import (
    HUB_FT,
    IMPLIED,
    RELATION,
    model_with,
)
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)


@pytest.mark.parametrize(
    ("tags", "implied"),
    [
        ({"o/a": "quantized", "o/b": "finetune"}, ("finetune", "#/tags/7")),
        ({"o/a": "merge", "o/b": "adapter"}, ("adapter", "#/tags/7")),
        ({"o/a": "adapter", "o/b": "finetune"}, ("adapter", None)),
        ({"o/x": "finetune", "o/a": "quantized"}, None),
        ({"M": "finetune", "o/a": "merge"}, None),
        ({"o/a": "quantized", "o/b": "merge"}, None),
    ],
    ids=[
        "second-base-finetune",
        "second-base-adapter",
        "first-drawn-wins",
        "tag-of-no-base",
        "tag-of-itself",
        "none-implies",
    ],
)
def test_the_role_follows_each_drawn_base_s_own_relation(
    tags: dict[str, str], implied: tuple[str, str | None] | None
) -> None:
    """Two bases with relations of their own: the first drawn base whose
    relation implies a role gives it, whatever the first tag's (the
    model's ``base_model_relation``, here ``finetune``), citing its own
    tag where one is located (``o/b``'s; never another base model's
    location, ``#/x`` the card's); a tag naming no drawn base implies
    none."""
    model = model_with("finetune", ["o/a", "o/b"], claims_entry(RELATION), tags)
    found = implied_dataset_role(model, {"o/b": "#/tags/7"})
    if implied is None:
        assert found is None
        return
    relation, location = implied
    at = "" if location is None else f" | Location: {location}"
    assert found == (
        "finetunedOn",
        "Source: README.md | Kind: card"
        + at
        + IMPLIED
        + f" | Note: derivation: {relation} (card-stated)",
    )


@pytest.mark.parametrize(
    ("relation", "extra", "role"),
    [(None, {"hf.base_model_relation": "finetune"}, "finetunedOn"), (None, {}, None)],
    ids=["hub-part", "none"],
)
def test_a_model_with_no_relation_tags_has_one_relation(
    relation: str | None, extra: dict[str, str], role: str | None
) -> None:
    """With no relation tags the one relation is of every base model, the
    Hub part ``hf.base_model_relation`` as the assembler reads it."""
    model = model_with(relation, ["o/b"])
    model.extra_data.update(extra)
    implied = implied_dataset_role(model)
    assert (implied and implied[0]) == role


_DESCENDANT = spdx3.RelationshipType.descendantOf


def _relations(model: AiModelMetadata) -> list[tuple[str | None, str | None]]:
    """The relation of each base model *model*'s SBOM draws (``None``:
    none), with the id of the tag stating it."""
    found = base_relations(model, model_bases(model, own_name_key(model)))
    return [(next(iter(r.relations), None), r.tag) for r in found.per_base]


def _drawn(found: list[tuple[str, str | None]]) -> list[str | None]:
    """The relation each ``descendantOf`` *found* carries."""
    return [
        None if comment is None else comment.rpartition(":")[2].strip()
        for _, comment in found
    ]


@pytest.mark.parametrize(
    ("bases", "tags", "extra", "drawn"),
    [
        (
            ["o/a", " ", "m", "o/b", "o/c"],
            {"o/x": "finetune", "o/a": "quantized", "O/B": "adapter"},
            {},
            ["quantized", "adapter", None],
        ),
        # Two tags naming one base model, spelt two ways: the first wins.
        (["o/b"], {"O/B": "quantized", "o/b": "finetune"}, {}, ["quantized"]),
        # No tags: the Hub part's one relation, of every base model.
        (["o/a", "o/b"], None, {"hf.base_model_relation": "merge"}, ["merge"] * 2),
    ],
    ids=["tags", "two-spellings", "no-tags"],
)
def test_the_role_follows_the_relation_on_each_drawn_edge(
    bases: list[str],
    tags: dict[str, str] | None,
    extra: dict[str, str],
    drawn: list[str | None],
) -> None:
    """Drift guard: the relation a role is implied by is the one the
    assembler writes on that base model's ``descendantOf``."""
    model = model_with(None, bases, tags=tags)
    model.extra_data.update(extra)
    assert _drawn(lineage(model, rel_type=_DESCENDANT)[0]) == drawn
    assert [rel for rel, _ in _relations(model)] == drawn


def test_a_fragment_run_draws_the_relations_the_base_document_left() -> None:
    """Drift guard on an enrichment run: the base document's edges and the
    fragment's (the base models the run added) carry, in order, the
    relations the role is implied by."""
    tags = {"o/a": "quantized", "o/b": "finetune", "o/c": "adapter"}
    model = model_with(None, ["o/a", "o/b", "o/c"], tags=tags)
    base = model_with(None, ["o/a"], tags=tags)
    found = (
        lineage(base, rel_type=_DESCENDANT)[0]
        + lineage(model, run_from=1, rel_type=_DESCENDANT)[0]
    )
    assert [name for name, _ in found] == ["o/a", "o/b", "o/c"]
    assert _drawn(found) == [rel for rel, _ in _relations(model)]


def test_two_base_models_meeting_one_package_draw_one_edge() -> None:
    """Two releases of one id the fold keeps apart meet in one package the
    document holds: one edge. Each lists the relation of the first tag
    naming that id, so the second, with no edge of its own, never implies
    a role the edge does not carry (which package it meets is the
    document's, not the model's)."""
    model = model_with(None, ["o/a", "O/A"], tags={"O/A": "finetune", "o/a": "merge"})
    model.base_model_details = {0: BaseDetail(False, "v1"), 1: BaseDetail(False, "v2")}
    exporter = Spdx3JsonExporter()
    ctx = context(exporter)
    exporter.add_package(
        spdx3.ai_AIPackage(spdxId="urn:o-a", name="o/a", creationInfo=ctx.creation_info)
    )
    base_model_lineage_from("urn:m", "m", model, ctx)
    assert _drawn(edges(exporter, "urn:m", _DESCENDANT)) == ["finetune"]
    assert _relations(model) == [("finetune", "O/A")] * 2


def test_every_relation_implies_one_role() -> None:
    # A second role would make the choice between base models a conflict
    # to record, not "the first drawn base model wins".
    assert len(set(RELATION_ROLES.values())) == 1


_TAGS = "Source: Hugging Face Hub API | Kind: registry | Location: #/tags/"


@pytest.mark.parametrize(
    ("base_model", "tags", "role", "claim"),
    [
        (
            "o/b",
            ["base_model:finetune:o/b"],
            "finetunedOn",
            _TAGS + "0" + IMPLIED + HUB_FT,
        ),
        (
            ["o/a", "o/b"],
            ["x", "base_model:finetune:o/a"],
            "finetunedOn",
            _TAGS + "1" + IMPLIED + HUB_FT,
        ),
        (
            "o/b",
            ["base_model:adapter:o/b"],
            "finetunedOn",
            _TAGS + "0" + IMPLIED + " | Note: derivation: adapter (Hub tag only)",
        ),
        (
            ["o/a", "o/b"],
            ["base_model:quantized:o/a", "x", "base_model:finetune:o/b"],
            "finetunedOn",
            _TAGS + "2" + IMPLIED + HUB_FT,
        ),
        (
            ["o/a", "o/b"],
            ["base_model:finetune:o/x", "base_model:quantized:o/a"],
            "trainedOn",
            None,
        ),
        ("o/b", ["base_model:quantized:o/b"], "trainedOn", None),
        (
            "o/b",
            ["base_model:quantized:O/B", "base_model:finetune:o/b"],
            "trainedOn",
            None,
        ),
        (None, ["base_model:finetune:o/b"], "trainedOn", None),
        ("o/b", [], "trainedOn", None),
    ],
    ids=[
        "finetune",
        "two-bases",
        "adapter",
        "second-base-finetune",
        "tag-of-no-base",
        "quantized",
        "two-spellings",
        "card-names-none",
        "no-tag",
    ],
)
def test_a_hub_card_s_datasets_take_the_role_its_relation_implies(
    base_model: Any, tags: list[str], role: str, claim: str | None
) -> None:
    card = _make_card_data(base_model=base_model, datasets=["o/d", "o/e"])
    with _patch_hf_calls(card_data=card, hub_info={"id": "acme/m", "tags": tags}):
        model = read_huggingface("acme/m")
    assert [
        (r.relationship_type, r.metadata.provenance.get("relationship_type"))
        for r in model.datasets
    ] == [(role, claim)] * 2
