# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SBOM of a package that states only a family of licences (``BSD
License``) and whose licence file is one of them: the member is concluded and
no conflict is recorded. For a dependency, the relationship to the member
also says which value named only the family.

See also: tests/extract/test_license_family.py (the rule) and
test_license_sdist_parity.py (the routes).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import _deps_license_files, deps_installed
from pitloom.assemble.spdx3.deps import _enrich_from_installed
from pitloom.assemble.spdx3.deps_license import build_license_elements
from pitloom.assemble.spdx3.provenance import (
    DEPLOYED_PACKAGE_SOURCE,
    INSTALLED_DEPENDENCY_SOURCE,
)
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.invocation import invocation_claim
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.embed import embed_wheel_sbom
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract.project import read_project
from tests._license_graph import (
    graph_of,
    license_targets,
    project_graph,
    root_licences,
)
from tests.assemble.test_license_sdist_parity import _SURFACES

from .conftest import (
    _FakeDistribution,
    _FakeMetadata,
    _FakePackagePath,
    _make_ci,
    _make_dummy_wheel,
)

pytestmark = pytest.mark.platform

_DECLARED = "hasDeclaredLicense"
_CONCLUDED = "hasConcludedLicense"
_FAMILY = 'license = {text = "BSD License"}\n'
_HEADER = "License: BSD License\n"
_CLASSIFIER = "License :: OSI Approved :: BSD License"
_PACKAGE = "https://example.com/Package-1"
_STATED = "Source: pyproject.toml | Field: project.license"


def _noted(graph: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """``(relationship type or element type, family)`` of each element
    whose comment holds a ``Narrowed-From``."""
    return [
        (e.get("relationshipType", e["type"]), e["comment"].split("Narrowed-From: ")[1])
        for e in graph
        if "Narrowed-From: " in e.get("comment", "")
    ]


def _conflicts(graph: list[dict[str, Any]]) -> list[list[str]]:
    """The candidates' values of each conflict record."""
    records = [json.loads(e["statement"]) for e in graph if e["type"] == "Annotation"]
    return [
        [c["value"] for c in record["candidates"]]
        for record in records
        if record["kind"] == "conflict"
    ]


@pytest.mark.parametrize("surface", sorted(_SURFACES))
@pytest.mark.parametrize(
    "case",
    [
        ("BSD-3-Clause", ["BSD-3-Clause"], "narrowed", []),
        ("MIT", [], None, [["BSD License", "MIT"]]),
    ],
    ids=["member", "outside"],
)
def test_a_projects_file_narrows_its_family_on_every_route(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    surface: str,
    case: tuple[str, list[str], str | None, list[list[str]]],
) -> None:
    file, concluded, rule, conflicts = case
    monkeypatch.chdir(tmp_path)
    variant = (_FAMILY, _HEADER, {"LICENSE": f"{file}\n".encode()})
    graph = _SURFACES[surface](tmp_path, variant, monkeypatch)
    assert root_licences(graph) == (["BSD License", file], concluded, rule)
    assert _noted(graph) == []
    assert _conflicts(graph) == conflicts


def test_a_wheels_family_is_narrowed_by_the_project_directory(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        f'[project]\nname = "demo_pkg"\nversion = "1.0.0"\n{_FAMILY}', encoding="utf-8"
    )
    (project / "LICENSE").write_text("BSD-3-Clause\n", encoding="utf-8")
    wheel = _make_dummy_wheel(tmp_path / "dist", license_expression="BSD License")
    _, _, sbom_json, _, _ = embed_wheel_sbom(wheel, project_dir=project)
    graph = json.loads(sbom_json)["@graph"]
    assert root_licences(graph) == (
        ["BSD License", "BSD-3-Clause"],
        ["BSD-3-Clause"],
        "narrowed",
    )
    assert _noted(graph) == []
    assert _conflicts(graph) == []


# pylint: disable-next=too-many-arguments
def _two(
    first: str,
    second: str | None,
    *,
    stated: str = _STATED,
    entry: str = "Source: LICENSE",
    config: ProvenanceConfig | None = None,
    before: str | None = None,
) -> list[dict[str, Any]]:
    """The graph of one dependency declaring the licences *first* and
    *second*; *before*: a licence another package declared earlier."""
    doc_uuid = compute_doc_uuid("two", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    exporter.add_creation_info(ci)
    doc = (ci, "two", doc_uuid, exporter)
    relationships: list[spdx3.Relationship | None] = []
    if before is not None:
        relationships += build_license_elements(before, f"{_PACKAGE}0", _STATED, *doc)
    relationships += build_license_elements(
        first,
        _PACKAGE,
        stated,
        *doc,
        other_declared_id=second,
        other_declared_provenance=entry,
        provenance_config=config,
    )
    for relationship in relationships:
        if relationship is not None:
            exporter.add_relationship(relationship)
    return graph_of(exporter)


def _root(name: str | None, concluded: str, **entries: str) -> list[dict[str, Any]]:
    """The graph of a project stating *name* whose caller concludes
    *concluded*; *entries*: its provenance."""
    return project_graph(
        ProjectMetadata(
            name="demo",
            license_name=name,
            license_concluded=concluded,
            provenance={"license": _STATED, **entries},
        )
    )


def _links(graph: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """``(relationship type, licence)`` of each licence relationship."""
    kinds = [
        e["relationshipType"]
        for e in graph
        if e.get("relationshipType") in (_DECLARED, _CONCLUDED)
    ]
    return sorted(zip(kinds, license_targets(graph), strict=True))


@pytest.mark.parametrize(
    ("first", "second"),
    [("BSD License", "BSD-3-Clause"), ("BSD-3-Clause", "BSD License")],
    ids=["family-first", "member-first"],
)
def test_the_relationship_to_the_member_holds_the_note(first: str, second: str) -> None:
    graph = _two(first, second)
    assert _links(graph) == [
        (_CONCLUDED, "BSD-3-Clause"),
        (_DECLARED, "BSD License"),
        (_DECLARED, "BSD-3-Clause"),
    ]
    assert _noted(graph) == [(_CONCLUDED, "BSD License")]
    assert _conflicts(graph) == []


@pytest.mark.parametrize(
    ("name", "concluded"),
    [
        ("BSD License", "BSD-3-Clause"),
        # A caller's conclusion that says less than the stated licence.
        ("BSD-3-Clause", "BSD License"),
    ],
    ids=["member", "family"],
)
def test_a_callers_conclusion_is_no_conflict(name: str, concluded: str) -> None:
    """A library caller's ``license_concluded`` stands beside a licence of
    its family, with no note and no conclusion of Pitloom's."""
    graph = _root(name, concluded)
    assert root_licences(graph) == ([name], [concluded], None)
    assert (_conflicts(graph), _noted(graph)) == ([], [])


@pytest.mark.parametrize(
    "second",
    [
        "MIT",
        "NONE",
        "LicenseRef-x",
        "BSD-3-Clause OR MIT",  # LicenseID cannot tell
    ],
)
def test_what_is_no_member_stays_a_conflict(second: str) -> None:
    graph = _two("BSD License", second)
    assert _conflicts(graph) == [["BSD License", second]]
    assert _noted(graph) == []
    assert _links(graph) == sorted([(_DECLARED, "BSD License"), (_DECLARED, second)])


@pytest.mark.parametrize(
    ("concluded", "conflicts"),
    [
        ("MIT", [["BSD License", "MIT"]]),
        ("NONE", [["BSD License", "NONE"]]),
        # nothing tells how a family stands to these
        ("LicenseRef-x", []),
        ("BSD-3-Clause OR MIT", []),
    ],
    ids=["outside", "none", "ref", "several"],
)
def test_a_callers_conclusion_outside_the_stated_family(
    concluded: str, conflicts: list[list[str]]
) -> None:
    graph = _root("BSD License", concluded)
    assert root_licences(graph) == (["BSD License"], [concluded], None)
    assert _conflicts(graph) == conflicts


def test_two_spellings_of_a_family_are_no_conflict() -> None:
    graph = _two("BSD License", _CLASSIFIER)
    assert (_conflicts(graph), _noted(graph)) == ([], [])


@pytest.mark.parametrize("before", [None, "BSD-3-Clause"], ids=["made", "reused"])
def test_the_shared_element_never_holds_the_note(before: str | None) -> None:
    """The licence element is one per document: only this package's
    relationship says its licence was narrowed."""
    graph = _two("BSD License", "BSD-3-Clause", before=before)
    assert _noted(graph) == [(_CONCLUDED, "BSD License")]


@pytest.mark.parametrize("before", [None, "BSD-3-Clause"], ids=["made", "reused"])
@pytest.mark.parametrize("second", [None, "BSD-3-Clause", "MIT"])
def test_a_note_of_two_metadata_sources_is_the_packages(
    before: str | None, second: str | None
) -> None:
    """The note settled between two sources of the declared licence leaves
    the shared element, whichever package made it, for the relationship."""
    stated = "Source: PKG-INFO | Narrowed-From: BSD License"
    graph = _two("BSD-3-Clause", second, stated=stated, before=before)
    assert _noted(graph) == [(_DECLARED, "BSD License")]


@pytest.mark.parametrize("detail", ["minimal", "full"])
def test_every_detail_level_keeps_the_note(detail: str) -> None:
    config = ProvenanceConfig(detail=detail)
    entry = "Source: pyproject.toml | Field: project.license"
    graph = _two("BSD License", "BSD-3-Clause", entry=entry, config=config)
    assert _noted(graph) == [(_CONCLUDED, "BSD License")]


@pytest.mark.parametrize("name", [None, "MIT"], ids=["alone", "beside-declared"])
def test_a_note_a_caller_gives_its_conclusion_is_the_packages(
    name: str | None,
) -> None:
    entry = "Source: LICENSE | Narrowed-From: BSD License"
    graph = _root(name, "BSD-3-Clause", license_concluded=entry)
    # the package's own comment lists the caller's entry too
    assert sorted(_noted(graph)) == [
        (_CONCLUDED, "BSD License"),
        ("software_Package", "BSD License"),
    ]


def test_the_note_is_not_on_an_unrelated_conclusion() -> None:
    """A conclusion with no entry of its own takes no note from the declared
    licence's."""
    entry = "Source: setup.py | Field: license | Narrowed-From: BSD License"
    graph = _root("BSD-3-Clause", "MIT", license=entry)
    noted = [kind for kind, _ in _noted(graph)]
    assert noted.count(_DECLARED) == 1
    assert _CONCLUDED not in noted


@pytest.mark.parametrize(
    "source", [INSTALLED_DEPENDENCY_SOURCE, DEPLOYED_PACKAGE_SOURCE]
)
@pytest.mark.parametrize("file", ["BSD-3-Clause", "MIT"])
def test_a_dependencys_file_narrows_its_classifier(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str, file: str
) -> None:
    """An installed dependency, on the project and the environment route:
    the member is concluded beside the two declared licences."""
    path = _FakePackagePath(tmp_path, "dep-1.0.dist-info/LICENSE", f"{file}\n")
    dist = _FakeDistribution(tmp_path, [path])
    meta = _FakeMetadata({"Version": "1.0"}, classifiers=[_CLASSIFIER])
    monkeypatch.setattr(deps_installed, "get_pkg_metadata", lambda name: meta)
    monkeypatch.setattr(_deps_license_files, "get_pkg_distribution", lambda name: dist)
    doc_uuid = compute_doc_uuid("demo", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter, ci = Spdx3JsonExporter(), _make_ci()
    exporter.add_creation_info(ci)
    dep = spdx3.software_Package(spdxId=_PACKAGE, name="dep", creationInfo=ci)
    exporter.add_package(dep)
    _enrich_from_installed(
        "dep", dep, ci, "demo", doc_uuid, exporter, installed_source=source
    )
    graph = graph_of(exporter)
    declared = [(_DECLARED, "BSD License"), (_DECLARED, file)]
    if file == "MIT":
        assert _links(graph) == declared
        assert _conflicts(graph) == [["BSD License", "MIT"]]
    else:
        assert _links(graph) == [(_CONCLUDED, file), *declared]
        assert (_conflicts(graph), _noted(graph)) == (
            [],
            [(_CONCLUDED, "BSD License")],
        )


def test_a_member_of_other_metadata_meets_the_file_as_any_licence(
    tmp_path: Path,
) -> None:
    """The classifier names the family, the installed metadata a member and
    the licence file another member: the two members conflict."""
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname = "demo"\nversion = "1.0.0"\n'
        f'classifiers = ["{_CLASSIFIER}"]\n',
        encoding="utf-8",
    )
    (tmp_path / "LICENSE").write_text("BSD-2-Clause\n", encoding="utf-8")
    (tmp_path / "demo.egg-info").mkdir()
    (tmp_path / "demo.egg-info" / "PKG-INFO").write_text(
        "Metadata-Version: 2.4\nName: demo\nVersion: 1.0.0\n"
        "License-Expression: BSD-3-Clause\n",
        encoding="utf-8",
    )
    metadata = _read(tmp_path)
    assert not conflict_candidates(metadata.field_conflicts.get("license", ()))
    graph = project_graph(metadata)
    assert root_licences(graph) == (["BSD-3-Clause", "BSD-2-Clause"], [], None)
    assert _conflicts(graph) == [["BSD-3-Clause", "BSD-2-Clause"]]


@pytest.mark.parametrize(
    ("given", "role"),
    [
        ("Source: LICENSE | Method: licenseid_detection", "detected"),
        (None, "sbomAuthorSupplied"),
        (
            ClaimEntry.of((invocation_claim("license_concluded", "x"),)),
            "sbomAuthorSupplied",
        ),
    ],
    ids=["detected", "no-source", "caller"],
)
def test_the_main_packages_conclusion_takes_its_own_claims_role(
    given: str | None, role: str
) -> None:
    """A caller's ``license_concluded`` against the stated licence: its role
    is its claim's (``sbom-author`` with no provenance), and ``detected``
    for a provenance not in the claim form."""
    entries = {} if given is None else {"license_concluded": given}
    graph = _root("MIT", "Apache-2.0", **entries)
    (record,) = [
        json.loads(e["statement"])
        for e in graph
        if '"kind":"conflict"' in e.get("statement", "")
    ]
    found = [(c["value"], c["role"]) for c in record["candidates"]]
    assert found == [("MIT", "declared"), ("Apache-2.0", role)]


def _read(root: Path) -> ProjectMetadata:
    return read_project(root, read_config=False)[0]
