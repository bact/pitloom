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

import logging
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.base_model_display import BaseDetail
from tests._base_model_steps import (
    Row,
    Step,
    Steps,
    conflicts_of,
    met,
    read_model,
    records_of,
)

_ALL, _ONE, _GONE = cm.COEXISTING, cm.SELECTED, cm.PASSED_OVER
_CARD, _HUB = "README.md", "Hugging Face Hub API"
_URL_A = "https://huggingface.co/org/a"

caller, card, related, tags = Steps.caller, Steps.card, Steps.related, Steps.tags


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


@pytest.mark.parametrize("word", ["merge", "converted"])
def test_a_word_no_statement_held_states_has_no_record(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, word: str
) -> None:
    """A caller's and a model file's: a card's claim is not made to say it,
    though the card states another relation, and that one of another base."""
    model = read_model("org/a")
    if word == "converted":
        model.base_model_details = {0: BaseDetail(False, organization="org")}
    steps = [
        tags("org/a", "finetune", "quantized", card="distill"),
        card("base_model: org/b\nbase_model_relation: merge"),
        related({0: (word,), 1: ("merge",)}),
    ]
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        assert records_of(met(tmp_path, model, *steps))[-1] is None
    assert "a statement has no claim" in caplog.text


@pytest.mark.parametrize(
    ("bases", "steps"),
    [
        (["org/a"], [tags("org/a", "finetune", "quantized"), caller(["org/z"])]),
        (["org/me"], [tags("org/me", "finetune", "quantized")]),
    ],
    ids=["linked-no-more", "never-linked"],
)
def test_a_relation_of_a_base_not_linked_has_no_record(
    tmp_path: Path, bases: list[str], steps: list[Step]
) -> None:
    """``conflict/1`` has its candidates still."""
    relation = conflicts_of(met(tmp_path, read_model(*bases), *steps))[-1]
    assert relation.field == "base_model_relation" and relation.record is None
    assert [c["value"] for c in relation.written] == ["finetune", "quantized"]


def test_two_spellings_of_one_base_have_one_record_of_its_relation(
    tmp_path: Path,
) -> None:
    model = read_model("org/a", _URL_A)
    found = conflicts_of(met(tmp_path, model, tags("org/a", "finetune", "quantized")))
    assert [one.record is None for one in found] == [False, True]
    assert found[0].written == found[1].written


def test_a_relation_stands_by_the_first_tag_that_states_it(tmp_path: Path) -> None:
    steps = tags("org/a", "finetune", "quantized", "finetune")
    (found,) = conflicts_of(met(tmp_path, read_model("org/a"), steps))
    assert found.record is not None
    source = found.record.candidates[0].claim.source
    assert source is not None and source.location == "#/tags/3"
