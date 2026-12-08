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
import sys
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

_WINDOWS = sys.platform == "win32"

_NS = "https://spdx.org/spdxdocs/frag"
_V1 = SCHEMA_BASE + "unification/1"
_V2 = SCHEMA_BASE + "unification/2"


def _mit_fragment(name: str, value: str = "MIT") -> dict[str, Any]:
    """A fragment, in its own namespace, with one package under *value*."""
    ns = f"{_NS}-{name}"
    return fragment_graph(
        [
            license_node(f"{ns}#L", "expression", value),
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


def _raw_records(graph: list[dict[str, Any]]) -> list[str]:
    """The text of every unification record in *graph*."""
    return [
        e["statement"]
        for e in graph
        if e["type"] == "Annotation" and '"kind":"unification"' in e["statement"]
    ]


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


def test_two_fragments_in_either_order_give_the_same_record(tmp_path: Path) -> None:
    """The base's element is kept whichever fragment comes first, so the
    record is the same bytes in both orders."""
    names = ["a.spdx3.json", "b.spdx3.json"]
    records = []
    for order in (names, names[::-1]):
        graph = _merge(tmp_path, {name: _mit_fragment(name[0]) for name in order})
        records.append(_raw_records(graph))
    assert len(records[0]) == 1
    assert records[0] == records[1]


def test_nothing_unified_writes_no_record(tmp_path: Path) -> None:
    graph = _merge(tmp_path, {"one.spdx3.json": _mit_fragment("o", value="0BSD")})
    assert not _statements(graph, "unification")
    assert "provenance/unification/" not in json.dumps(graph)


def test_a_fragment_unifying_two_elements_is_named_once(tmp_path: Path) -> None:
    ns = f"{_NS}-o"
    document = _mit_fragment("o")
    document["@graph"].append(license_node(f"{ns}#L2", "expression", "MIT"))
    document["@graph"].extend(licensed_package("P2", f"{ns}#L2", ns))
    for element in document["@graph"][-3:]:
        element["creationInfo"] = "_:ci"
    graph = _merge(tmp_path, {"one.spdx3.json": document})
    statements = _statements(graph, "unification")
    assert len(statements) == 1
    assert statements[0]["unified"] == [f"{ns}#L", f"{ns}#L2"]
    assert statements[0]["fragment"] == ["one.spdx3.json"]


@pytest.mark.skipif(_WINDOWS, reason="a file name cannot hold these on Windows")
def test_a_fragment_name_is_written_raw_in_canonical_json(tmp_path: Path) -> None:
    """A newline and a ``|`` in the configured path: the list holds the
    string as configured, the newline as the JSON escape."""
    name = "a\n|b.spdx3.json"
    graph = _merge(tmp_path, {name: _mit_fragment("o")})
    records = _raw_records(graph)
    assert len(records) == 1
    assert '"fragment":["a\\n|b.spdx3.json"]' in records[0]
    assert json.loads(records[0])["fragment"] == [name]
