# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Tests for pitloom.core.base_model_words and pitloom.core.base_model_card:
which text is a base model, a placeholder or the statement that there is
none, and which word a card's ``base_model_relation`` states.

See also: :mod:`tests.core.test_base_models` (what a card states) and
:mod:`tests.assemble.test_base_placeholders` (each route's SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_card import (
    CardRelation,
    card_base_model_relation,
    card_base_models,
    say_unread_card_bases,
    say_unread_card_relation,
)
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_words import base_strength
from pitloom.core.base_models import model_bases
from pitloom.core.model_name_cap import MAX_MODEL_NAME_CHARS, cap_model_name
from pitloom.core.value_strength import Strength, strength_of

_HF = "https://huggingface.co"
_LONG = "x" * (MAX_MODEL_NAME_CHARS + 1)
_CODE = "model-field-invalid/base-placeholder"


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    assert all(r.levelno == logging.INFO for r in caplog.records)
    assert {getattr(r, "pitloom_code", None) for r in caplog.records} <= {_CODE}
    return [r.getMessage() for r in caplog.records]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", None),
        (" \t\n", None),
        ("UNKNOWN", Strength.PLACEHOLDER),
        (" unknown ", Strength.PLACEHOLDER),
        ("N/A", Strength.PLACEHOLDER),
        ("NoAssertion", Strength.PLACEHOLDER),
        ("None", Strength.NONE),
        ("none", Strength.NONE),
        ("org/none", Strength.REAL),
        ("org/unknown", Strength.REAL),
        ("na", Strength.REAL),
        ("unknown-7b", Strength.REAL),
        ("not applicable", Strength.REAL),
        (f"{_HF}/N/A", Strength.PLACEHOLDER),
        (f"{_HF}/org/none", Strength.REAL),
        (f"{_HF}/none", Strength.REAL),
        ("https://example.org/n/a", Strength.REAL),
    ],
)
def test_what_a_base_model_text_states(text: str, expected: Strength | None) -> None:
    assert base_strength(text) == expected


@pytest.mark.parametrize(
    ("detail", "expected"),
    [
        (BaseDetail(True, url=f"{_HF}/org/unknown"), Strength.REAL),
        (BaseDetail(True), Strength.PLACEHOLDER),
        (BaseDetail(False), Strength.PLACEHOLDER),
    ],
    ids=["display-name-with-a-page", "display-name", "no-display-name"],
)
def test_a_name_whose_entry_states_its_page_is_real(
    detail: BaseDetail, expected: Strength
) -> None:
    assert base_strength("Unknown", detail) == expected


def test_the_words_are_the_dataset_row_s() -> None:
    """One table: each placeholder of a dataset is one of a base model."""
    for word in ("UNKNOWN", "n/a", "NOASSERTION"):
        assert strength_of("dataset", word) is Strength.PLACEHOLDER
        assert strength_of("base-model", word) is Strength.PLACEHOLDER


@pytest.mark.parametrize(
    ("value", "texts", "said"),
    [
        (None, None, []),
        ("", None, []),
        ([], [], []),
        (["", " "], None, []),
        ("UNKNOWN", None, ["UNKNOWN"]),
        ([" N/A ", "n/a"], None, ["N/A"]),
        ("none", [], ["none"]),
        (["UNKNOWN", "None"], [], ["UNKNOWN", "None"]),
        (["none", "org/x"], ["org/x"], ["none"]),
        (["org/x", "unknown", "org/y"], ["org/x", "org/y"], ["unknown"]),
        (["org/none", "org/unknown"], ["org/none", "org/unknown"], []),
    ],
)
def test_a_card_s_placeholder_is_left_out_and_said_once(
    caplog: pytest.LogCaptureFixture,
    value: object,
    texts: list[str] | None,
    said: list[str],
) -> None:
    """``None``: the card states nothing, so the next source is asked;
    ``[]``: it states that there is no base model."""
    stated = card_base_models({"base_model": value})
    assert (None if stated is None else [base.text for base in stated]) == texts
    with caplog.at_level(logging.INFO, logger="pitloom"):
        say_unread_card_bases(value, "README.md")
        say_unread_card_bases(value, "README.md")
    lines = _said(caplog)
    assert len(lines) == len(said)
    for word, line in zip(said, lines, strict=True):
        assert line.startswith("FILE=README.md: ") and word in line


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        (5, None),
        (["finetune"], None),
        ("", None),
        ("  ", None),
        ("N/A", None),
        ("Unknown", None),
        ("none", None),
        (" finetune ", "finetune"),
        ("quantized", "quantized"),
        ("merge", "merge"),
        ("adapter", "adapter"),
        ("distill", "distill"),
        (" FineTune ", ("finetune", {"kinds": ("form",)})),
        ("Distill", "Distill"),
        ("two\n  words", "two words"),
        (_LONG, (cap_model_name(_LONG), {"kinds": ("cut",)})),
    ],
    ids=lambda v: str(v)[:12],
)
def test_the_word_a_card_s_relation_states(value: object, expected: Any) -> None:
    """Owner ruling R-11: a word the Hub does not define is recorded; the
    Hub's own in any letter case; a changed one says how."""
    found = card_base_model_relation(value)
    if isinstance(expected, tuple):
        word, change = expected
        assert found == CardRelation(word, cm.ChangeSteps(**change))
    else:
        assert found == (None if expected is None else CardRelation(expected))
    assert found is None or len(found.word) <= MAX_MODEL_NAME_CHARS


@pytest.mark.parametrize(
    ("value", "said"),
    [(None, 0), (5, 0), (" ", 0), ("distill", 0), ("N/A", 1), ("none", 1)],
)
def test_a_placeholder_relation_is_said_once(
    caplog: pytest.LogCaptureFixture, value: object, said: int
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        say_unread_card_relation(value, "README.md")
        say_unread_card_relation(value, "README.md")
    assert len(_said(caplog)) == said


def test_a_cut_relation_is_said(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        say_unread_card_relation(_LONG, "README.md")
    (record,) = caplog.records
    assert record.levelno == logging.WARNING
    assert "base_model_relation cut" in record.getMessage()


def test_no_base_model_is_drawn_from_a_placeholder() -> None:
    """The fold every route draws by, whatever filled the list."""
    model = AiModelMetadata(name="m", base_models=["UNKNOWN", "org/x", "none", ""])
    assert model_bases(model, "m").stated == [(1, ("org/x", None))]
