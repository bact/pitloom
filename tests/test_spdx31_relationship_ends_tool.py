# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relationship-end tool on hand-written SBOMs, so that nothing here
depends on what Pitloom writes.

See also: tests/_spdx31_relationship_ends.py,
tests/test_spdx31_relationship_ends.py (the SBOMs Pitloom writes).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

import pytest

from tests._spdx31_relationship_ends import MODEL, relationship_end_findings

_MIT = "https://spdx.org/licenses/MIT"
_INFO = {"creationInfo": "_:c"}


def _document() -> list[dict[str, Any]]:
    """A small SBOM graph that breaks no rule, written by hand."""
    edges: list[tuple[str, str, str, dict[str, str]]] = [
        ("dependsOn", "a", "b", {"type": "LifecycleScopedRelationship"}),
        ("hasDeclaredLicense", "a", "l", {}),
        ("contains", "a", "f", {}),
    ]
    return [
        {
            "type": "CreationInfo",
            "@id": "_:c",
            "specVersion": "3.0.1",
            "created": "2026-01-01T00:00:00Z",
            "createdBy": ["urn:x:agent"],
        },
        {"type": "Agent", "spdxId": "urn:x:agent", "name": "A", **_INFO},
        {"type": "software_Package", "spdxId": "urn:x:a", "name": "a", **_INFO},
        {"type": "software_Package", "spdxId": "urn:x:b", "name": "b", **_INFO},
        {"type": "software_File", "spdxId": "urn:x:f", "name": "f", **_INFO},
        {"type": "Annotation", "spdxId": "urn:x:n", "name": "n", **_INFO},
        {
            "type": "simplelicensing_LicenseExpression",
            "spdxId": "urn:x:l",
            "simplelicensing_licenseExpression": "MIT",
            **_INFO,
        },
        *(
            {
                "type": "Relationship",
                "spdxId": f"urn:x:{kind}",
                "relationshipType": kind,
                "from": f"urn:x:{source}",
                "to": [f"urn:x:{target}"],
                **_INFO,
                **extra,
            }
            for kind, source, target, extra in edges
        ),
    ]


def _findings(graph: list[dict[str, Any]]) -> list[str]:
    document = {
        "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
        "@graph": graph,
    }
    return relationship_end_findings(json.dumps(document))


def _edge(
    name: str, kind: str, source: str, *targets: str, cls: str = "Relationship"
) -> dict[str, Any]:
    return {
        "type": cls,
        "spdxId": f"urn:x:{name}",
        "relationshipType": kind,
        "from": f"urn:x:{source}",
        "to": [f"urn:x:{target}" for target in targets],
        **_INFO,
    }


def _nodes() -> list[dict[str, Any]]:
    """The elements of :func:`_document` without its relationships."""
    return [e for e in _document() if "relationshipType" not in e]


def _relationship(graph: list[dict[str, Any]], kind: str) -> dict[str, Any]:
    return next(e for e in graph if e.get("relationshipType") == kind)


def _no_fault(_: list[dict[str, Any]]) -> None:
    pass


def _plain_class(graph: list[dict[str, Any]]) -> None:
    _relationship(graph, "dependsOn")["type"] = "Relationship"


def _licence_to_a_package(graph: list[dict[str, Any]]) -> None:
    _relationship(graph, "hasDeclaredLicense")["to"] = ["urn:x:b"]


def _licence_imported(graph: list[dict[str, Any]]) -> None:
    _relationship(graph, "hasDeclaredLicense")["to"] = [_MIT]


def _input_of_a_package(graph: list[dict[str, Any]]) -> None:
    _relationship(graph, "contains")["relationshipType"] = "hasInput"


def _licence_no_assertion(graph: list[dict[str, Any]]) -> None:
    rel = _relationship(graph, "hasDeclaredLicense")
    rel["to"] = ["expandedlicensing_NoAssertionLicense"]


@pytest.mark.parametrize(
    ("fault", "expected"),
    [
        (_no_fault, []),
        (_plain_class, ["dependsOn, class must be LifecycleScopedRelationship"]),
        (_licence_to_a_package, ["hasDeclaredLicense, to must be an AnyLicenseInfo"]),
        # A licence only imported has no type in the graph.
        (_licence_imported, ["hasDeclaredLicense, to must be an AnyLicenseInfo"]),
        (_input_of_a_package, ["hasInput, from must be a Build"]),
        # An individual of the model keeps its type, though not in the SBOM.
        (_licence_no_assertion, []),
    ],
)
def test_a_seeded_fault_is_found(
    fault: Callable[[list[dict[str, Any]]], None], expected: list[str]
) -> None:
    graph = _document()
    fault(graph)
    found = _findings(graph)
    assert len(found) == len(expected), found
    for line, part in zip(found, expected, strict=True):
        assert part in line


_SCOPED = "LifecycleScopedRelationship"


@pytest.mark.parametrize(
    "edges",
    [
        # to: a package, a file
        (("hasDeclaredLicense", "a", "b"), ("hasDeclaredLicense", "a", "f")),
        # from: a package, a file
        (("hasInput", "a", "b"), ("hasInput", "f", "b")),
        # the relationship's own class
        (("hasInput", "a", "b"), ("hasInput", "a", "b", _SCOPED)),
    ],
    ids=["to", "from", "class"],
)
def test_two_bad_relationships_differing_in_one_part_give_two_lines(
    edges: tuple[tuple[str, ...], ...],
) -> None:
    graph = _nodes()
    for index, (kind, source, target, *cls) in enumerate(edges):
        graph.append(_edge(str(index), kind, source, target))
        if cls:
            graph[-1]["type"] = cls[0]
    assert len(_findings(graph)) == 2


@pytest.mark.parametrize(
    ("targets", "bad"),
    [(("l", "b"), ("Package",)), (("b", "f"), ("File", "Package"))],
    ids=["one-bad", "two-bad"],
)
def test_each_target_of_a_relationship_is_checked(
    targets: tuple[str, ...], bad: tuple[str, ...]
) -> None:
    graph = [*_nodes(), _edge("r", "hasDeclaredLicense", "a", *targets)]
    assert _findings(graph) == [
        "When relationship is hasDeclaredLicense, to must be an AnyLicenseInfo"
        f" | Relationship from Package to {cls}"
        for cls in bad
    ]


@pytest.mark.parametrize(
    ("kind", "expected"), [("invokedBy", 0), ("usesTool", 1)], ids=["yes", "no"]
)
def test_the_relationship_type_of_an_end_is_read(kind: str, expected: int) -> None:
    graph = [
        *_nodes(),
        _edge("inner", kind, "a", "agent", cls=_SCOPED),
        _edge("outer", "delegatedTo", "agent", "inner", cls=_SCOPED),
    ]
    found = _findings(graph)
    assert len(found) == expected, found
    assert all("whose relationshipType is invokedBy" in line for line in found)


@pytest.mark.parametrize("end", ["from", "to"])
def test_a_relationship_without_an_end_is_not_skipped(end: str) -> None:
    edge = _edge("r", "contains", "a", "f")
    del edge[end]
    ends = {"from": "Package", "to": "File", end: "(none)"}
    assert _findings([*_nodes(), edge]) == [
        f"Relationship has no {end} | Relationship from {ends['from']} to {ends['to']}"
    ]


def test_an_individual_of_the_model_is_named_by_its_class() -> None:
    edge = _edge("r", "hasDeclaredLicense", "a")
    edge["to"] = ["NoAssertionElement"]
    assert _findings([*_nodes(), edge]) == [
        "When relationship is hasDeclaredLicense, to must be an AnyLicenseInfo"
        " | Relationship from Package to IndividualElement"
    ]


def test_every_rule_fires_but_those_on_createdby() -> None:
    """A plain relationship of each type a rule names, between two
    Annotations, which no rule accepts. The 3.0.1 context reads the value
    ``createdBy`` as the property ``Core/createdBy``, not as a type."""
    model = MODEL.read_text(encoding="utf-8")
    messages = set(re.findall(r'sh:message "(When relationship is [^"]+)"', model))
    kinds = set(
        re.findall(
            r"\$this <Core/relationshipType> <Core/RelationshipType/(\w+)>", model
        )
    )
    assert len(messages) == 71
    graph = _nodes()
    graph += [_edge(kind, kind, "n", "n") for kind in sorted(kinds)]
    fired = {line.split(" | ")[0] for line in _findings(graph)}
    silent = {m for m in messages if m.startswith("When relationship is createdBy,")}
    assert len(silent) == 2
    assert fired == messages - silent


def test_an_error_of_the_validator_is_not_swallowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr("pyshacl.validate", fail)
    with pytest.raises(RuntimeError, match="boom"):
        _findings(_document())
