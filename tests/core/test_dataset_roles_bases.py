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

from pitloom.core.base_models import drawn_base_relations
from pitloom.core.dataset_roles import implied_dataset_role
from pitloom.core.legacy_entry import claims_entry
from pitloom.extract.remote.huggingface import read_huggingface
from tests.assemble._base_lineage import lineage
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
        ({"o/a": "adapter", "o/b": "finetune"}, ("adapter", "#/x")),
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
    tags: dict[str, str], implied: tuple[str, str] | None
) -> None:
    """Two bases with relations of their own: the first drawn base whose
    relation implies a role gives it, whatever the first tag's (the
    model's ``base_model_relation``, here ``finetune``), citing its own
    tag where one is located (``o/b``'s); a tag naming no drawn base
    implies none."""
    model = model_with("finetune", ["o/a", "o/b"], claims_entry(RELATION), tags)
    found = implied_dataset_role(model, {"o/b": "#/tags/7"})
    if implied is None:
        assert found is None
        return
    relation, location = implied
    assert found == (
        "finetunedOn",
        f"Source: README.md | Kind: card | Location: {location}"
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


def test_the_role_follows_the_relation_on_each_drawn_edge() -> None:
    """Drift guard: the relation a role is implied by is the one the
    assembler writes on that base model's ``descendantOf``."""
    tags = {"o/x": "finetune", "o/a": "quantized", "O/B": "adapter"}
    model = model_with("finetune", ["o/a", " ", "m", "o/b", "o/c"], tags=tags)
    found, _ = lineage(model)
    drawn = [
        None if comment is None else comment.rpartition(":")[2].strip()
        for _, comment in found
    ]
    assert drawn == [rel for rel, _ in drawn_base_relations(model)]
    assert drawn == ["quantized", "adapter", None]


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
