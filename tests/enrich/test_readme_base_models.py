# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a local model card adds: each it states that the model
does not name yet, after the model's own, with one claim and one
enrichment field each; none when the model states there is none.

See also: :mod:`tests.core.test_base_models` (what a card states) and
:mod:`tests.assemble.test_enrich_readme` (the rest of the card).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.entry import entry_claims
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich import readme
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.messages.files import Cap

pytestmark = pytest.mark.platform  # a card written and read


def _header(location: str) -> cm.Claim:
    return cm.Claim(
        field="base_model",
        source=cm.SourceRef(
            label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT, location=location
        ),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


def _enrich(
    tmp_path: Path, card: str, model: AiModelMetadata | None = None
) -> tuple[AiModelMetadata, list[tuple[str, object]]]:
    (tmp_path / "README.md").write_text(f"---\n{card}---\n\n# m\n", encoding="utf-8")
    model = model or AiModelMetadata(name="m")
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    return model, [(f.field, f.after) for f in result.fields]


def _where(model: AiModelMetadata) -> list[tuple[str, object]]:
    entry = model.provenance.get("base_model")
    if entry is None:
        return []
    assert isinstance(entry, cm.ClaimText)
    return [
        (c.source.label, c.source.location)
        for c in entry_claims(entry) or ()
        if c.source is not None
    ]


@pytest.mark.parametrize(
    ("card", "bases", "where"),
    [
        ("tags: [x]\n", None, []),
        ("base_model: []\n", [], []),
        ("base_model: [5, ' ']\n", None, []),
        ("base_model: org/base\n", ["org/base"], [("README.md", "#/base_model")]),
        (
            "base_model: [5, org/a, Org/A, org/b, ' ', org/c]\n",
            ["org/a", "org/b", "org/c"],
            [
                ("README.md", "#/base_model/1"),
                ("README.md", "#/base_model/3"),
                ("README.md", "#/base_model/5"),
            ],
        ),
    ],
    ids=["absent", "empty", "no-text", "one", "several"],
)
def test_a_card_states_the_base_models(
    tmp_path: Path, card: str, bases: list[str] | None, where: list[tuple[str, str]]
) -> None:
    model, fields = _enrich(tmp_path, card)
    assert model.base_models == bases and _where(model) == where
    assert fields == [(f"base_models:{b}", b) for b in bases or []]


def test_a_card_adds_what_the_model_does_not_name_after_its_own(
    tmp_path: Path,
) -> None:
    held = AiModelMetadata(name="m", base_models=["org/a"])
    held.provenance["base_model"] = claims_entry(_header("general.base_model.0.name"))
    model, fields = _enrich(tmp_path, "base_model: [ORG/A, org/b]\n", held)
    assert model.base_models == ["org/a", "org/b"]
    assert _where(model) == [
        ("m.gguf", "general.base_model.0.name"),
        ("README.md", "#/base_model/1"),
    ]
    assert fields == [("base_models:org/b", "org/b")]


@pytest.mark.parametrize(
    ("held", "card"),
    [
        # The model states there is none: a card adds none.
        ([], "base_model: org/b\n"),
        # The card names only what the model names.
        (["org/a"], "base_model: Org/A\n"),
        (["org/a"], "base_model: []\n"),
    ],
    ids=["stated-none", "same", "card-empty"],
)
def test_a_card_adds_nothing_to_what_the_model_settles(
    tmp_path: Path, held: list[str], card: str
) -> None:
    before = AiModelMetadata(name="m", base_models=list(held))
    if held:
        before.provenance["base_model"] = claims_entry(_header("k"))
    entry = before.provenance.get("base_model")
    model, fields = _enrich(tmp_path, card, before)
    assert model.base_models == held and not fields
    assert model.provenance.get("base_model") is entry


def test_more_than_the_cap_are_cut_said_once_and_on_the_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(
        readme, "CARD_BASE_MODELS_CAP", Cap(1, "entry", "model-card-base-models")
    )
    model, _ = _enrich(tmp_path, "base_model: [o/a, o/b]\n")
    assert model.base_models == ["o/a"]
    assert model.provenance["base_model"].endswith("Change: cut")
    (record,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert "README.md" in record.getMessage()
    assert "1-entry model-card-base-models cap" in record.getMessage()


def test_an_entry_that_is_no_text_keeps_the_index_of_the_others(tmp_path: Path) -> None:
    """A mapping in the list is dropped without losing the entries' places."""
    model, _ = _enrich(tmp_path, "base_model:\n  - {a: 1}\n  - org/b\n")
    assert model.base_models == ["org/b"]
    assert _where(model) == [("README.md", "#/base_model/1")]


def test_a_lone_surrogate_in_a_base_model_is_escaped(tmp_path: Path) -> None:
    model, _ = _enrich(tmp_path, 'base_model: [5, "o/b\\ud800"]\n')
    assert model.base_models == ["o/b\\ud800"]
    assert _where(model) == [("README.md", "#/base_model/1")]
