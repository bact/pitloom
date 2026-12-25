# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SBOM of a package that states only a family of licences (``BSD
License``) and whose licence file is one of them: the member is concluded and
no conflict is recorded. A note of the family given with a licence is on
the package's relationship.

See also: tests/extract/test_license_family.py (the rule) and
test_license_sdist_parity.py (the routes); test_dependency_licences.py (a
dependency).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3.deps_license import add_license_relationships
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
    project_graph,
    root_licences,
)
from tests.assemble.test_license_sdist_parity import _SURFACES
from tests.provenance_helpers import licence_claims

from .conftest import (
    _make_ci,
    _make_dummy_wheel,
)

pytestmark = pytest.mark.platform

_DECLARED = "hasDeclaredLicense"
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
    """The candidates' values of each conflict record, sorted."""
    records = [json.loads(e["statement"]) for e in graph if e["type"] == "Annotation"]
    return [
        sorted(c["value"] for c in record["candidate"] if c["asserter"] != "sbom-tool")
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


@pytest.mark.parametrize("detail", ["minimal", "full"])
@pytest.mark.parametrize("before", [None, "BSD-3-Clause"], ids=["made", "reused"])
def test_a_note_given_with_a_licence_is_the_packages(
    before: str | None, detail: str
) -> None:
    """The licence element is one per document: only this package's
    relationship says its licence was narrowed, whichever package made it,
    at every detail level."""
    doc_uuid = compute_doc_uuid("note", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter, ci = Spdx3JsonExporter(), _make_ci()
    exporter.add_creation_info(ci)
    doc = (ci, "note", doc_uuid)
    config = ProvenanceConfig(detail=detail)
    if before is not None:
        other = f"{_PACKAGE}0"
        add_license_relationships(before, other, _STATED, doc, exporter, config, None)
    stated = "Source: PKG-INFO | Narrowed-From: BSD License"
    add_license_relationships(
        "BSD-3-Clause", _PACKAGE, stated, doc, exporter, config, None
    )
    assert _noted(graph_of(exporter)) == [(_DECLARED, "BSD License")]


@pytest.mark.parametrize("name", [None, "MIT"], ids=["alone", "beside-declared"])
def test_a_note_a_caller_gives_its_conclusion_is_the_packages(
    name: str | None,
) -> None:
    """In the claim of the caller, beside no relationship's."""
    entry = "Source: LICENSE | Narrowed-From: BSD License"
    graph = _root(name, "BSD-3-Clause", license_concluded=entry)
    assert [where for where, _ in _noted(graph)] == ["software_Package"]
    package = next(e["spdxId"] for e in graph if e["type"] == "software_Package")
    claim = licence_claims(graph, package)[-1]
    assert (claim["value"], claim["asserter"], claim["note"]) == (
        "BSD-3-Clause",
        "sbom-author",
        entry,
    )


def test_the_note_is_not_on_an_unrelated_conclusion() -> None:
    """A conclusion with no entry of its own takes no note from the declared
    licence's, and a relationship holds none."""
    entry = "Source: setup.py | Field: license | Narrowed-From: BSD License"
    graph = _root("BSD-3-Clause", "MIT", license=entry)
    assert [kind for kind, _ in _noted(graph)] == ["software_Package"]
    package = next(e["spdxId"] for e in graph if e["type"] == "software_Package")
    noted = {c["value"]: "note" in c for c in licence_claims(graph, package)}
    assert noted == {"BSD-3-Clause": True, "MIT": False}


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
    assert _conflicts(graph) == [["BSD-2-Clause", "BSD-3-Clause"]]


@pytest.mark.parametrize(
    ("given", "note"),
    [
        (
            "Source: LICENSE | Method: licenseid_detection",
            "Source: LICENSE | Method: licenseid_detection",
        ),
        (None, None),
        (
            ClaimEntry.of((invocation_claim("license_concluded", "x"),)),
            None,
        ),
    ],
    ids=["detected", "no-source", "caller"],
)
def test_the_main_packages_conclusion_is_the_callers_claim(
    given: str | None, note: str | None
) -> None:
    """A caller's ``license_concluded`` against the stated licence is the
    SBOM author's, whatever provenance it comes with: words not in the claim
    form are its note, and prove no detection of Pitloom's."""
    entries = {} if given is None else {"license_concluded": given}
    graph = _root("MIT", "Apache-2.0", **entries)
    (record,) = [
        json.loads(e["statement"])
        for e in graph
        if '"kind":"conflict"' in e.get("statement", "")
    ]
    found = {c["value"]: c for c in record["candidate"]}
    assert set(found) == {"MIT", "Apache-2.0"}
    said = found["Apache-2.0"]
    assert (said["asserter"], said["slot"]) == ("sbom-author", "license_concluded")
    assert said.get("note") == note


def _read(root: Path) -> ProjectMetadata:
    return read_project(root, read_config=False)[0]
