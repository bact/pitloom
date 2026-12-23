# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for phantom-dependency packages and relationships in build()."""

from __future__ import annotations

import dataclasses
import json

import pytest

from pitloom.assemble.spdx3.document import (
    build,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.phantom_dependency import PhantomDependency
from pitloom.core.project import ProjectFile, ProjectMetadata
from pitloom.extract.binary import find_phantom_dependencies


@pytest.mark.parametrize(
    ("path", "edge"),
    [
        (
            "pkg.libs/libfoo.so",
            ("LifecycleScopedRelationship", "dependsOn", "runtime"),
        ),
        ("pkg/libfoo.so", ("Relationship", "contains", None)),
    ],
    ids=["vendoring-directory", "suffix-alone"],
)
def test_phantom_dependency_creates_package_and_relationship(
    path: str, edge: tuple[str, str, str | None]
) -> None:
    """A bundled library is a software_Package (name/version), with one
    edge from the main package: a runtime-scoped ``dependsOn`` when a
    vendoring tool's directory holds it, ``contains`` when its suffix alone
    tells it (ruled 2026-12-23)."""
    file = ProjectFile(
        physical_path=path, distribution_path=path, digest_sha256="c" * 64
    )
    found = find_phantom_dependencies([file])[0]
    doc = DocumentModel(
        project=ProjectMetadata(name="main-project", version="1.0.0", files=[file]),
        creation_metadata=CreationMetadata(),
        phantom_dependencies=[dataclasses.replace(found, version="1.2.3")],
    )

    exporter = build(doc)
    graph = json.loads(exporter.to_json())["@graph"]

    packages = [e for e in graph if e.get("type") == "software_Package"]
    phantom_pkg = next(p for p in packages if p["name"] == "libfoo")
    assert phantom_pkg["software_packageVersion"] == "1.2.3"

    main_package = next(p for p in packages if p["name"] == "main-project")
    relationships = [e for e in graph if e.get("relationshipType")]
    to_library = [
        (r["type"], r["relationshipType"], r.get("scope"))
        for r in relationships
        if r["from"] == main_package["spdxId"] and phantom_pkg["spdxId"] in r["to"]
    ]
    assert to_library == [edge]
    # Its file is contained by the library in both cases.
    (file_id,) = [
        e["spdxId"]
        for e in graph
        if e.get("type") == "software_File" and e["name"] == path
    ]
    assert [
        r["relationshipType"]
        for r in relationships
        if r["from"] == phantom_pkg["spdxId"] and file_id in r["to"]
    ] == ["contains"]

    # Same policy as regular dependencies (add_dependencies): NOASSERTION
    # copyright, no licence claim, and the bundled binary's own hash --
    # already computed locally -- as its integrity hash.
    assert phantom_pkg["software_copyrightText"] == "NOASSERTION"
    assert phantom_pkg["verifiedUsing"] == [
        {"type": "Hash", "algorithm": "sha256", "hashValue": "c" * 64}
    ]
    assert not [
        r
        for r in relationships
        if r["relationshipType"] in ("hasDeclaredLicense", "hasConcludedLicense")
        and r["from"] == phantom_pkg["spdxId"]
    ]


def test_phantom_dependency_without_version_has_none() -> None:
    """A phantom dependency with no inferred version gets no version (an
    earlier release wrote 'unknown')."""
    project = ProjectMetadata(name="main-project", version="1.0.0")
    doc = DocumentModel(
        project=project,
        creation_metadata=CreationMetadata(),
        phantom_dependencies=[
            PhantomDependency(
                name="libbar",
                file_path="pkg.libs/libbar.so",
                digest_sha256="d" * 64,
                version=None,
            )
        ],
    )

    exporter = build(doc)
    graph = json.loads(exporter.to_json())["@graph"]

    packages = [e for e in graph if e.get("type") == "software_Package"]
    phantom_pkg = next(p for p in packages if p["name"] == "libbar")
    assert "software_packageVersion" not in phantom_pkg


def test_phantom_dependency_links_to_matching_file() -> None:
    """When a phantom dependency's file_path matches a registered project
    file, a 'contains' Relationship links the phantom package to that file."""
    files = [
        ProjectFile(
            physical_path="src/pkg.libs/libfoo.so",
            distribution_path="pkg.libs/libfoo.so",
            digest_sha256="c" * 64,
        ),
    ]
    project = ProjectMetadata(name="main-project", version="1.0.0", files=files)
    doc = DocumentModel(
        project=project,
        creation_metadata=CreationMetadata(),
        phantom_dependencies=[
            PhantomDependency(
                name="libfoo",
                file_path="pkg.libs/libfoo.so",
                digest_sha256="c" * 64,
                version=None,
            )
        ],
    )

    exporter = build(doc)
    graph = json.loads(exporter.to_json())["@graph"]

    packages = [e for e in graph if e.get("type") == "software_Package"]
    phantom_pkg = next(p for p in packages if p["name"] == "libfoo")
    files_elems = [e for e in graph if e.get("type") == "software_File"]
    file_elem = next(f for f in files_elems if f["name"] == "pkg.libs/libfoo.so")

    relationships = [e for e in graph if e.get("type") == "Relationship"]
    contains = [
        r
        for r in relationships
        if r["relationshipType"] == "contains"
        and r["from"] == phantom_pkg["spdxId"]
        and file_elem["spdxId"] in r["to"]
    ]
    assert len(contains) == 1


def test_phantom_dependency_no_matching_file_no_link() -> None:
    """When a phantom dependency's file_path has no matching registered
    project file, no 'contains' relationship is created and building does
    not crash."""
    project = ProjectMetadata(name="main-project", version="1.0.0")
    doc = DocumentModel(
        project=project,
        creation_metadata=CreationMetadata(),
        phantom_dependencies=[
            PhantomDependency(
                name="libfoo",
                file_path="pkg.libs/libfoo.so",
                digest_sha256="c" * 64,
                version=None,
            )
        ],
    )

    exporter = build(doc)
    graph = json.loads(exporter.to_json())["@graph"]

    packages = [e for e in graph if e.get("type") == "software_Package"]
    phantom_pkg = next(p for p in packages if p["name"] == "libfoo")

    relationships = [e for e in graph if e.get("type") == "Relationship"]
    contains_from_phantom = [
        r
        for r in relationships
        if r["relationshipType"] == "contains" and r["from"] == phantom_pkg["spdxId"]
    ]
    assert contains_from_phantom == []
