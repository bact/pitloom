# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hub model's base models: its card's ``base_model`` (a string or a
list) and the ``base_model:`` and ``base_model:<relation>:`` tags the Hub
computes from it, one base model once; and the role of the card's datasets.

See also: :mod:`tests.core.test_base_model` (the shared card parse) and
:mod:`tests.extract.remote.test_huggingface_fields`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from typing import Any

import pytest

from pitloom.core.base_model import DATASET_ROLE_METHOD
from pitloom.extract.remote.huggingface_field import (
    _extract_datasets,
    _parse_info_tags,
    hub_base_models,
)
from pitloom.logging_config import CODE_ATTR

_HUB = "Source: Hugging Face Hub | Field: "


def _read(card: dict[str, Any], tags: list[str]) -> tuple[Any, dict[str, str]]:
    provenance: dict[str, str] = {}
    refs = hub_base_models(
        {"card_data": card}, _parse_info_tags(tags), provenance, "org/model"
    )
    return refs, provenance


def _pairs(refs: Any) -> list[tuple[str, str | None]] | None:
    return None if refs is None else [(r.model_id, r.relation) for r in refs]


@pytest.mark.parametrize(
    ("card", "tags", "expected"),
    [
        ({}, [], None),
        ({}, ["base_model:a/b"], [("a/b", None)]),
        # the Hub's own pair of tags for one card entry: one base model
        ({}, ["base_model:a/b", "base_model:finetune:a/b"], [("a/b", "finetune")]),
        (
            {"base_model": ["a/b", "c/d"], "base_model_relation": "merge"},
            ["base_model:merge:A/B", "base_model:merge:c/d"],
            [("a/b", "merge"), ("c/d", "merge")],
        ),
        # a tag fills the kind the card leaves unset; its own base is added
        (
            {"base_model": "a/b"},
            ["base_model:quantized:A/B", "base_model:adapter:e/f"],
            [("a/b", "quantized"), ("e/f", "adapter")],
        ),
        # the card's kind is kept over a tag's
        (
            {"base_model": "a/b", "base_model_relation": "finetune"},
            ["base_model:merge:a/b"],
            [("a/b", "finetune")],
        ),
        # the card states there is none: no tag adds one
        ({"base_model": []}, ["base_model:a/b"], []),
        ({}, ["base_model:xyz:a/b", "base_model:finetune:"], None),
    ],
    ids=[
        "none",
        "tag",
        "tag-pair",
        "card-list",
        "tag-fills",
        "card-kind-kept",
        "card-empty",
        "bad-tags",
    ],
)
def test_the_hub_states_each_base_model_once(
    card: dict[str, Any],
    tags: list[str],
    expected: list[tuple[str, str | None]] | None,
) -> None:
    refs, provenance = _read(card, tags)
    assert _pairs(refs) == expected
    assert ("base_models" in provenance) is (expected is not None)


def test_the_provenance_names_the_card_and_the_tags() -> None:
    refs, provenance = _read(
        {"base_model": ["a/b"], "base_model_relation": "finetune"},
        ["base_model:finetune:a/b", "base_model:c/d"],
    )
    assert provenance["base_models"] == (
        f"{_HUB}model card YAML (base_model), model_info tags (base_model:*)"
    )
    first, second = refs
    assert first.provenance == {
        "model_id": f"{_HUB}model card YAML (base_model)",
        "relation": f"{_HUB}model card YAML (base_model_relation)",
    }
    assert second.provenance == {"model_id": f"{_HUB}model_info tags (base_model:*)"}


@pytest.mark.parametrize(
    ("relation", "role"),
    [("finetune", "finetunedOn"), ("quantized", "trainedOn"), (None, "trainedOn")],
)
def test_the_card_datasets_of_a_fine_tune_are_finetuned_on(
    relation: str | None, role: str
) -> None:
    card: dict[str, Any] = {"base_model": "a/b", "datasets": ["x/y"]}
    if relation is not None:
        card["base_model_relation"] = relation
    refs, provenance = _read(card, [])
    (dataset,) = _extract_datasets(
        {"card_data": card}, [], provenance, "org/model", refs
    )
    assert dataset.role == role
    role_provenance = dataset.metadata.provenance.get("role")
    if role == "finetunedOn":
        assert role_provenance == (
            f"{_HUB}model card YAML (base_model_relation) "
            f"| Method: {DATASET_ROLE_METHOD}"
        )
    else:
        assert role_provenance is None


@pytest.mark.parametrize(
    ("cards", "tags"), [(101, 0), (0, 101), (101, 101), (60, 60)], ids=str
)
def test_a_cap_cut_is_said_once_per_model(
    caplog: pytest.LogCaptureFixture, cards: int, tags: int
) -> None:
    """The card, the tags and their fold are three lists of one input: over
    the cap, one ``over-cap`` line, however many of them are cut."""
    card = {"base_model": [f"o/card{i}" for i in range(cards)]} if cards else {}
    with caplog.at_level(logging.WARNING):
        refs, _ = _read(card, [f"base_model:o/tag{i}" for i in range(tags)])
    assert len(refs) == 100
    assert [getattr(r, CODE_ATTR, None) for r in caplog.records] == ["over-cap"]
    assert "the first 100 kept" in caplog.records[0].getMessage()
