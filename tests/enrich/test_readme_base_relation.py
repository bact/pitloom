# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which base models a local model card's ``base_model_relation`` is
stated of: the card's own when it names any the SBOM draws (a base model
only the model file names gets none); else each the model file names that
the SBOM draws and no source states a relation of, its claim and the
dataset role it implies carrying a fixed ``Note``. Stated of none (each
has a relation, none is drawn, or the card states there is none), its
claim is still recorded, noted, and the role follows it.

See also: :mod:`tests.enrich.test_readme_base_models` (the base models a
card adds), :mod:`tests.assemble.test_enrich_base_relation` (the edges
and a fragment) and :mod:`tests.core.test_dataset_roles`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import mark_read, settle_caller_bases
from pitloom.core.base_models import (
    CARD_NO_BASE_DRAWN_NOTE,
    CARD_NO_BASE_RELATION_NOTE,
    CARD_STATES_NO_BASE_NOTE,
    CARD_UNAPPLIED_RELATION_NOTE,
)
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.model_name_cap import cap_model_name
from pitloom.enrich.readme import ReadmeEnricher
from tests._conflicts import base_candidates
from tests._enrichment import found_fields
from tests.core._dataset_roles_support import (
    CARD_FT,
    IMPLIED,
    LOCAL,
    OTHER_KIND,
)

pytestmark = pytest.mark.platform  # a card written and read

_HERE = "tests/enrich/test_readme_base_relation.py"
_FT = "base_model_relation: finetune\ndatasets: [o/d]\n"
_CLAIM = LOCAL + " | Asserter: originator | Basis: declared"
_ROLE = LOCAL + IMPLIED + CARD_FT


def _noted(note: str) -> tuple[str, tuple[str, str]]:
    """The relation's claim with *note*, and the role it implies."""
    return f"{_CLAIM} | Note: {note}", ("finetunedOn", f"{_ROLE}, {note}")


_NOTED, _NOTED_ROLE = _noted(CARD_NO_BASE_RELATION_NOTE)
_UNAPPLIED = _noted(CARD_UNAPPLIED_RELATION_NOTE)
_UNDRAWN = _noted(CARD_NO_BASE_DRAWN_NOTE)
_STATES_NONE = _noted(CARD_STATES_NO_BASE_NOTE)


def _enrich(
    tmp_path: Path, card: str, model: AiModelMetadata
) -> tuple[AiModelMetadata, dict[int, str]]:
    """Enrich *model* from *card*: the model, and the relation the run
    states of each statement of the model file; the relation's
    enrichment field is there exactly when the run records its claim."""
    (tmp_path / "README.md").write_text(f"---\n{card}---\n\n# m\n", encoding="utf-8")
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    fields = found_fields(result)
    assert any(field == "base_model_relation" for field, _ in fields) == (
        LOCAL in str(model.provenance.get("base_model_relation", ""))
    )
    return model, result.related_held


def _role(model: AiModelMetadata) -> tuple[str, object]:
    (reference,) = model.datasets
    return (
        reference.relationship_type,
        reference.metadata.provenance.get("relationship_type"),
    )


@pytest.mark.parametrize(
    ("bases", "card", "related", "claim", "role", "held"),
    [
        (
            ["o/x", "o/y"],
            "base_model: o/x\n",
            {0: ("finetune",)},
            _CLAIM,
            ("finetunedOn", _ROLE),
            {0: "finetune"},
        ),
        (["o/x"], "", {0: ("finetune",)}, _NOTED, _NOTED_ROLE, {0: "finetune"}),
        (
            ["o/x", "o/y"],
            "",
            {0: ("finetune",), 1: ("finetune",)},
            _NOTED,
            _NOTED_ROLE,
            {0: "finetune", 1: "finetune"},
        ),
        (["o/x"], "base_model: []\n", {}, *_STATES_NONE, {}),
        (None, "base_model: []\n", {}, *_STATES_NONE, {}),
        (None, "", {}, *_UNDRAWN, {}),
        (["m", " "], "", {}, *_UNDRAWN, {}),
        (
            ["o/x"],
            "base_model: M\n",
            {0: ("finetune",)},
            _NOTED,
            _NOTED_ROLE,
            {0: "finetune"},
        ),
        (None, "base_model: [m, ' ']\n", {}, *_UNDRAWN, {}),
    ],
    ids=[
        "card-names-one-of-two",
        "card-names-none",
        "file-names-two",
        "card-states-none",
        "both-state-none",
        "neither-names-one",
        "none-drawn",
        "card-names-itself",
        "card-names-itself-alone",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_card_s_relation_is_of_its_bases_else_the_file_s(
    tmp_path: Path,
    bases: list[str] | None,
    card: str,
    related: dict[int, tuple[str, ...]],
    claim: str | None,
    role: tuple[str, object],
    held: dict[int, str],
) -> None:
    """*related*: the relations stated of each statement; *claim*: the
    relation's claim; *held*: what the run states of the model
    file's statements (a fragment restates it)."""
    model, related_held = _enrich(
        tmp_path, card + _FT, AiModelMetadata(name="m", base_models=bases)
    )
    assert model.base_model_relations_at == related
    assert model.provenance.get("base_model_relation") == claim
    assert _role(model) == role
    assert related_held == held


def test_a_relation_the_model_states_of_a_base_stands(tmp_path: Path) -> None:
    """A card naming no base model leaves a base the model file states a
    relation of (a GGUF source, ``converted``) as it is; the role cites
    the card's claim, not the file's that comes first."""
    model = AiModelMetadata(name="m", base_models=["o/src", "o/b"])
    model.base_model_relations_at = {0: ("converted",)}
    model.provenance["base_model_relation"] = claims_entry(OTHER_KIND)
    _, held = _enrich(tmp_path, _FT, model)
    assert model.base_model_relations_at == {0: ("converted",), 1: ("finetune",)}
    assert held == {1: "finetune"}
    assert str(model.provenance["base_model_relation"]).splitlines()[1] == _NOTED
    assert _role(model) == _NOTED_ROLE


def test_a_converted_only_source_keeps_its_relation(tmp_path: Path) -> None:
    """A GGUF file naming only its ``converted`` source: the card's
    relation, naming no base model, is recorded of none; the role follows
    it, citing the card's claim."""
    model = AiModelMetadata(name="m", base_models=["o/src"])
    model.base_model_relations_at = {0: ("converted",)}
    model.provenance["base_model_relation"] = claims_entry(OTHER_KIND)
    _, held = _enrich(tmp_path, _FT, model)
    assert model.base_model_relations_at == {0: ("converted",)} and not held
    claim, role = _UNAPPLIED
    assert str(model.provenance["base_model_relation"]).splitlines()[1] == claim
    assert _role(model) == role


@pytest.mark.parametrize(
    ("relation", "card", "role"),
    [
        ("merge", _FT, _UNAPPLIED[1]),
        (
            "finetune",
            "base_model_relation: merge\ndatasets: [o/d]\n",
            (
                "finetunedOn",
                f"Source: {_HERE} | Kind: caller | Asserter: sbom-tool | "
                "Method: synthesized | Technique: relation-implied | "
                "Basis: inferred | Note: derivation: finetune",
            ),
        ),
    ],
    ids=["role-from-the-card", "role-from-the-caller"],
)
def test_a_library_caller_s_one_relation_stands(
    tmp_path: Path, relation: str, card: str, role: tuple[str, object]
) -> None:
    """The one relation a library caller states of every base model is a
    relation of each: a card naming none is recorded of none. The role
    follows the caller's relation where it implies one, citing the
    caller's claim, never the card's; else the card's."""
    model = AiModelMetadata(name="m", base_models=["o/b"], base_model_relation=relation)
    _, held = _enrich(tmp_path, card, model)
    assert not model.base_model_relations_at and not held
    stated = str(model.provenance["base_model_relation"])
    assert stated.endswith(f" | Note: {CARD_UNAPPLIED_RELATION_NOTE}")
    assert _role(model) == role


@pytest.mark.parametrize(
    ("word", "stated", "change"),
    [
        (" FineTune", "finetune", " | Change: form"),
        ("x" * 2000, cap_model_name("x" * 2000), " | Change: cut"),
        ("distill", "distill", ""),
    ],
    ids=["another-case", "cut", "as-written"],
)
def test_a_changed_word_says_how(
    tmp_path: Path, word: str, stated: str, change: str
) -> None:
    model = AiModelMetadata(name="m")
    _enrich(tmp_path, f'base_model: o/b\nbase_model_relation: "{word}"\n', model)
    assert model.base_model_relations_at == {0: (stated,)}
    claim = str(model.provenance["base_model_relation"])
    assert claim == _CLAIM + change


def test_the_caller_s_word_in_another_case_is_the_card_s(tmp_path: Path) -> None:
    model = AiModelMetadata(name="m", base_models=["o/b"])
    model.base_model_relations_at = {0: ("FineTune",)}
    _, held = _enrich(tmp_path, "base_model: o/b\n" + _FT, model)
    assert model.base_model_relations_at == {0: ("FineTune",)} and not held


def test_a_caller_after_the_card_differs_from_both(tmp_path: Path) -> None:
    """What the run leaves is marked as read, so a later list is a
    caller's: one record, each candidate once, and the claim of the
    relation of the card's dropped base model gone."""
    file_claim = dataclasses.replace(OTHER_KIND, field="base_model")
    model = AiModelMetadata(name="m", base_models=["o/file"])
    model.provenance["base_model"] = claims_entry(file_claim)
    mark_read(model)
    _enrich(tmp_path, "base_model: o/card\n" + _FT, model)
    assert model.base_model_conflicts
    model.base_models = ["o/mine", "o/file"]
    settle_caller_bases(model)
    values = [c["value"] for c in base_candidates(model)]
    assert values == ["o/mine", "o/file", "o/card"]
    assert "base_model_relation" not in model.provenance


@pytest.mark.parametrize("value", ["[finetune]", "5", "true", "{a: 1}"])
def test_a_relation_that_is_no_text_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, value: str
) -> None:
    card = f"base_model: o/b\nbase_model_relation: {value}\n"
    for name in ("m", "m2"):
        model = AiModelMetadata(name=name)
        _enrich(tmp_path, card, model)
        assert model.base_models == ["o/b"] and not model.base_model_relations_at
    (line,) = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == "card-malformed"
    ]
    assert line.startswith("FILE=")
    assert "model card base_model_relation is not a text; no relation" in line
