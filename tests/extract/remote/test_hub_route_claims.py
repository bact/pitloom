# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claim behind each provenance entry of the Hugging Face Hub
route, through the real reader: the facets each site carries, and today's
string printed from it, literal.

See also: test_hub_claims.py (the builders and the printer),
tests/core/test_legacy_entry.py (the legacy printer).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core import legacy_entry
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.remote import _hub_claims as hub_claims
from pitloom.extract.remote.huggingface import read_huggingface
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)

_HUB = "Source: Hugging Face Hub | Field: "
_REPO = "https://huggingface.co/acme/model"
_DATA = "https://huggingface.co/datasets/o/d"
_SHA = "0123456789abcdef0123456789abcdef01234567"
_API = ("Hugging Face Hub API", "registry")
_CARD = ("README.md", "card")
_OWNER = " | Method: repository_owner"
_EXTRA_DATA = "hub API / model card / tokenizer_config.json"
_EXTRA_LISTS = "model card YAML (language / tags) / model_info tags (arxiv:*)"

_CARD_DATA = _make_card_data(
    tags=["text-classification", "demo"],
    language=["en"],
    datasets=["o/d", "https://huggingface.co/datasets/o/page", "A plain name"],
    library_name="transformers",
    model_index=[{"name": "m"}],
    base_model=["org/base", "org/other"],
)
_CONFIG = {"model_type": "mistral", "architectures": ["A", "B"], "vocab_size": 32000}
_INFO: dict[str, Any] = {
    "id": "acme/model",
    "author": "acme",
    "sha": _SHA,
    "created_at": "2026-01-01T00:00:00+00:00",
    "last_modified": "2026-01-02T00:00:00+00:00",
    "tags": ["arxiv:1234.5678", "doi:10.1/x", "base_model:finetune:org/base"],
}
_DATASETS = {
    "o/d": {
        "info": {"author": "o", "sha": _SHA},
        "card_text": "---\n---\n\nA dataset.",
        "card_data": {"tags": ["nlp"]},
    }
}

_Facets = tuple[Any, ...]
_Seen = dict[tuple[str, str], cm.Claim]


def _api(pointer: str, asserter: str, **more: Any) -> _Facets:
    return (*_API, pointer, None, asserter, more.pop("basis", "declared"), more)


def _tag(pointer: str, **more: Any) -> _Facets:
    return _api(pointer, "other-party", basis="detected", method="parsed", **more)


def _card(pointer: str | None, repo: str | None = _REPO, **more: Any) -> _Facets:
    return (*_CARD, pointer, repo, "originator", "declared", more)


def _file(name: str, pointer: str) -> _Facets:
    return (name, "repository", pointer, _REPO, "originator", "declared", {})


def _facets(claim: cm.Claim) -> _Facets:
    source = claim.source
    assert source is not None
    more = {"method": claim.method, "rule": claim.rule, "note": claim.note}
    return (
        source.label,
        source.kind,
        source.location,
        source.container,
        claim.asserter,
        claim.basis,
        {key: value for key, value in more.items() if value is not None},
    )


@pytest.fixture(name="seen")
def _seen(monkeypatch: pytest.MonkeyPatch) -> _Seen:
    """Every claim the Hub route prints, by its field and today's ``Field``
    text (a dataset's ``version`` beside the model's)."""
    seen: _Seen = {}
    real = legacy_entry.legacy_claim_entry

    def spy(claim: cm.Claim, form: legacy_entry.LegacyForm) -> str:
        assert isinstance(form.field, str)
        seen[claim.field, form.field] = claim
        return real(claim, form)

    monkeypatch.setattr(hub_claims, "legacy_claim_entry", spy)
    return seen


def _read(**changes: Any) -> AiModelMetadata:
    served: dict[str, Any] = {
        "card_data": _CARD_DATA,
        "hub_info": _INFO,
        "config": _CONFIG,
        "generation_config": {"temperature": 0.7},
        "datasets": _DATASETS,
        **changes,
    }
    with _patch_hf_calls(**served):
        return read_huggingface("acme/model")


#: Each entry of the model: its field, today's ``Field`` text (and
#: ``Method``), and the facets of the claim it is printed from.
_MODEL: dict[str, tuple[str, _Facets]] = {
    "name": ("model_id", _api("#/id", "other-party")),
    "description": ("model card", _card(None, method="parsed")),
    "type_of_model": ("config.json (model_type)", _file("config.json", "#/model_type")),
    "architecture": (
        "config.json (architectures)",
        _file("config.json", "#/architectures/0"),
    ),
    "hyperparameters.vocab_size": (
        "vocab_size",
        _file("config.json", "#/vocab_size"),
    ),
    "hyperparameters.generation.temperature": (
        "generation.temperature",
        _file("generation_config.json", "#/temperature"),
    ),
    "domain": ("model card YAML (pipeline_tag)", _card("#/pipeline_tag")),
    "datasets": ("model card YAML (datasets)", _card("#/datasets")),
    "base_model": ("model card YAML (base_model)", _card("#/base_model/0")),
    "base_model_relation": (
        "model_info tags (base_model:relation)",
        _tag("#/tags/2"),
    ),
    "doi": ("model_info tags (doi:*)", _tag("#/tags/1")),
    "originators": ("model_info author" + _OWNER, _api("#/author", "other-party")),
    "supplier": ("model_info author" + _OWNER, _api("#/author", "other-party")),
    "version": (
        "model_info sha",
        _api("#/sha", "originator", rule="default-branch"),
    ),
    "release_time": (
        "model_info last_modified",
        _api("#/lastModified", "other-party"),
    ),
}
#: Each part of the two tables: the facets of its claim. Every part of a
#: table prints the table's one entry.
_PARTS: dict[str, _Facets] = {
    "extra_data.hf.model_id": _api("#/id", "other-party"),
    "extra_data.hf.author": _api("#/author", "other-party"),
    "extra_data.hf.sha": _api("#/sha", "originator", rule="default-branch"),
    "extra_data.hf.created_at": _api("#/createdAt", "other-party"),
    "extra_data.hf.last_modified": _api("#/lastModified", "other-party"),
    "extra_data.hf.library_name": _card("#/library_name"),
    "extra_data.hf.model_index": _card("#/model-index"),
    "extra_data.hf.tokenizer_class": _file(
        "tokenizer_config.json", "#/tokenizer_class"
    ),
    "extra_data.hf.tokenizer_max_length": _file(
        "tokenizer_config.json", "#/model_max_length"
    ),
    "extra_data.hf.base_model": _card("#/base_model/0"),
    "extra_data.hf.base_model_relation": _tag("#/tags/2"),
    "extra_data.hf.doi": _tag("#/tags/1"),
    "extra_lists.hf.language": _card("#/language"),
    "extra_lists.hf.tags": _card("#/tags", note="task names left out"),
    "extra_lists.hf.arxiv": _tag("#/tags", note="prefix arxiv:"),
}
#: Each entry of the dataset looked up.
_DATASET: dict[str, tuple[str, _Facets]] = {
    "version": (
        "dataset_info sha",
        _api("#/sha", "originator", rule="default-branch"),
    ),
    "creator": ("dataset_info author" + _OWNER, _api("#/author", "other-party")),
    "description": ("dataset card", _card(None, _DATA, method="parsed")),
    "keywords": ("dataset card tags", _card("#/tags", _DATA)),
}


def test_each_model_entry_is_todays_string_from_its_claim(seen: _Seen) -> None:
    """Every entry of the model, literal, and the facets its claim carries:
    the source's own label, kind and JSON Pointer, the repository as the
    container of a card or a file, who asserts it and on what basis."""
    provenance = _read().provenance
    wanted = {field: _HUB + text for field, (text, _) in _MODEL.items()}
    wanted["extra_data"] = _HUB + _EXTRA_DATA
    wanted["extra_lists"] = _HUB + _EXTRA_LISTS
    # The licence entry is not this route's to convert: unchanged.
    wanted["license"] = _HUB + "model card YAML (license)"
    assert provenance == wanted
    assert list(provenance)[0] == "name"
    for field, (text, facets) in _MODEL.items():
        claim = seen[field, text.removesuffix(_OWNER)]
        assert _facets(claim) == facets, field
        assert not cm.claim_problems(claim)


def test_each_part_of_a_table_has_its_own_claim(seen: _Seen) -> None:
    """The one entry of ``extra_data`` (and of ``extra_lists``) is printed
    from a claim per part, each with its own source; ``hf.url`` (composed)
    and the licence parts have none."""
    meta = _read()
    parts = {
        field: _facets(claim)
        for (field, text), claim in seen.items()
        if text in (_EXTRA_DATA, _EXTRA_LISTS)
    }
    assert parts == _PARTS
    held = {f"extra_data.{key}" for key in meta.extra_data}
    held |= {f"extra_lists.{key}" for key in meta.extra_lists}
    assert held - set(parts) == {"extra_data.hf.url"}


def test_each_dataset_entry_is_todays_string_from_its_claim(seen: _Seen) -> None:
    """A dataset looked up: the API answer and the card are its own
    repository's; its name is the model card's."""
    first, page, plain = (ref.metadata for ref in _read().datasets)
    stated = _HUB + "model card YAML (datasets)"
    assert first.provenance == {
        "name": stated,
        **{field: _HUB + text for field, (text, _) in _DATASET.items()},
    }
    assert page.provenance == {
        "name": stated + " | Method: hub_dataset_id",
        "download_url": stated,
    }
    assert plain.provenance == {"name": stated}
    for field, (text, facets) in _DATASET.items():
        assert _facets(seen[field, text.removesuffix(_OWNER)]) == facets, field


@pytest.mark.parametrize(
    ("changes", "field", "text", "facets"),
    [
        (
            {"hub_info": {"author": "acme"}},
            "name",
            "model_id",
            ("target as given", "config", None, None, "sbom-author", "declared", {}),
        ),
        (
            {"hub_info": {**_INFO, "id": "other/name"}},
            "name",
            "model_id",
            ("target as given", "config", None, None, "sbom-author", "declared", {}),
        ),
        (
            {"hub_info": {"id": "acme/model"}},
            "extra_data.hf.model_id",
            _EXTRA_DATA,
            _api("#/id", "other-party"),
        ),
        (
            {"card_data": _make_card_data(base_model="org/base")},
            "base_model",
            "model card YAML (base_model)",
            _card("#/base_model"),
        ),
        (
            {
                "card_data": _make_card_data(),
                "hub_info": {**_INFO, "tags": ["dataset:o/d"]},
            },
            "datasets",
            "model_info tags (dataset:*)",
            _tag("#/tags", note="prefix dataset:"),
        ),
        (
            {"hub_info": {**_INFO, "tags": ["x", "doi:10.1/a", "doi:10.2/b"]}},
            "doi",
            "model_info tags (doi:*)",
            _tag("#/tags/2"),
        ),
    ],
    ids=["no-answer", "moved", "hub-named", "one-base", "tag-datasets", "last-doi"],
)
def test_a_claim_follows_where_the_value_came_from(
    seen: _Seen, changes: dict[str, Any], field: str, text: str, facets: _Facets
) -> None:
    """The same printed entry, another claim: the id the user typed when
    the Hub did not answer or names the model otherwise, a base model
    stated alone, datasets from the Hub's tags, the DOI tag kept."""
    provenance = _read(**changes).provenance
    assert provenance[field.partition(".")[0]] == _HUB + text
    assert _facets(seen[field, text]) == facets
