# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models of a Hugging Face Hub card, through the real reader:
each spelling once, the cap and its cut, the one-valued ``hf.base_model``
part and its claim, and the relation a Hub tag states of one base model.

See also: :mod:`tests.extract.remote.test_hub_route_claims` (every entry
of the route) and :mod:`tests.assemble.test_ai_base_models_several` (the
SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import time
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_models import CARD_BASE_MODELS_CAP
from pitloom.core.claim.entry import entry_claims
from pitloom.extract.remote import _hub_base_models
from pitloom.extract.remote.huggingface import read_huggingface
from pitloom.messages.files import Cap
from tests._author_routes import CREATED
from tests._memory_peak import memory_peak
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

_REPO = "https://huggingface.co/acme/model"


def _read(card: dict[str, Any], **served: Any) -> AiModelMetadata:
    with _patch_hf_calls(card_data=card, **served):
        return read_huggingface("acme/model")


def _locations(entry: str) -> list[object]:
    assert isinstance(entry, cm.ClaimText)
    return [c.source.location if c.source else None for c in entry_claims(entry) or ()]


def test_each_spelling_is_kept_once_as_written() -> None:
    """A spelling stated twice is one base model, its first place; another
    spelling of one model keeps its own claim (assembly folds it)."""
    meta = _read({"base_model": ["org/a", "ORG/A", "org/a", "org/b"]})
    assert meta.base_models == ["org/a", "ORG/A", "org/b"]
    assert _locations(meta.provenance["base_model"]) == [
        "#/base_model/0",
        "#/base_model/1",
        "#/base_model/3",
    ]


def test_more_than_the_cap_are_cut_said_once_and_on_the_claim(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    cap = Cap(1, CARD_BASE_MODELS_CAP.unit, CARD_BASE_MODELS_CAP.purpose)
    monkeypatch.setattr(_hub_base_models, "CARD_BASE_MODELS_CAP", cap)
    meta = _read({"base_model": ["o/a", "o/b"]})
    assert meta.base_models == ["o/a"]
    assert meta.provenance["base_model"].endswith("Change: cut")
    (record,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert record.getMessage() == (
        f"FORMAT=huggingface FILE={_REPO}: larger than the 1-entry "
        "model-card-base-models cap; the first 1 kept"
    )


@pytest.mark.parametrize(
    ("bases", "listed"),
    [
        (["org/base", "org/other"], ["org/base", "org/other"]),
        ([5, "org/a"], ["org/a"]),
        ("org/one", ["org/one"]),
    ],
    ids=["two", "text-only", "one-string"],
)
def test_the_hub_part_holds_every_base_model_at_the_key(
    bases: object, listed: list[str]
) -> None:
    """``hf.base_model`` is the whole list the card states (ruling 3's
    union would lose the rest), its claim at the card's key."""
    meta = _read({"base_model": bases})
    assert meta.extra_data["hf.base_model"] == listed
    assert _locations(meta.provenance["extra_data.hf.base_model"]) == ["#/base_model"]


@pytest.mark.parametrize(
    ("tags", "edges", "first"),
    [
        (
            ["base_model:quantized:ORG/A"],
            {"org/b": None, "org/a": "quantized"},
            "quantized",
        ),
        (
            ["base_model:org/a", "base_model:finetune", "base_model:other:org/a"],
            {"org/b": None, "org/a": None},
            None,
        ),
        (
            ["base_model:finetune: ", "base_model:adapter:org/a"],
            {"org/b": None, "org/a": "adapter"},
            "finetune",
        ),
        (
            ["base_model:merge:org/b", "base_model:merge:org/a"],
            {"org/b": "merge", "org/a": "merge"},
            "merge",
        ),
        (
            ["base_model:finetune:org/a", "base_model:quantized:org/b"],
            {"org/b": "quantized", "org/a": "finetune"},
            "finetune",
        ),
        (
            ["base_model:adapter:org/a", "base_model:merge:org/a"],
            {"org/b": None, "org/a": "adapter"},
            "adapter",
        ),
    ],
    ids=[
        "one-tag",
        "no-relation-tag",
        "blank-id",
        "two-merge-tags",
        "two-relations",
        "first-tag-of-a-base",
    ],
)
def test_each_tag_s_relation_is_on_the_edge_of_the_base_it_names(
    tags: list[str], edges: dict[str, str | None], first: str | None
) -> None:
    """``base_model:quantized:org/a`` says nothing of ``org/b``; each tag
    states the relation of its own base, the first for a base named twice,
    and ``hf.base_model_relation`` is the first tag's."""
    info = {"id": "acme/model", "tags": tags}
    card = {"base_model": ["org/b", "https://huggingface.co/org/a"]}
    with _patch_hf_calls(card_data=card, hub_info=info):
        sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    graph = json.loads(sbom)["@graph"]
    names = {e.get("spdxId"): e.get("name") for e in graph}
    found = {
        names[e["to"][0]]: e.get("comment")
        for e in graph
        if e.get("relationshipType") == "descendantOf"
    }
    assert found == {
        name: None if rel is None else f"derivation: {rel}"
        for name, rel in edges.items()
    }
    meta = _read(card, hub_info=info)
    assert meta.extra_data.get("hf.base_model_relation") == first


def test_no_more_relation_tags_than_the_cap_are_read(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The Hub's tags are its answer: past 100 relation tags none is read,
    said once; a relation of a tag past them is on no edge."""
    tags = [f"base_model:finetune:org/t{i}" for i in range(100)]
    tags += ["arxiv:2301.00001", "base_model:merge:org/late", "base_model:adapter:x"]
    meta = _read({"base_model": ["org/t0", "org/late"]}, hub_info={"tags": tags})
    relations = meta.base_model_relations or {}
    assert len(relations) == 100 and "org/late" not in relations
    assert meta.arxiv_ids == ["2301.00001"]
    (record,) = [
        r
        for r in caplog.records
        if r.levelno == logging.WARNING and "relation-tags" in r.getMessage()
    ]
    assert record.getMessage() == (
        f"FORMAT=huggingface FILE={_REPO}: larger than the 100-entry "
        "base-model-relation-tags cap; the first 100 read"
    )


@pytest.mark.parametrize("key", ["datasets", "base_model"])
def test_an_aliased_text_is_read_once(key: str) -> None:
    """A YAML alias names one object again: a card naming one 20 KB text
    2,000 times costs what the text costs once, not 40 MB."""
    text = " o/" + "a" * 20_000 + " "
    start = time.monotonic()
    with memory_peak() as peak:
        meta = _read({key: [text] * 2_000 + ["org/real"]})
    assert time.monotonic() - start < 10
    assert peak.allocated < 10_000_000
    if key == "base_model":
        assert meta.base_models == [text, "org/real"]
    else:
        assert len(meta.datasets) == 2


def test_a_repeated_language_object_is_listed_once() -> None:
    language = "".join(["e", "n"])  # a string object of its own
    meta = _read({"language": [language, language, "th"]})
    assert meta.extra_lists["hf.language"] == ["en", "th"]


@pytest.mark.parametrize(
    ("value", "bases", "said_of"),
    [
        ({"a": 1}, None, "is neither a text nor a list; no base"),
        (5, None, "is neither a text nor a list; no base"),
        ([5, "org/a", {"a": 1}, None], ["org/a"], "lists 3 item(s) that"),
        (None, None, None),
        (["org/a", " "], ["org/a"], None),
    ],
    ids=["mapping", "number", "items", "null", "blank-item"],
)
def test_a_hub_card_s_base_model_that_is_no_text_is_said_once(
    caplog: pytest.LogCaptureFixture,
    value: object,
    bases: list[str] | None,
    said_of: str | None,
) -> None:
    """As of a local card: what names no model is one ``card-malformed``
    line naming the card by its repository id, once however often the card
    is read."""
    caplog.set_level(logging.INFO, logger="pitloom")
    assert _read({"base_model": value}).base_models == bases
    _read({"base_model": value})
    lines = [
        r.getMessage()
        for r in caplog.records
        if r.levelno >= logging.INFO
        and getattr(r, "pitloom_code", "") == "card-malformed"
    ]
    if said_of is None:
        assert not lines
    else:
        (line,) = lines
        # Named as a card that does not parse is: by its repository id.
        assert line.startswith(f"FILE=acme/model: model card base_model {said_of}")


@pytest.mark.parametrize("value", [["adapter"], 5, True, {"a": 1}])
def test_a_hub_card_s_relation_that_is_no_text_is_said_once(
    caplog: pytest.LogCaptureFixture, value: object
) -> None:
    card = {"base_model": "o/b", "base_model_relation": value}
    assert "hf.base_model_relation" not in _read(card).extra_data
    _read(card)
    (line,) = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == "card-malformed"
    ]
    assert line.startswith("FILE=acme/model: model card base_model_relation is not a")
