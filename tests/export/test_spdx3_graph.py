# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.export._spdx3_graph`: the relationship
descriptions ``to_json(describe_relationship=True)`` adds and the names they use.

See also: tests/export/test_spdx3_json.py (the exporter) and
tests/assemble/test_spdx3_compliance_shacl.py (the dedup passes and the sort
key against the SHACL rules).
"""

from __future__ import annotations

from typing import Any

from pitloom.export._spdx3_graph import annotate_relationships, build_id_to_name_map


def test_annotate_relationships_uses_name_field() -> None:
    graph: list[dict[str, Any]] = [
        {"spdxId": "urn:x#A", "name": "app"},
        {"spdxId": "urn:x#B", "name": "lib"},
        {
            "spdxId": "urn:x#Rel-1",
            "relationshipType": "dependsOn",
            "from": "urn:x#A",
            "to": ["urn:x#B"],
        },
    ]
    annotate_relationships(graph)
    rel = graph[2]
    assert rel["description"] == "app dependsOn: lib"


def test_annotate_relationships_multiple_to_ids_are_joined() -> None:
    graph: list[dict[str, Any]] = [
        {"spdxId": "urn:x#A", "name": "app"},
        {"spdxId": "urn:x#B", "name": "lib-b"},
        {"spdxId": "urn:x#C", "name": "lib-c"},
        {
            "spdxId": "urn:x#Rel-1",
            "relationshipType": "dependsOn",
            "from": "urn:x#A",
            "to": ["urn:x#B", "urn:x#C"],
        },
    ]
    annotate_relationships(graph)
    assert graph[3]["description"] == "app dependsOn: lib-b, lib-c"


def test_annotate_relationships_falls_back_to_license_expression() -> None:
    graph: list[dict[str, Any]] = [
        {"spdxId": "urn:x#A", "name": "app"},
        {
            "spdxId": "urn:x#Lic-1",
            "simplelicensing_licenseExpression": "MIT",
        },
        {
            "spdxId": "urn:x#Rel-1",
            "relationshipType": "hasConcludedLicense",
            "from": "urn:x#A",
            "to": ["urn:x#Lic-1"],
        },
    ]
    annotate_relationships(graph)
    assert graph[2]["description"] == "app hasConcludedLicense: MIT"


def test_annotate_relationships_falls_back_to_description_field() -> None:
    graph: list[dict[str, Any]] = [
        {"spdxId": "urn:x#A", "name": "app"},
        {"spdxId": "urn:x#B", "description": "a bespoke note"},
        {
            "spdxId": "urn:x#Rel-1",
            "relationshipType": "dependsOn",
            "from": "urn:x#A",
            "to": ["urn:x#B"],
        },
    ]
    annotate_relationships(graph)
    assert graph[2]["description"] == "app dependsOn: a bespoke note"


def test_annotate_relationships_falls_back_to_id_suffix() -> None:
    """When an element has neither name, license expression, nor
    description, its @id/spdxId suffix is used; and an id referenced by a
    relationship but absent from the graph entirely also falls back to its
    own suffix."""
    graph: list[dict[str, Any]] = [
        {"spdxId": "urn:x#A"},
        {
            "spdxId": "urn:x#Rel-1",
            "relationshipType": "dependsOn",
            "from": "urn:x#A",
            "to": ["urn:x#Unlisted"],
        },
    ]
    annotate_relationships(graph)
    assert graph[1]["description"] == "A dependsOn: Unlisted"


def test_annotate_relationships_uses_blank_node_id_field() -> None:
    """Elements identified by @id (blank nodes) rather than spdxId are
    still indexed by name."""
    graph: list[dict[str, Any]] = [
        {"@id": "_:CreationInfo0"},
        {
            "spdxId": "urn:x#Rel-1",
            "relationshipType": "dependsOn",
            "from": "_:CreationInfo0",
            "to": ["urn:x#B"],
        },
    ]
    annotate_relationships(graph)
    # No "#" in the blank-node id, so the id_to_name lookup and the
    # rsplit("#") fallback both resolve to the id unchanged.
    assert graph[1]["description"] == "_:CreationInfo0 dependsOn: B"


def test_annotate_relationships_skips_nodes_without_relationship_type() -> None:
    graph: list[dict[str, Any]] = [
        {"spdxId": "urn:x#A", "name": "app"},
        {"spdxId": "urn:x#B", "name": "lib", "from": "urn:x#A", "to": ["urn:x#B"]},
    ]
    annotate_relationships(graph)
    assert "description" not in graph[1]


def test_annotate_relationships_skips_when_to_is_not_a_list() -> None:
    """'to' as a bare string (not a list) leaves the node unannotated --
    the isinstance(to_ids, list) guard rejects it."""
    graph: list[dict[str, Any]] = [
        {"spdxId": "urn:x#A", "name": "app"},
        {
            "spdxId": "urn:x#Rel-1",
            "relationshipType": "dependsOn",
            "from": "urn:x#A",
            "to": "urn:x#B",
        },
    ]
    annotate_relationships(graph)
    assert "description" not in graph[1]


def test_annotate_relationships_skips_element_without_id() -> None:
    """A graph node with neither ``spdxId`` nor ``@id`` (e.g. a bare
    ``CreationInfo`` blank node) is skipped when building the id-to-name
    map, and doesn't prevent later elements' names from being resolved."""
    graph: list[dict[str, Any]] = [
        {"type": "CreationInfo", "specVersion": "3.0.1"},
        {"spdxId": "urn:x#A", "name": "app"},
        {"spdxId": "urn:x#B", "name": "lib"},
        {
            "spdxId": "urn:x#Rel-1",
            "relationshipType": "dependsOn",
            "from": "urn:x#A",
            "to": ["urn:x#B"],
        },
    ]
    annotate_relationships(graph)
    assert graph[3]["description"] == "app dependsOn: lib"


def test_annotate_relationships_skips_missing_from_or_to() -> None:
    graph: list[dict[str, Any]] = [
        {
            "spdxId": "urn:x#Rel-1",
            "relationshipType": "dependsOn",
            "from": "urn:x#A",
        },
        {
            "spdxId": "urn:x#Rel-2",
            "relationshipType": "dependsOn",
            "to": ["urn:x#B"],
        },
    ]
    annotate_relationships(graph)
    assert "description" not in graph[0]
    assert "description" not in graph[1]


def test_a_text_wrapper_is_named_as_its_text() -> None:
    """A relationship description names the text, not the opaque
    ``LicenseRef-``."""
    ref = "LicenseRef-loom-text-0123456789abcdef"
    graph: list[dict[str, Any]] = [
        {
            "spdxId": "urn:x#T",
            "type": "simplelicensing_SimpleLicensingText",
            "name": "Acme terms",
            "simplelicensing_licenseText": "Acme terms v1",
        },
        {
            "spdxId": "urn:x#W",
            "type": "simplelicensing_LicenseExpression",
            "simplelicensing_licenseExpression": ref,
            "simplelicensing_customIdToUri": [
                {"key": ref, "value": "urn:x#T"},
                {"key": "LicenseRef-other", "value": "urn:x#Missing"},
            ],
        },
        {
            "spdxId": "urn:x#E",
            "type": "simplelicensing_LicenseExpression",
            "simplelicensing_licenseExpression": "MIT",
        },
    ]
    names = build_id_to_name_map(graph)
    assert names["urn:x#W"] == "Acme terms"
    assert names["urn:x#E"] == "MIT"
