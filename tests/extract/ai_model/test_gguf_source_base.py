# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The model a GGUF file was converted from: ``general.source.repo_url``,
else ``general.source.url``, one more base model after the entries, its
claim at that key (the originator's, declared) and its relation
``converted``, with a claim of its own.

See also: :mod:`tests.extract.ai_model.test_gguf_base_models` (the
numbered entries).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.base_model_display import statement_key
from pitloom.core.claim.entry import entry_claims
from pitloom.extract.ai_model._gguf_base_models import read_gguf_base_models
from pitloom.extract.ai_model.gguf import read_gguf
from tests.extract.ai_model.gguf_builders import gguf_file, text_kv

pytestmark = pytest.mark.platform  # model fields read

_COUNT = "general.base_model.count"
_REPO = "general.source.repo_url"
_URL = "general.source.url"
_HUB = "https://huggingface.co/org/src"


def _claims(entry: str | None) -> list[cm.Claim]:
    if entry is None:
        return []
    assert isinstance(entry, cm.ClaimText)
    found = list(entry_claims(entry) or ())
    for claim in found:
        assert not cm.claim_problems(claim)
    return found


def _read(
    fields: dict[str, Any],
) -> tuple[list[str] | None, dict[int, tuple[str, ...]], list[object], list[object]]:
    provenance: dict[str, str] = {}
    read = read_gguf_base_models(fields, "m.gguf", "m.gguf", provenance)
    bases = _claims(provenance.get("base_model"))
    relations = _claims(provenance.get("base_model_relation"))
    for claim in (*bases, *relations):
        assert (claim.asserter, claim.basis) == (cm.ORIGINATOR, cm.DECLARED)
    return (
        None if read is None else read.texts,
        {} if read is None else read.relations,
        [c.source.location for c in bases if c.source],
        [c.source.location for c in relations if c.source],
    )


@pytest.mark.parametrize(
    ("fields", "texts", "where"),
    [
        ({_REPO: _HUB}, [_HUB], _REPO),
        ({_URL: "https://example.org/src"}, ["https://example.org/src"], _URL),
        ({_REPO: _HUB, _URL: "https://example.org/src"}, [_HUB], _REPO),
        (
            {_REPO: " ", _URL: "https://example.org/src"},
            ["https://example.org/src"],
            _URL,
        ),
        ({_COUNT: 0, _REPO: _HUB}, [_HUB], _REPO),
    ],
    ids=["repo-url", "url", "repo-url-first", "blank-repo-url", "count-0"],
)
def test_the_source_is_a_converted_base_model(
    fields: dict[str, Any], texts: list[str], where: str
) -> None:
    """Alone, or beside a count of 0 (the converted model named no base of
    its own; this file names that model)."""
    assert _read(fields) == (texts, {0: ("converted",)}, [where], [where])


def test_the_source_comes_after_the_entries() -> None:
    fields = {
        _COUNT: 1,
        "general.base_model.0.repo_url": "https://huggingface.co/org/grand",
        _REPO: _HUB,
    }
    assert _read(fields) == (
        ["https://huggingface.co/org/grand", _HUB],
        {1: ("converted",)},
        ["general.base_model.0.repo_url", _REPO],
        [_REPO],
    )


@pytest.mark.parametrize(
    ("fields", "texts"),
    [({}, None), ({_REPO: " "}, None), ({_COUNT: 0}, [])],
    ids=["nothing", "blank", "count-0-alone"],
)
def test_no_source_adds_no_base_model_and_no_relation(
    fields: dict[str, Any], texts: list[str] | None
) -> None:
    read_texts, relations, _, relation_at = _read(fields)
    assert (read_texts, relations, relation_at) == (texts, {}, [])


def test_an_entry_spelt_as_the_source_is_the_source() -> None:
    """An entry naming the source by the same text and nothing else is one
    base model, kept at the entry's place: it carries ``converted``, with
    the claim at the source's key."""
    fields = {_COUNT: 1, "general.base_model.0.repo_url": _HUB, _REPO: _HUB}
    assert _read(fields) == (
        [_HUB],
        {0: ("converted",)},
        ["general.base_model.0.repo_url"],
        [_REPO],
    )


@pytest.mark.parametrize(
    ("key", "locator"),
    [(_REPO, None), (_URL, "https://huggingface.co//data/m")],
    ids=["repo-url", "url"],
)
def test_a_hub_url_naming_no_model_is_a_locator_only_as_a_url(
    key: str, locator: str | None
) -> None:
    """``gguf-py`` writes a ``repo_url`` on the Hub host for a local path:
    no page of the model, so no locator. A ``url`` is a page as written."""
    text = "https://huggingface.co//data/m"
    read = read_gguf_base_models({key: text}, "m.gguf", "m.gguf", {})
    assert read is not None
    assert statement_key(text, read.details[0])[1] == locator


@pytest.mark.parametrize(
    ("name", "relations"), [("org/src", {}), ("org/m", {0: ("converted",)})]
)
def test_a_source_naming_the_model_itself_states_no_relation(
    tmp_path: Path, name: str, relations: dict[int, tuple[str, ...]]
) -> None:
    """The assembler draws no edge to the model itself, so nothing would
    carry the relation: neither it nor its claim is kept."""
    pytest.importorskip("gguf")
    path = tmp_path / "m.gguf"
    pairs = [text_kv("general.name", name), text_kv(_REPO, _HUB)]
    path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    meta = read_gguf(path)
    assert meta.base_models == [_HUB]
    assert meta.base_model_relations_at == relations
    assert ("base_model_relation" in meta.provenance) == bool(relations)
