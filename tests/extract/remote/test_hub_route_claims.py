# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each provenance entry of the Hugging Face Hub route, through the real
reader, in the claim form: the source's own label, kind and JSON Pointer,
the repository as the container of a card or a file, who asserts it and on
what basis, literal.

See also: test_hub_claims.py (the builders), test_hub_outcomes.py (a
source that gave nothing).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest

from pitloom._loom_caller import cwd_relative_label
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.remote._card_description import MAX_DESCRIPTION_CHARS
from pitloom.extract.remote.huggingface import read_huggingface
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)

_REPO = "https://huggingface.co/acme/model"
#: The id as typed, given through the library: its caller.
_TYPED = (
    f"Source: {cwd_relative_label(__file__)} | Kind: caller"
    " | Asserter: sbom-author | Basis: declared"
)
_DATA = "https://huggingface.co/datasets/o/d"
_SHA = "0123456789abcdef0123456789abcdef01234567"
_API = "Source: Hugging Face Hub API | Kind: registry | Location: "
_HUB_SAYS = " | Asserter: other-party | Basis: declared"
_OWNER_SAYS = " | Asserter: originator | Basis: declared"
_TAG = " | Asserter: other-party | Method: parsed | Technique: tag-prefix"
_TAG_SAYS = _TAG + " | Basis: detected"
#: A relation only a tag states: the Hub may have inferred it.
_TAG_INFERS = _TAG + " | Basis: inferred"
_PARAGRAPH = " | Asserter: originator | Method: parsed | Technique: first-paragraph"


def _card(pointer: str | None, repo: str = _REPO, says: str = _OWNER_SAYS) -> str:
    where = "" if pointer is None else f" | Location: {pointer}"
    return f"Source: README.md | Kind: card{where} | Container: {repo}{says}"


def _file(name: str, pointer: str) -> str:
    return (
        f"Source: {name} | Kind: repository | Location: {pointer}"
        f" | Container: {_REPO}{_OWNER_SAYS}"
    )


_TABLE = (
    "Source: Hugging Face Hub | Field: hub API / model card / tokenizer_config.json"
)
_CARD_DATA = _make_card_data(
    tags=["text-classification", "demo"],
    language=["en"],
    datasets=["o/d", " https://huggingface.co/datasets/o/page ", "A plain name"],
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

#: Every entry of the model, by field, in the order written.
_MODEL: dict[str, str] = {
    "name": _API + "#/id" + _HUB_SAYS,
    "description": _card(None, says=_PARAGRAPH + " | Basis: declared"),
    # The licence entry is not this route's to convert: today's form.
    "license": "Source: Hugging Face Hub | Field: model card YAML (license)",
    "type_of_model": _file("config.json", "#/model_type"),
    "architecture": _file("config.json", "#/architectures/0"),
    "hyperparameter.generation.temperature": _file(
        "generation_config.json", "#/temperature"
    ),
    "hyperparameter.vocab_size": _file("config.json", "#/vocab_size"),
    "domain": _card("#/pipeline_tag, #/tags") + " | Note: task names only",
    "dataset": _card("#/datasets"),
    # One claim per base model the card lists.
    "base_model": _card("#/base_model/0") + "\n" + _card("#/base_model/1"),
    "base_model_relation": _API + "#/tags/2" + _TAG_INFERS,
    "doi": _API + "#/tags/1" + _TAG_SAYS,
    "extra_data": _TABLE,
    "extra_data.hf.model_id": _API + "#/id" + _HUB_SAYS,
    "extra_data.hf.author": _API + "#/author" + _HUB_SAYS,
    "extra_data.hf.sha": _API + "#/sha" + _OWNER_SAYS + " | Rule: default-branch",
    "extra_data.hf.created_at": _API + "#/createdAt" + _HUB_SAYS,
    "extra_data.hf.last_modified": _API + "#/lastModified" + _HUB_SAYS,
    "extra_data.hf.library_name": _card("#/library_name"),
    "extra_data.hf.tokenizer_class": _file(
        "tokenizer_config.json", "#/tokenizer_class"
    ),
    "extra_data.hf.tokenizer_max_length": _file(
        "tokenizer_config.json", "#/model_max_length"
    ),
    "extra_data.hf.model_index": _card("#/model-index"),
    "extra_data.hf.base_model": _card("#/base_model"),
    "extra_data.hf.base_model_relation": _API + "#/tags/2" + _TAG_INFERS,
    "extra_data.hf.doi": _API + "#/tags/1" + _TAG_SAYS,
    "extra_list.hf.language": _card("#/language"),
    "extra_list.hf.tags": _card("#/tags") + " | Note: task names left out",
    "extra_list.hf.arxiv": _API + "#/tags" + _TAG_SAYS + " | Note: prefix arxiv:",
    "originator": _API + "#/author" + _HUB_SAYS,
    "supplier": _API + "#/author" + _HUB_SAYS,
    "version": _API + "#/sha" + _OWNER_SAYS + " | Rule: default-branch",
    "release_time": _API + "#/lastModified" + _HUB_SAYS,
}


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


def test_each_model_entry_is_its_claim() -> None:
    """Every entry of the model, literal and in order; each claim string
    reads back whole and breaks no rule of the claim model."""
    provenance = _read().provenance
    assert provenance == _MODEL
    assert list(provenance) == list(_MODEL)
    # A key is singular (ruled 2026-12-09); the
    # part after a table's key is the table's own.
    plural = {"datasets", "originators", "hyperparameters", "extra_lists"}
    assert not {field.split(".")[0] for field in provenance} & plural
    for field, entry in provenance.items():
        if field in ("license", "extra_data"):
            assert not isinstance(entry, cm.ClaimText)
            continue
        assert isinstance(entry, cm.ClaimText), field
        # An entry of several claims (the base models) is one per line.
        for text in entry.split("\n"):
            parsed = cm.parse_claim_string(text, field=field)
            assert not parsed.problems, field
            assert not cm.claim_problems(parsed.claim), field


def test_a_composed_part_keeps_todays_table_entry() -> None:
    """Each part of the two tables held has its own entry, but ``hf.url``,
    which Pitloom composes: its run-record default needs a technique not
    registered, so today's one entry of the ``extra_data`` table stays;
    ``extra_lists`` has none."""
    meta = _read()
    held = {f"extra_data.{key}" for key in meta.extra_data}
    held |= {f"extra_list.{key}" for key in meta.extra_lists}
    assert held - set(meta.provenance) == {"extra_data.hf.url"}
    assert meta.provenance["extra_data"] == _TABLE
    assert "extra_lists" not in meta.provenance


@pytest.mark.parametrize(
    "card",
    [
        _make_card_data(license="other"),
        _make_card_data(license_name="a-licence"),
    ],
    ids=["license_raw", "license_name"],
)
def test_a_licence_part_keeps_todays_table_entry(card: dict[str, Any]) -> None:
    """A table that holds a part whose claim is the licence's keeps today's
    one entry for the table (the licence entries are not converted yet),
    before its parts'."""
    provenance = _read(card_data=card).provenance
    assert provenance["extra_data"] == (
        "Source: Hugging Face Hub | Field: hub API / model card / tokenizer_config.json"
    )
    assert not isinstance(provenance["extra_data"], cm.ClaimText)
    assert list(provenance).index("extra_data") < list(provenance).index(
        "extra_data.hf.model_id"
    )


def test_each_dataset_entry_is_its_claim() -> None:
    """A dataset looked up: the API answer and the card are its own
    repository's; its name is the model card's, at its place in the list.
    A page's id is parsed out of its URL, which is the location stated; a
    composed location has no entry. The model is a fine-tune, so each
    dataset's role is implied by the relation the tag states."""
    first, page, plain = (ref.metadata for ref in _read().datasets)
    implied = {
        "relationship_type": _API + "#/tags/2 | Asserter: sbom-tool"
        " | Method: synthesized | Technique: relation-implied | Basis: inferred"
        " | Note: derivation: finetune (Hub tag only)"
    }
    assert first.provenance == {
        **implied,
        "name": _card("#/datasets/0"),
        "version": _API + "#/sha" + _OWNER_SAYS + " | Rule: default-branch",
        "creator": _API + "#/author" + _HUB_SAYS,
        "description": _card(None, _DATA, _PARAGRAPH + " | Basis: declared"),
    }
    assert first.download_url == _DATA
    assert page.provenance == {
        **implied,
        "name": _card(
            "#/datasets/1",
            says=" | Asserter: originator | Method: parsed | Technique: url-path"
            " | Basis: declared",
        ),
        "download_url": _card("#/datasets/1"),
    }
    assert plain.provenance == {**implied, "name": _card("#/datasets/2")}


@pytest.mark.parametrize(
    ("changes", "field", "entry"),
    [
        ({"hub_info": {"author": "acme"}}, "name", _TYPED),
        ({"hub_info": {**_INFO, "id": "other/name"}}, "name", _TYPED),
        ({"hub_info": {"author": "acme"}}, "extra_data.hf.model_id", None),
        (
            {"hub_info": {"id": "acme/model"}},
            "extra_data.hf.model_id",
            _API + "#/id" + _HUB_SAYS,
        ),
        (
            {"card_data": _make_card_data(base_model="org/base")},
            "base_model",
            _card("#/base_model"),
        ),
        (
            {"card_data": _make_card_data(base_model=[])},
            "base_model",
            _card("#/base_model"),
        ),
        (
            {
                "card_data": {
                    **_make_card_data(base_model="org/base"),
                    "base_model_relation": "adapter",
                }
            },
            "base_model_relation",
            _card("#/base_model_relation"),
        ),
        (
            {"card_data": {**_make_card_data(), "base_model_relation": "adapter"}},
            "base_model_relation",
            _API + "#/tags/2" + _TAG_INFERS,
        ),
        (
            {"hub_info": {**_INFO, "tags": ["x", "doi:10.1/a", "doi:10.2/b"]}},
            "doi",
            _API + "#/tags/2" + _TAG_SAYS,
        ),
        (
            {"card_data": _make_card_data(pipeline_tag="text-generation")},
            "domain",
            _card("#/pipeline_tag"),
        ),
        (
            {"card_data": _make_card_data(pipeline_tag=None, tags=["translation"])},
            "domain",
            _card("#/tags") + " | Note: task names only",
        ),
        ({"card_data": _make_card_data(pipeline_tag=None, tags=["x"])}, "domain", None),
        ({"card_text": None}, "description", None),
        ({"card_text": "---\n---\n\n# Title only"}, "description", None),
        ({"config": None, "generation_config": None}, "type_of_model", None),
        ({"config": {}}, "architecture", None),
        ({"config": {"architectures": []}}, "architecture", None),
    ],
    ids=[
        "no-answer",
        "moved",
        "part-no-answer",
        "hub-named",
        "one-base",
        "no-base",
        "card-relation",
        "relation-no-card-base",
        "last-doi",
        "pipeline-only",
        "task-tags-only",
        "no-domain",
        "no-card",
        "no-prose",
        "no-config",
        "empty-config",
        "empty-architectures",
    ],
)
def test_an_entry_follows_where_the_value_came_from(
    changes: dict[str, Any], field: str, entry: str | None
) -> None:
    """The id the user typed is a claim of that input when the Hub did not
    answer or names a moved model otherwise; a base model stated alone,
    its empty list too; the DOI tag kept; a domain from the pipeline
    tag, the task tags or both; a field its source does not state has no entry."""
    assert _read(**changes).provenance.get(field) == entry


def test_a_card_relation_stands_over_a_disagreeing_tag() -> None:
    """The Hub part holds the card's relation, cited at the card's key,
    where a tag states another of the same base model."""
    meta = _read(
        card_data={
            **_make_card_data(base_model="org/base"),
            "base_model_relation": "adapter",
        }
    )
    assert "base_model:finetune:org/base" in _INFO["tags"]
    assert meta.extra_data.get("hf.base_model_relation") == "adapter"
    assert meta.provenance["extra_data.hf.base_model_relation"] == _card(
        "#/base_model_relation"
    )


def test_datasets_from_the_tags_the_hub_adds() -> None:
    """With no card list, the ``dataset:`` tags name the datasets: the
    model's entry is the tag list's, each dataset's name its own tag's."""
    info = {**_INFO, "tags": ["x", "dataset:o/d", "dataset:o/e", "dataset:o/d"]}
    meta = _read(card_data=_make_card_data(), hub_info=info)
    assert meta.provenance["dataset"] == (
        _API + "#/tags" + _TAG_SAYS + " | Note: prefix dataset:"
    )
    names = {
        ref.metadata.name: ref.metadata.provenance["name"] for ref in meta.datasets
    }
    assert names == {
        "o/d": _API + "#/tags/1" + _TAG_SAYS,
        "o/e": _API + "#/tags/2" + _TAG_SAYS,
    }


@pytest.mark.parametrize(
    ("stated", "pointer"),
    [("o/d", "#/datasets"), ([{"name": "o/d"}, 7, "o/e"], "#/datasets/2")],
    ids=["bare-string", "after-items-left-out"],
)
def test_a_dataset_name_points_at_its_item(stated: object, pointer: str) -> None:
    """A list item is addressed by its place in the list as the card holds
    it (items left out still count); one bare string by the key itself."""
    card = {**_make_card_data(), "datasets": stated}
    meta = _read(card_data=card, datasets={})
    last = meta.datasets[-1].metadata
    assert last.provenance["name"] == _card(pointer)


@pytest.mark.parametrize(
    ("length", "cut"),
    [(MAX_DESCRIPTION_CHARS, False), (MAX_DESCRIPTION_CHARS + 1, True)],
)
def test_a_description_cut_short_says_so(length: int, cut: bool) -> None:
    """A paragraph over the limit is cut and its claim says ``Change:
    cut``; one at the limit is whole and says nothing. The same for a
    dataset's."""
    text = "---\n---\n\n" + "a" * length
    datasets = {"o/d": {**_DATASETS["o/d"], "card_text": text}}
    meta = _read(card_text=text, datasets=datasets)
    said = " | Change: cut" if cut else ""
    assert meta.description == "a" * MAX_DESCRIPTION_CHARS
    assert meta.provenance["description"] == _card(
        None, says=_PARAGRAPH + " | Basis: declared" + said
    )
    dataset = meta.datasets[0].metadata
    assert dataset.description == "a" * MAX_DESCRIPTION_CHARS
    assert dataset.provenance["description"] == _card(
        None, _DATA, _PARAGRAPH + " | Basis: declared" + said
    )


def test_files_read_at_the_default_branch_say_so() -> None:
    """With no commit from the Hub, the card and the files were read at
    the default branch: each of their claims carries the rule, and no API
    claim does (none names the revision). A dataset's card likewise."""
    info = {key: value for key, value in _INFO.items() if key != "sha"}
    datasets = {"o/d": {**_DATASETS["o/d"], "info": {"author": "o"}}}
    meta = _read(hub_info=info, datasets=datasets)
    rule = " | Rule: default-branch"
    for field, entry in meta.provenance.items():
        if field not in ("license", "extra_data"):
            assert (rule in entry) == ("Kind: registry" not in entry), field
    assert rule in meta.provenance["type_of_model"]
    assert "version" not in meta.provenance
    dataset = meta.datasets[0].metadata.provenance
    assert dataset["description"].endswith(rule)
    assert "version" not in dataset
    # The model card's claim of the dataset's name is the model's.
    assert dataset["name"].endswith(rule)
