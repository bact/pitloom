# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""What a fragment's other elements say once its base-model stub is joined
to another package: an element the merge renames keeps the references to it.

See also: tests/assemble/test_fragments_base_stubs.py (the join).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT
from tests._author_routes import isolate
from tests._spdx3_validate import assert_spdx3_valid

from ._base_model_projects import edges, graph_of, loom

pytestmark = pytest.mark.platform  # files written, read and merged

_NS = "https://ex.org/d#"
_INFO = {
    "type": "CreationInfo",
    "@id": "_:info",
    "specVersion": "3.0.1",
    "created": "2026-01-01T00:00:00Z",
    "createdBy": [f"{_NS}me"],
}


def _element(kind: str, spdx_id: str, **stated: Any) -> dict[str, Any]:
    element = {"type": kind, "spdxId": _NS + spdx_id, "creationInfo": "_:info"}
    return {**element, **stated}


def _relation(spdx_id: str, kind: str, to: str, **stated: Any) -> dict[str, Any]:
    ends = {"from": f"{_NS}m", "to": [_NS + to], "relationshipType": kind}
    return _element("Relationship", spdx_id, **ends, **stated)


def _note(spdx_id: str, subject: str, statement: str) -> dict[str, Any]:
    about = {"subject": _NS + subject, "statement": statement}
    return _element("Annotation", spdx_id, annotationType="other", **about)


def _base(spdx_id: str, name: str) -> dict[str, Any]:
    page = {
        "type": "ExternalRef",
        "comment": BASE_MODEL_REF_COMMENT,
        "externalRefType": "altWebPage",
        "locator": [f"https://huggingface.co/{name}"],
    }
    return _element("ai_AIPackage", spdx_id, name=name, externalRef=[page])


def _dataset(value: str) -> dict[str, Any]:
    digest = {"type": "Hash", "algorithm": "sha256", "hashValue": value * 64}
    stated = {"dataset_datasetType": ["text"], "verifiedUsing": [digest]}
    return _element("dataset_DatasetPackage", "ds", name=f"set-{value}", **stated)


def _merges(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *parts: list[dict[str, Any]]
) -> list[Path]:
    """``loom merge`` of *parts* in every order."""
    isolate(tmp_path, monkeypatch)
    merges = []
    for number, order in enumerate(itertools.permutations(parts)):
        folder = tmp_path / f"in{number}"
        folder.mkdir()
        for at, part in enumerate(order):
            graph = [_INFO, _element("Person", "me", name="Me"), *part]
            text = json.dumps(
                {
                    "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
                    "@graph": graph,
                }
            )
            (folder / f"{at}.json").write_text(text, encoding="utf-8")
        merges.append(tmp_path / f"merged{number}.json")
        loom(monkeypatch, "merge", folder, "-o", merges[-1])
    return merges


def test_a_renamed_dataset_keeps_its_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two datasets of one id: the second gets a new one, and what the
    fragment with a base model says of it follows."""
    document = [
        _element("ai_AIPackage", "m", name="m"),
        _base("a", "org/a"),
        _relation("own", "descendantOf", "a"),
    ]
    one = [_dataset("1"), _relation("t1", "trainedOn", "ds")]
    two = [
        _dataset("2"),
        _relation("t2", "trainedOn", "ds"),
        _base("stub", "org/a"),
        _relation("f", "descendantOf", "stub", comment="derivation: finetune"),
    ]
    for merged in _merges(tmp_path, monkeypatch, document, one, two):
        graph = graph_of(merged)
        names = {e.get("spdxId"): e.get("name") for e in graph}
        trained = {
            names[to]
            for e in graph
            if e.get("relationshipType") == "trainedOn"
            for to in e["to"]
        }
        assert trained == {"set-1", "set-2"}, merged.name
        assert edges(merged) == [("m", "org/a", "", "derivation: finetune")]
        assert_spdx3_valid(merged)


def test_a_note_follows_its_relationship(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two edges of one numbered id, each with a note about it."""
    document = [_element("ai_AIPackage", "m", name="m")]
    parts = [document]
    for at, (name, word) in enumerate((("a", "finetune"), ("b", "adapter"))):
        document += [
            _base(name, f"org/{name}"),
            _relation(name * 2, "descendantOf", name),
        ]
        parts.append(
            [
                _base(f"stub{at}", f"org/{name}"),
                _relation(
                    "R-1", "descendantOf", f"stub{at}", comment=f"derivation: {word}"
                ),
                _note(f"n{at}", "R-1", f"org/{name}"),
            ]
        )
    for merged in _merges(tmp_path, monkeypatch, *parts):
        graph = graph_of(merged)
        held = {e["spdxId"]: e for e in graph if "spdxId" in e}
        notes = {
            e["statement"]: [held[to]["name"] for to in held[e["subject"]]["to"]]
            for e in graph
            if str(e.get("statement")).startswith("org/")
        }
        assert notes == {"org/a": ["org/a"], "org/b": ["org/b"]}, merged.name
