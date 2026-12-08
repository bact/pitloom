# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The unification record a merge writes: ``unification/2``, whose key
``fragment`` (singular, though it holds a list) names the fragments the
dropped elements came from, sorted.

See also: tests/assemble/test_annotation_provenance_annotations.py (the
builder alone) and tests/core/test_fragments_merge_licenses.py (which
elements unify).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3.document import build
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.config import FragmentConfig
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from tests._license_graph import (
    fragment_graph,
    graph_of,
    license_node,
    licensed_package,
    write_fragment,
)

pytestmark = pytest.mark.platform

_NS = "https://spdx.org/spdxdocs/frag"
_V1 = SCHEMA_BASE + "unification/1"
_V2 = SCHEMA_BASE + "unification/2"


def _mit_fragment(name: str) -> dict[str, Any]:
    """A fragment, in its own namespace, with one package under ``MIT``."""
    ns = f"{_NS}-{name}"
    return fragment_graph(
        [
            license_node(f"{ns}#L", "expression", "MIT"),
            *licensed_package("P", f"{ns}#L", ns),
        ],
        ns,
    )


def _merge(tmp: Path, documents: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge *documents* (file name -> fragment), in the order given, into
    a project under ``MIT``."""
    exporter = build(
        DocumentModel(
            project=ProjectMetadata(name="demo", version="1.0", license_name="MIT"),
            creation_metadata=CreationMetadata(
                creation_datetime="2026-01-01T00:00:00Z"
            ),
        )
    )
    for file_name, document in documents.items():
        write_fragment(tmp / file_name, document)
    merge_fragments(tmp, [FragmentConfig(path=name) for name in documents], exporter)
    return graph_of(exporter)


def _statements(graph: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    """Every JSON statement of *kind* in *graph*."""
    found: list[dict[str, Any]] = []
    for element in graph:
        if element["type"] == "Annotation" and element["statement"].startswith("{"):
            statement = json.loads(element["statement"])
            if statement.get("kind") == kind:
                found.append(statement)
    return found


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["one.spdx3.json"], ["one.spdx3.json"]),
        # Merged b first, then a: the record sorts them.
        (["b.spdx3.json", "a.spdx3.json"], ["a.spdx3.json", "b.spdx3.json"]),
    ],
    ids=["one", "several"],
)
def test_record_names_its_fragments_under_the_singular_key(
    tmp_path: Path, names: list[str], expected: list[str]
) -> None:
    graph = _merge(tmp_path, {name: _mit_fragment(name[0]) for name in names})
    statements = _statements(graph, "unification")
    assert len(statements) == 1
    statement = statements[0]
    assert statement["schema"] == _V2
    assert statement["fragment"] == expected
    assert "fragments" not in statement
    assert sorted(statement) == ["criterion", "fragment", "kind", "schema", "unified"]
    assert statement["criterion"] == "license"
    assert len(statement["unified"]) == len(names)


def test_merge_writes_no_record_of_the_old_version(tmp_path: Path) -> None:
    graph = _merge(tmp_path, {"one.spdx3.json": _mit_fragment("o")})
    text = json.dumps(graph)
    assert "provenance/unification/2" in text
    assert "provenance/unification/1" not in text


def test_a_fragments_old_record_passes_a_merge_as_it_is(tmp_path: Path) -> None:
    """Nothing reads a unification record: one of the old version, in a
    fragment, is kept byte for byte and not rewritten."""
    old = json.dumps(
        {
            "schema": _V1,
            "kind": "unification",
            "criterion": "sha256",
            "unified": [f"{_NS}-o#gone"],
            "fragments": ["earlier.spdx3.json"],
        }
    )
    document = _mit_fragment("o")
    document["@graph"].append(
        {
            "type": "Annotation",
            "spdxId": f"{_NS}-o#Annotation-old",
            "creationInfo": "_:ci",
            "annotationType": "other",
            "contentType": "application/json",
            "subject": f"{_NS}-o#P",
            "statement": old,
        }
    )
    graph = _merge(tmp_path, {"one.spdx3.json": document})
    kept = [e["statement"] for e in graph if e.get("spdxId", "").endswith("-old")]
    assert kept == [old]
    schemas = sorted(s["schema"] for s in _statements(graph, "unification"))
    assert schemas == [_V1, _V2]
