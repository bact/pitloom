# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local model card's base models and the role of its datasets
(:class:`pitloom.enrich.readme.ReadmeEnricher`), read through the parse the
Hub route uses.

See also: :mod:`tests.assemble.test_enrich_readme` (the card reader) and
:mod:`tests.extract.remote.test_huggingface_base_models` (the Hub route).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model import BaseModelReference
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.extract.remote.huggingface_field import (
    _parse_info_tags,
    hub_base_models,
)

pytestmark = pytest.mark.platform

_CARD = """---
base_model:
  - distilbert/distilgpt2
  - openai-community/gpt2
base_model_relation: finetune
datasets:
  - wikitext
---
"""


def _enrich(tmp_path: Path, card: str, model: AiModelMetadata) -> list[str]:
    (tmp_path / "README.md").write_bytes(card.encode("utf-8"))
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    return [entry.field for entry in result.fields]


def test_a_card_states_the_base_models_and_fine_tuning_data(tmp_path: Path) -> None:
    model = AiModelMetadata()
    fields = _enrich(tmp_path, _CARD, model)
    assert model.base_models is not None
    assert [(r.model_id, r.relation) for r in model.base_models] == [
        ("distilbert/distilgpt2", "finetune"),
        ("openai-community/gpt2", "finetune"),
    ]
    assert fields == [
        "base_models:distilbert/distilgpt2",
        "base_models:openai-community/gpt2",
        "datasets:wikitext",
    ]
    assert model.provenance["base_models"] == (
        "Source: README.md | Field: base_model | Method: yaml_frontmatter"
    )
    (dataset,) = model.datasets
    assert dataset.role == "finetunedOn"
    assert dataset.metadata.provenance["role"] == (
        "Source: README.md | Field: base_model_relation"
        " | Method: dataset_role_from_base_model_relation"
    )
    assert model.base_models[0].provenance == {
        "model_id": "Source: README.md | Field: base_model | Method: yaml_frontmatter",
        "relation": (
            "Source: README.md | Field: base_model_relation | Method: yaml_frontmatter"
        ),
    }


def test_the_file_statement_comes_first_and_the_card_fills_its_gaps(
    tmp_path: Path,
) -> None:
    """A model file naming one base (no kind) and the card naming it in
    another case with a kind: one reference, the file's id, the card's kind;
    the card's other base is added after it."""
    held = BaseModelReference(
        "OpenAI-Community/GPT2", provenance={"model_id": "Source: m.gguf"}
    )
    model = AiModelMetadata(base_models=[held])
    fields = _enrich(tmp_path, _CARD, model)
    assert model.base_models is not None
    assert [(r.model_id, r.relation) for r in model.base_models] == [
        ("OpenAI-Community/GPT2", "finetune"),
        ("distilbert/distilgpt2", "finetune"),
    ]
    assert held.provenance["model_id"] == "Source: m.gguf"
    assert "base_models:OpenAI-Community/GPT2.relation" in fields
    assert "base_models:distilbert/distilgpt2" in fields


def test_a_file_stating_no_base_model_keeps_the_card_from_adding_one(
    tmp_path: Path,
) -> None:
    model = AiModelMetadata(base_models=[])
    _enrich(tmp_path, _CARD, model)
    assert model.base_models == []
    # no base model with the kind finetune: the card's datasets are trainedOn
    assert [ref.role for ref in model.datasets] == ["trainedOn"]


@pytest.mark.parametrize(
    "card",
    [
        "---\ndatasets: [wikitext]\n---\n",
        "---\nbase_model: a/b\nbase_model_relation: quantized\n"
        "datasets: [wikitext]\n---\n",
    ],
    ids=["no-base", "quantized"],
)
def test_datasets_of_a_model_that_is_no_fine_tune_are_trained_on(
    tmp_path: Path, card: str
) -> None:
    model = AiModelMetadata()
    _enrich(tmp_path, card, model)
    assert [ref.role for ref in model.datasets] == ["trainedOn"]
    assert "role" not in model.datasets[0].metadata.provenance


def test_a_local_card_and_the_hub_read_one_card_alike(tmp_path: Path) -> None:
    """Drift guard: the same frontmatter through both routes gives the same
    base models (provenance aside: each names its own source)."""
    model = AiModelMetadata()
    _enrich(tmp_path, _CARD, model)
    hub = hub_base_models(
        {
            "card_data": {
                "base_model": ["distilbert/distilgpt2", "openai-community/gpt2"],
                "base_model_relation": "finetune",
            }
        },
        _parse_info_tags([]),
        {},
        "org/model",
    )
    assert model.base_models is not None and hub is not None
    assert [(r.model_id, r.relation) for r in model.base_models] == [
        (r.model_id, r.relation) for r in hub
    ]
