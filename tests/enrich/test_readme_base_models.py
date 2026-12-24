# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a local model card adds: each it states that the model
does not name yet, after the model's own, with one claim each and one
enrichment field for each that names a model the model does not (also
when the model states there is none), and the card's own statement that
there is none. A difference: :mod:`tests.enrich.test_readme_base_conflict`.

See also: :mod:`tests.core.test_base_models` (what a card states) and
:mod:`tests.assemble.test_enrich_readme` (the rest of the card).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import logging
import time
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.claim.entry import entry_claims
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich import _readme_base_models
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.messages.files import Cap
from tests._enrichment import found_fields
from tests._memory_peak import memory_peak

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
) -> tuple[AiModelMetadata, list[tuple[str, str | None]]]:
    (tmp_path / "README.md").write_text(f"---\n{card}---\n\n# m\n", encoding="utf-8")
    model = model or AiModelMetadata(name="m")
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    return model, found_fields(result)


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
        ("base_model: []\n", [], [("README.md", "#/base_model")]),
        ("base_model: [5, ' ']\n", None, []),
        ("base_model: org/base\n", ["org/base"], [("README.md", "#/base_model")]),
        (
            "base_model: [5, org/a, org/a, org/b, ' ', org/c]\n",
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
    if bases == []:  # the card's statement that there is none
        assert fields == [("base_model", "")]
    else:
        assert fields == [("base_model", base) for base in bases or []]


def test_a_card_adds_what_the_model_does_not_name_after_its_own(
    tmp_path: Path,
) -> None:
    """A spelling that differs from the model's in any character, letter
    case too, keeps its claim (no addition); the very spelling adds none."""
    held = AiModelMetadata(name="m", base_models=["org/a"])
    held.provenance["base_model"] = claims_entry(_header("general.base_model.0.name"))
    model, fields = _enrich(tmp_path, "base_model: [ORG/A, org/a, org/b]\n", held)
    assert model.base_models == ["org/a", "ORG/A", "org/b"]
    assert _where(model) == [
        ("m.gguf", "general.base_model.0.name"),
        ("README.md", "#/base_model/0"),
        ("README.md", "#/base_model/2"),
    ]
    assert fields == [("base_model", "org/b")]


@pytest.mark.parametrize(
    ("held", "card"),
    [
        # The card names only what the model names, as the model spells it.
        (["org/a"], "base_model: org/a\n"),
        # Both state none.
        ([], "base_model: []\n"),
    ],
    ids=["same", "both-none"],
)
def test_a_card_adds_nothing_to_what_the_model_settles(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    held: list[str],
    card: str,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    before = AiModelMetadata(name="m", base_models=list(held))
    before.provenance["base_model"] = claims_entry(_header("k"))
    entry = before.provenance.get("base_model")
    model, fields = _enrich(tmp_path, card, before)
    assert model.base_models == held and not fields
    assert model.provenance.get("base_model") is entry
    assert not model.base_model_conflicts
    assert not [
        r
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == "model-field-conflict/card-base-models"
    ]


def test_a_spelling_repeated_after_a_count_of_0_is_added_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    before = AiModelMetadata(name="m", base_models=[])
    before.provenance["base_model"] = claims_entry(_header("k"))
    model, fields = _enrich(tmp_path, "base_model: [&b org/b, *b, org/b]\n", before)
    assert model.base_models == ["org/b"] and fields == [("base_model", "org/b")]
    (line,) = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == "model-field-conflict/card-base-models"
    ]
    assert "differ on 1 base model(s)" in line


def test_a_base_the_model_names_in_another_spelling_is_no_addition(
    tmp_path: Path,
) -> None:
    """A Hub URL the model file names and the card's id of it are one model:
    the card's claim is kept, and it is no added base model (a fragment
    would draw a second package); a model the card adds in two spellings
    is added once, by the one its package is drawn from (a URL over the id
    it names)."""
    url = "https://huggingface.co/Org/A"
    held = AiModelMetadata(name="m", base_models=[url])
    held.provenance["base_model"] = claims_entry(_header("general.base_model.0.url"))
    card = "base_model: [Org/A, org/b, https://huggingface.co/ORG/B]\n"
    model, fields = _enrich(tmp_path, card, held)
    assert model.base_models == [url, "Org/A", "org/b", "https://huggingface.co/ORG/B"]
    assert len(_where(model)) == 4
    assert fields == [("base_model", "https://huggingface.co/ORG/B")]


def test_a_field_never_names_a_base_by_its_text(tmp_path: Path) -> None:
    """A credential in a base model's URL stays out of the field's name."""
    url = "https://user:pw@example.org/x?token=abc"
    model, fields = _enrich(tmp_path, f"base_model: ['{url}']\n")
    assert model.base_models == [url]
    assert fields == [("base_model", url)]


def test_an_entry_in_another_form_is_the_caller_s_note(tmp_path: Path) -> None:
    """A library caller's own text for the model's base models becomes the
    ``Note`` of its claim (owner ruling R-13); the card's claims follow."""
    held = AiModelMetadata(name="m", base_models=["org/a"])
    held.provenance["base_model"] = "Source: caller"
    enricher = ReadmeEnricher()
    card = "---\nbase_model: org/b\n---\n"
    (tmp_path / "README.md").write_text(card, encoding="utf-8")
    (added,) = enricher.enrich(held, model_dir=tmp_path).fields
    entry = held.provenance["base_model"]
    assert isinstance(entry, cm.ClaimText)
    claims = entry_claims(entry) or ()
    assert [(c.asserter, c.note) for c in claims] == [
        (cm.SBOM_AUTHOR, "Source: caller"),
        (cm.ORIGINATOR, None),
    ]
    assert held.base_models == ["org/a", "org/b"]
    assert added.claim.source is not None
    assert added.claim.source.location == "#/base_model"


def test_a_cut_stays_on_the_last_claim_of_its_source(tmp_path: Path) -> None:
    """``Change: cut`` ends the list of the source that was cut: the model
    file's, though the card's claims come after it."""
    cut = dataclasses.replace(
        _header("general.base_model.0.name"),
        change=cm.ChangeSteps(kinds=(cm.CHANGE_CUT,)),
    )
    held = AiModelMetadata(name="m", base_models=["org/a"])
    held.provenance["base_model"] = claims_entry(cut)
    model, _ = _enrich(tmp_path, "base_model: org/b\n", held)
    entry = model.provenance["base_model"]
    assert isinstance(entry, cm.ClaimText)
    claims = entry_claims(entry) or ()
    assert [c.change for c in claims] == [cut.change, None]


def test_more_than_the_cap_are_cut_said_once_and_on_the_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(
        _readme_base_models,
        "CARD_BASE_MODELS_CAP",
        Cap(1, "entry", "model-card-base-models"),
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


@pytest.mark.parametrize(
    ("card", "bases", "said_of"),
    [
        ("base_model: {a: 1}\n", None, "is neither a text nor a list; no base"),
        ("base_model: 5\n", None, "is neither a text nor a list; no base"),
        ("base_model: true\n", None, "is neither a text nor a list; no base"),
        ("base_model: [5, org/a, {a: 1}]\n", ["org/a"], "lists 2 item(s) that"),
        ("base_model: null\n", None, None),
        ("base_model: [org/a, ' ']\n", ["org/a"], None),
    ],
    ids=["mapping", "number", "boolean", "items", "null", "blank-item"],
)
def test_a_base_model_that_is_no_text_is_said_once(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    card: str,
    bases: list[str] | None,
    said_of: str | None,
) -> None:
    """A ``base_model`` the card states in a shape that names no model (a
    mapping, a number, a boolean, a list item that is no text) is said
    once, also for a second model enriched from the same card; one stated
    as none (``null``) or blank is not."""
    model, _ = _enrich(tmp_path, card)
    assert model.base_models == bases
    ReadmeEnricher().enrich(AiModelMetadata(name="m2"), model_dir=tmp_path)
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == "card-malformed"
    ]
    if said_of is None:
        assert not lines
    else:
        (line,) = lines
        assert line.startswith("FILE=") and f"model card base_model {said_of}" in line


def test_each_added_base_model_carries_its_own_claim(tmp_path: Path) -> None:
    model = AiModelMetadata(name="m", base_models=["org/x"])
    path = tmp_path / "README.md"
    fields, held, *_ = _readme_base_models.add_card_base_models(
        model, ["org/a", "org/b"], path
    )
    assert held == 1 and [f.field for f in fields] == ["base_model", "base_model"]
    assert fields[0].claim.source != fields[1].claim.source


def test_a_lone_surrogate_in_a_base_model_is_escaped(tmp_path: Path) -> None:
    model, _ = _enrich(tmp_path, 'base_model: [5, "o/b\\ud800"]\n')
    assert model.base_models == ["o/b\\ud800"]
    assert _where(model) == [("README.md", "#/base_model/1")]


def test_a_base_that_is_the_model_itself_is_no_addition(tmp_path: Path) -> None:
    """Kept with its claim, but listed as no added base model: the
    assembler draws none for it (its WARNING says why)."""
    held = AiModelMetadata(name="Org/M", base_models=["org/a"])
    held.provenance["base_model"] = claims_entry(_header("general.base_model.0.name"))
    model, fields = _enrich(tmp_path, "base_model: [org/m, org/b]\n", held)
    assert model.base_models == ["org/a", "org/m", "org/b"]
    assert fields == [("base_model", "org/b")]


@pytest.mark.parametrize("key", ["base_model", "datasets"])
def test_an_aliased_text_is_read_once(tmp_path: Path, key: str) -> None:
    """A YAML alias repeats one object, not a copy: a card of 40 KB naming
    one 20 KB text 2,000 times (with a lone surrogate to escape) costs what
    the text costs once, not 40 MB."""
    text = " o/" + "a" * 20_000 + "\\ud800 "
    card = f'{key}:\n  - &t "{text}"\n' + "  - *t\n" * 2_000
    (tmp_path / "README.md").write_text(f"---\n{card}---\n", encoding="utf-8")
    model = AiModelMetadata(name="m")
    start = time.monotonic()
    with memory_peak() as peak:
        result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    assert time.monotonic() - start < 10
    assert peak.allocated < 10_000_000
    assert len(result.fields) == 1


@pytest.mark.parametrize(
    ("bases", "details", "card", "after", "fields"),
    [
        # A card's text spelt as a display name: a statement of its own.
        (["Mistral"], {0: BaseDetail(True, "v0.1")}, "Mistral", ["Mistral"], []),
        # The card's id of a display name: no base model of its own.
        (["Gpt2"], {0: BaseDetail(True)}, "gpt2", ["gpt2"], []),
        # Of two releases: it names each, adds none.
        (
            ["Gpt2", "Gpt2"],
            {0: BaseDetail(True, "v1"), 1: BaseDetail(True, "v2")},
            "gpt2",
            ["gpt2"],
            [],
        ),
        # Another base model: added.
        (
            ["Gpt2"],
            {0: BaseDetail(True)},
            "org/b",
            ["org/b"],
            [("base_model", "org/b")],
        ),
    ],
    ids=["spelt-alike", "card-id", "two-releases", "another"],
)
def test_a_card_beside_a_gguf_display_name_adds_by_the_fold(
    tmp_path: Path,
    bases: list[str],
    details: dict[int, BaseDetail],
    card: str,
    after: list[str],
    fields: list[tuple[str, object]],
) -> None:
    """A card's statement keeps its claim after the model's; it is an
    added base model only when it folds into none the model states, and
    the result says how many the model stated before the card's."""
    (tmp_path / "README.md").write_text(
        f"---\nbase_model: {card}\n---\n", encoding="utf-8"
    )
    model = AiModelMetadata(
        name="m", base_models=list(bases), base_model_details=dict(details)
    )
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    assert model.base_models == [*bases, *after]
    assert _where(model)[-1] == ("README.md", "#/base_model")
    assert found_fields(result) == fields
    assert result.held_bases == len(bases)
