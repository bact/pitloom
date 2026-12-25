# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merge of an SBOM that holds a ``dependsOn`` as a plain ``Relationship``
with one that holds it as a ``LifecycleScopedRelationship``: one edge, of the
more exact class and with the scope that is stated, in both file orders.

See also: tests/assemble/test_fragments_relationships.py (the other fields),
tests/core/test_relationship_class.py (the types).
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom
from pitloom.assemble.spdx3._fragments_lifecycle import read_lifecycle_class
from tests._license_graph import fragment_graph
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform  # files written, read and merged

_BASE = "https://example.org/base"
_FRAG = "https://example.org/frag"
_KEPT = f"{_BASE}#Relationship-1"
_OTHER = f"{_FRAG}#Relationship-9"
_SCOPED = "LifecycleScopedRelationship"


def _edge(spdx_id: str, scope: str | None = "", **extra: Any) -> dict[str, Any]:
    """A plain ``dependsOn``; a scoped one with a *scope*, or ``None``."""
    edge: dict[str, Any] = {
        "type": "Relationship" if scope == "" else _SCOPED,
        "spdxId": spdx_id,
        "from": f"{_BASE}#a",
        "to": [f"{_BASE}#b"],
        "relationshipType": "dependsOn",
    }
    return edge | ({"scope": scope} if scope else {}) | extra


def _document(namespace: str, *elements: dict[str, Any]) -> dict[str, Any]:
    packages = [
        {"type": "software_Package", "spdxId": f"{_BASE}#{n}", "name": n} for n in "ab"
    ]
    return fragment_graph([*packages, *elements], namespace)


def _merged(tmp_path: Path, *documents: dict[str, Any]) -> list[dict[str, Any]]:
    """The relationships and notes of the merge of *documents*, the same in
    both file orders; each merge is valid."""
    found: list[list[dict[str, Any]]] = []
    for order in (documents, documents[::-1]):
        directory = tmp_path / str(len(found))
        directory.mkdir()
        for at, document in enumerate(order):
            (directory / f"{at}.json").write_text(json.dumps(document), "utf-8")
        merged = generate_merged_sbom(directory)
        (tmp_path / f"{len(found)}.json").write_text(merged, encoding="utf-8")
        assert_spdx3_valid(tmp_path / f"{len(found)}.json")
        graph = json.loads(merged)["@graph"]
        elements = [
            e
            for e in graph
            if e["type"] in ("Relationship", _SCOPED)
            or (e["type"] == "Annotation" and e["spdxId"].startswith(_FRAG))
        ]
        found.append(sorted(elements, key=lambda e: str(e["spdxId"])))
    ids = [[(e["spdxId"], e["type"], e.get("scope")) for e in part] for part in found]
    assert ids[0] == ids[1]
    return found[0]


@pytest.mark.parametrize("other_id", [_KEPT, _OTHER], ids=["one-id", "two-ids"])
@pytest.mark.parametrize(
    ("first", "second", "scope"),
    [
        pytest.param("", None, None, id="plain-scoped"),
        pytest.param(None, "", None, id="scoped-plain"),
        pytest.param("", "runtime", "runtime", id="plain-runtime"),
        pytest.param("runtime", "", "runtime", id="runtime-plain"),
        pytest.param(None, "build", "build", id="scoped-build"),
        pytest.param("", "", None, id="plain-plain"),
    ],
)
def test_an_edge_of_an_older_sbom_is_the_same_edge(
    tmp_path: Path,
    first: str | None,
    second: str | None,
    scope: str | None,
    other_id: str,
) -> None:
    (edge,) = _merged(
        tmp_path,
        _document(_BASE, _edge(_KEPT, first)),
        _document(_FRAG, _edge(other_id, second, comment="why")),
    )
    assert (edge["spdxId"], edge["type"], edge.get("scope"), edge["comment"]) == (
        _KEPT,
        _SCOPED,
        scope,
        "why",
    )


def test_two_scopes_stay_two_and_neither_takes_a_third(tmp_path: Path) -> None:
    """Nothing says which of the two an edge without a scope is."""
    edges = _merged(
        tmp_path,
        _document(_BASE, _edge(_KEPT, "build"), _edge(f"{_BASE}#Relationship-2")),
        _document(_FRAG, _edge(_OTHER, "runtime")),
    )
    assert [e.get("scope") for e in edges] == ["build", None, "runtime"]


def test_a_note_on_a_plain_edge_follows_it(tmp_path: Path) -> None:
    note = {
        "type": "Annotation",
        "spdxId": f"{_FRAG}#Annotation-1",
        "subject": _OTHER,
        "annotationType": "other",
        "statement": "a note on the edge",
    }
    edge, annotation = _merged(
        tmp_path,
        _document(_BASE, _edge(_KEPT, None)),
        _document(_FRAG, _edge(_OTHER), note),
    )
    assert (edge["type"], annotation["subject"]) == (_SCOPED, _KEPT)


def test_two_values_keep_two_edges_and_no_scope_moves(tmp_path: Path) -> None:
    edges = _merged(
        tmp_path,
        _document(_BASE, _edge(_KEPT, completeness="complete")),
        _document(_FRAG, _edge(_OTHER, "runtime", completeness="incomplete")),
    )
    assert [(e["type"], e.get("scope")) for e in edges] == [
        (_SCOPED, None),
        (_SCOPED, "runtime"),
    ]


@pytest.mark.parametrize("ids", list(itertools.permutations("123")), ids="".join)
def test_no_scope_moves_to_an_edge_that_conflicts(
    tmp_path: Path, ids: tuple[str, ...]
) -> None:
    """Nobody says "complete at runtime", whatever the ids."""
    first, second, third = (f"{_BASE}#Relationship-{n}" for n in ids)
    edges = _merged(
        tmp_path,
        _document(_BASE, _edge(first, None, completeness="complete")),
        _document(
            _FRAG,
            _edge(second, "runtime", completeness="incomplete"),
            _edge(third, "runtime"),
        ),
    )
    assert {(e.get("scope"), e["completeness"]) for e in edges} == {
        (None, "complete"),
        ("runtime", "incomplete"),
    }
    assert len(edges) == 2


def test_two_edges_without_a_scope_take_none(tmp_path: Path) -> None:
    edges = _merged(
        tmp_path,
        _document(
            _BASE,
            _edge(_KEPT, completeness="complete"),
            _edge(f"{_BASE}#Relationship-2", completeness="incomplete"),
        ),
        _document(_FRAG, _edge(_OTHER, "runtime")),
    )
    assert [e.get("scope") for e in edges] == [None, None, "runtime"]


@pytest.mark.parametrize("rel_type", ["contains", "generates", "other"])
def test_a_type_with_no_lifecycle_keeps_its_class_and_scope(
    tmp_path: Path, rel_type: str
) -> None:
    same = {"relationshipType": rel_type, "comment": "why"}
    edges = _merged(
        tmp_path,
        _document(_BASE, _edge(_KEPT, **same)),
        _document(
            _FRAG,
            _edge(_OTHER, None, **same),
            _edge(f"{_FRAG}#Relationship-10", "build", **same),
        ),
    )
    assert [(e["type"], e.get("scope")) for e in edges] == [
        ("Relationship", None),
        (_SCOPED, "build"),
        (_SCOPED, None),
    ]


def test_a_relationship_without_an_id_is_read_too() -> None:
    objects = spdx3.SHACLObjectSet()
    objects.add(spdx3.Relationship(relationshipType=spdx3.RelationshipType.dependsOn))
    read_lifecycle_class(objects)
    assert [type(o) for o in objects.objects] == [spdx3.LifecycleScopedRelationship]


@pytest.mark.parametrize("classes", [("", "runtime"), (None, None)], ids=str)
@pytest.mark.parametrize(
    ("other", "prop"),
    [
        ({"to": [f"{_BASE}#c"]}, "to"),
        ({"from": f"{_BASE}#c"}, "to"),
        ({"relationshipType": "hasOptionalDependency"}, "relationshipType"),
    ],
    ids=["to", "from", "type"],
)
def test_two_edges_of_one_id_stay_two(
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    classes: tuple[str | None, str | None],
    other: dict[str, Any],
    prop: str,
) -> None:
    """Two runs can number their relationships differently."""
    first, second = classes
    package = {"type": "software_Package", "spdxId": f"{_BASE}#c", "name": "c"}
    graphs = (
        _document(_BASE, package, _edge(_KEPT, first)),
        _document(_FRAG, package, _edge(_KEPT, second, **other)),
    )
    said = []
    for at, order in enumerate((graphs, graphs[::-1])):
        folder = tmp_path / str(at)
        folder.mkdir()
        for name, graph in zip("ab", order, strict=True):
            (folder / f"{name}.json").write_text(json.dumps(graph), "utf-8")
        capfd.readouterr()
        merged = json.loads(generate_merged_sbom(folder))["@graph"]
        edges = [e for e in merged if "relationshipType" in e]
        want = [_edge(_KEPT, first), _edge(_KEPT, second, **other)]
        shape = [(e["from"], e["to"], e["relationshipType"]) for e in want]
        got = [(e["from"], e["to"], e["relationshipType"]) for e in edges]
        assert sorted(got) == sorted(shape)
        assert {e.get("scope") for e in edges} == {first or None, second or None}
        said.append(capfd.readouterr().err)
    assert all(f"with another {prop}; both kept" in lines for lines in said)


@pytest.mark.parametrize(
    ("unscoped", "scoped", "kept"),
    [
        ({"completeness": "complete"}, {}, 2),
        ({"completeness": "complete"}, {"completeness": "complete"}, 1),
        ({"completeness": "noAssertion"}, {}, 1),
        ({}, {"completeness": "complete"}, 1),
    ],
    ids=["only-unscoped", "both", "no-assertion", "only-scoped"],
)
def test_a_completeness_is_never_moved_to_a_scope(
    tmp_path: Path, unscoped: dict[str, str], scoped: dict[str, str], kept: int
) -> None:
    edges = _merged(
        tmp_path,
        _document(_BASE, _edge(_KEPT, None, **unscoped)),
        _document(_FRAG, _edge(_OTHER, "runtime", **scoped)),
    )
    assert len(edges) == kept
    of_runtime = [e.get("completeness") for e in edges if "scope" in e]
    assert of_runtime in ([scoped.get("completeness")], ["noAssertion"])


def test_another_start_keeps_an_edge_off_a_scope(tmp_path: Path) -> None:
    edges = _merged(
        tmp_path,
        _document(_BASE, _edge(_KEPT, None, startTime="2026-01-01T00:00:00Z")),
        _document(_FRAG, _edge(_OTHER, "build", startTime="2026-02-01T00:00:00Z")),
    )
    assert [e.get("scope") for e in edges] == [None, "build"]


def test_an_edge_waits_for_its_end_to_be_folded(tmp_path: Path) -> None:
    """Two scopes are stated of the test of one edge, stated twice."""
    test = {"relationshipType": "hasTest", "to": [f"{_BASE}#b"]}
    edges = _merged(
        tmp_path,
        _document(
            _BASE,
            _edge(_KEPT, None),
            _edge(f"{_BASE}#Relationship-2", None, **test | {"from": _KEPT}),
            _edge(f"{_BASE}#Relationship-3", "runtime", **test | {"from": _KEPT}),
        ),
        _document(
            _FRAG,
            _edge(_OTHER, "runtime"),
            _edge(f"{_FRAG}#Relationship-10", "build", **test | {"from": _OTHER}),
        ),
    )
    tests = [e for e in edges if e["relationshipType"] == "hasTest"]
    assert {e["from"] for e in tests} == {_KEPT}
    assert [e.get("scope") for e in tests] == [None, "runtime", "build"]
