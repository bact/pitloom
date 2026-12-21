# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which base models a local model card's ``base_model_relation`` is
stated of: the card's own when it names any (a base model only the model
file names gets none); else each the model file names that the SBOM
draws and no source states a relation of, its claim and the dataset role
it implies carrying a fixed ``Note``.

See also: :mod:`tests.enrich.test_readme_base_models` (the base models a
card adds), :mod:`tests.assemble.test_enrich_base_relation` (the edges
and a fragment) and :mod:`tests.core.test_dataset_roles`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_models import CARD_NO_BASE_RELATION_NOTE
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich.readme import ReadmeEnricher
from tests.core._dataset_roles_support import (
    CARD_FT,
    IMPLIED,
    LOCAL,
    OTHER_KIND,
)

pytestmark = pytest.mark.platform  # a card written and read

_FT = "base_model_relation: finetune\ndatasets: [o/d]\n"
_CLAIM = LOCAL + " | Asserter: originator | Basis: declared"
_NOTED = f"{_CLAIM} | Note: {CARD_NO_BASE_RELATION_NOTE}"
_ROLE = LOCAL + IMPLIED + CARD_FT
_NOTED_ROLE = f"{_ROLE}, {CARD_NO_BASE_RELATION_NOTE}"


def _enrich(
    tmp_path: Path, card: str, model: AiModelMetadata
) -> tuple[AiModelMetadata, tuple[int, ...]]:
    """Enrich *model* from *card*: the model, and the model file's
    statements the run states the card's relation of; the relation's
    enrichment field is there exactly when the run states it."""
    (tmp_path / "README.md").write_text(f"---\n{card}---\n\n# m\n", encoding="utf-8")
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    fields = [(f.field, f.after) for f in result.fields]
    assert (("base_model_relation", "finetune") in fields) == bool(
        model.base_model_relations_at and "base_model_relation" in model.provenance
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
            (),
        ),
        (["o/x"], "", {0: ("finetune",)}, _NOTED, ("finetunedOn", _NOTED_ROLE), (0,)),
        (
            ["o/x", "o/y"],
            "",
            {0: ("finetune",), 1: ("finetune",)},
            _NOTED,
            ("finetunedOn", _NOTED_ROLE),
            (0, 1),
        ),
        (
            ["o/x"],
            "base_model: []\n",
            {0: ("finetune",)},
            _NOTED,
            ("finetunedOn", _NOTED_ROLE),
            (0,),
        ),
        (None, "", {}, None, ("trainedOn", None), ()),
        (["m", " "], "", {}, None, ("trainedOn", None), ()),
    ],
    ids=[
        "card-names-one-of-two",
        "card-names-none",
        "file-names-two",
        "card-states-none",
        "neither-names-one",
        "none-drawn",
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
    held: tuple[int, ...],
) -> None:
    """*related*: the relations stated of each statement; *claim*: the
    relation's claim; *held*: the model file's statements the run states
    the relation of (a fragment says it cannot)."""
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
    assert held == (1,)
    assert str(model.provenance["base_model_relation"]).splitlines()[1] == _NOTED
    assert _role(model) == ("finetunedOn", _NOTED_ROLE)


def test_a_library_caller_s_one_relation_stands(tmp_path: Path) -> None:
    """The one relation a library caller states of every base model is a
    relation of each: a card naming none adds nothing."""
    model = AiModelMetadata(name="m", base_models=["o/b"], base_model_relation="merge")
    _, held = _enrich(tmp_path, _FT, model)
    assert not model.base_model_relations_at and not held
    assert "base_model_relation" not in model.provenance
