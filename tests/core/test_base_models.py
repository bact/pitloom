# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.base_models: what a card's ``base_model`` states
(absent, empty, one, several) and its ``base_model_relation``, each base
model once, the cap, the entry of one claim per base model, and the base
models a model states.

See also: :mod:`tests.extract.ai_model.test_gguf_base_models` (a GGUF
header), :mod:`tests.enrich.test_readme_base_models` (a local card) and
:mod:`tests.assemble.test_ai_base_models_several` (the SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_models import (
    StatedBase,
    base_models_entry,
    card_base_model_relation,
    card_base_models,
    distinct_bases,
    stated_base_models,
)
from pitloom.messages.files import Cap
from tests._memory_peak import memory_peak

_CAP = Cap(2, "entry", "test-base-models")


@pytest.mark.parametrize(
    ("card", "expected"),
    [
        ({}, None),
        ({"base_model": None}, None),
        ({"base_model": "  "}, None),
        ({"base_model": 5}, None),
        ({"base_model": {"a": "b"}}, None),
        ("not a mapping", None),
        ({"base_model": []}, []),
        ({"base_model": [5, None, " "]}, None),
        # Kept as stated: gguf-py writes an entry from it so.
        ({"base_model": " org/base "}, [(" org/base ", "#/base_model")]),
        ({"base_model": ["org/base"]}, [("org/base", "#/base_model/0")]),
        (
            {"base_model": [5, "", "org/a", {"x": 1}, " org/b "]},
            [("org/a", "#/base_model/2"), (" org/b ", "#/base_model/4")],
        ),
    ],
    ids=[
        "absent",
        "null",
        "blank",
        "number",
        "mapping",
        "no-card",
        "empty-list",
        "no-text-in-list",
        "string",
        "one",
        "several-by-index",
    ],
)
def test_what_a_card_states(card: Any, expected: list[tuple[str, str]] | None) -> None:
    stated = card_base_models(card)
    found = None if stated is None else list(stated)
    assert found == (None if expected is None else [StatedBase(*e) for e in expected])


def test_a_list_is_read_no_further_than_the_cap() -> None:
    """Each text is stripped as it is taken: a long list's copies cost the
    cap, not its length (1,000 texts of 20 KB would copy 20 MB)."""
    texts = [f" o/{index:04}{'a' * 20_000} " for index in range(1_000)]
    with memory_peak() as peak:
        stated = card_base_models({"base_model": texts})
        assert stated is not None
        found, cut = distinct_bases(stated, _CAP, "card")
    assert [base.location for base in found] == ["#/base_model/0", "#/base_model/1"]
    assert cut and peak.allocated < 1_000_000


def test_a_repeat_of_one_object_is_read_once() -> None:
    """A YAML alias names one object again: on the Hub route too, it is
    read (and stripped) once, at its first place."""
    text = "".join(["o/", "a"])  # a string object of its own
    stated = card_base_models({"base_model": [text, text, " o/b"]})
    assert stated is not None
    assert [base.location for base in stated] == ["#/base_model/0", "#/base_model/2"]


def _bases(*texts: str) -> list[StatedBase]:
    return [StatedBase(text, f"#/{index}") for index, text in enumerate(texts)]


@pytest.mark.parametrize(
    ("stated", "held", "kept"),
    [
        (_bases(), (), []),
        # Each spelling as written: the assembler folds those of one model.
        (_bases("Org/Base", "org/base", "Org/Base"), (), ["Org/Base", "org/base"]),
        (_bases("A Name", "a name"), (), ["A Name", "a name"]),
        (_bases("org/base", "org/new"), ("ORG/base",), ["org/base", "org/new"]),
        (_bases("org/base", "org/new"), ("org/base",), ["org/new"]),
        (_bases("org/base"), ("org/base",), []),
    ],
    ids=["none", "letter-case", "plain-names", "held-other-case", "held", "all-held"],
)
def test_each_base_model_is_kept_once(
    stated: list[StatedBase], held: tuple[str, ...], kept: list[str]
) -> None:
    found, cut = distinct_bases(stated, _CAP, "card", held=held)
    assert [base.text for base in found] == kept and not cut


def test_more_than_the_cap_are_cut_with_one_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A repeat past the cap is no new base model: it is not counted."""
    stated = _bases("o/a", "o/a", "o/b", "o/b", "o/c", "o/d")
    found, cut = distinct_bases(stated, _CAP, "my card")
    assert [base.text for base in found] == ["o/a", "o/b"] and cut
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "my card" in warnings[0].getMessage()
    assert "2-entry test-base-models cap; the first 2 kept" in warnings[0].getMessage()


def test_exactly_the_cap_is_not_cut(caplog: pytest.LogCaptureFixture) -> None:
    found, cut = distinct_bases(_bases("o/a", "o/b", "o/b"), _CAP, "card")
    assert len(found) == 2 and not cut and not caplog.records


def _claim(location: str) -> cm.Claim:
    return cm.Claim(
        field="base_model",
        source=cm.SourceRef(label="README.md", kind=cm.KIND_CARD, location=location),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


@pytest.mark.parametrize("cut", [False, True])
def test_the_entry_is_one_claim_per_base_model_the_last_cut(cut: bool) -> None:
    entry = base_models_entry(
        [_claim("#/base_model/0"), _claim("#/base_model/1")], cut=cut
    )
    first, last = entry.claims
    assert first == _claim("#/base_model/0")
    assert (last.change is not None) is cut
    assert str(entry).splitlines()[0] == str(cm.claim_text(first))
    assert str(entry).endswith("Change: cut") is cut


@pytest.mark.parametrize(
    ("bases", "extra", "expected"),
    [
        (None, {}, []),
        ([], {"hf.base_model": "org/part"}, []),
        (["org/a", "org/b"], {"hf.base_model": "org/a"}, ["org/a", "org/b"]),
        (None, {"hf.base_model": "org/part"}, ["org/part"]),
        (None, {"hf.base_model": ["org/a", 5, "org/b"]}, ["org/a", "org/b"]),
        (None, {"hf.base_model": 5}, []),
    ],
    ids=["none", "stated-none", "several", "part-alone", "part-list", "part-no-text"],
)
def test_the_base_models_a_model_states(
    bases: list[str] | None, extra: dict[str, object], expected: list[str]
) -> None:
    model = AiModelMetadata(name="m", base_models=bases, extra_data=dict(extra))
    assert stated_base_models(model) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        (5, None),
        (["finetune"], None),
        ("", None),
        ("fine-tune", None),
        ("Finetune", None),
        (" finetune ", "finetune"),
        ("quantized", "quantized"),
        ("merge", "merge"),
        ("adapter", "adapter"),
    ],
)
def test_a_card_states_a_relation_the_hub_defines(
    value: object, expected: str | None
) -> None:
    assert card_base_model_relation(value) == expected
