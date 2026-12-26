# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of a package's licences: one entry on the package, and none on
the licence element or the relationship.

See also: test_license_claims_made.py (which claim stands, and what changed a
value), test_license_caller_claims.py (what a library caller gives),
test_root_licences.py (which licences are declared and concluded),
test_fragments_concluded.py (a fragment that concludes another) and
tests/_licence_older_form.py (the form before the claims).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.provenance import ProvenanceConfig
from pitloom.extract import _licenseid_tool
from tests._code_records import coded
from tests._licence_older_form import in_older_form
from tests._license_graph import (
    LICENSE_TYPES,
    dependency_graph,
)
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    ROUTES,
    Sources,
    graph_of_sbom,
    main_package,
    write_project,
)
from tests.provenance_helpers import licence_claims, statement_entries

from ._licence_claims_shared import TOOL
from .embed_surfaces_shared import run_cli

# Licence files, and SBOMs in files.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_STATED = 'license = "MIT"\n'
_MIT_CLASSIFIER = "License :: OSI Approved :: MIT License"
_APACHE_CLASSIFIER = "License :: OSI Approved :: Apache Software License"
_OWN_WORDS = (
    b"ACME Software Terms\n\nYou may look at this software on Tuesdays, when the\n"
    b"office is open. You may not feed it after midnight, nor lend it to others.\n"
)

_FULL = ProvenanceConfig(format="annotation", detail="full")

_Facets = dict[str, Any]


def _stated(value: str, location: str = "project.license", **more: Any) -> _Facets:
    return {
        "asserter": "originator",
        "basis": "declared",
        "kind": "manifest",
        "location": location,
        "source": "pyproject.toml",
        "value": value,
        **more,
    }


def _file(name: str = "LICENSE", **more: Any) -> _Facets:
    return {
        "asserter": "originator",
        "basis": "declared",
        "kind": "package-file",
        "method": "matched",
        "source": name,
        "technique": "license-text",
        "tool": TOOL,
        **more,
    }


def _concluded(value: str, rule: str, **more: Any) -> _Facets:
    return {
        "asserter": "sbom-tool",
        "basis": "inferred",
        "method": "synthesized",
        "rule": rule,
        "value": value,
        **more,
    }


_RESPELT = {
    "change": ["respelled"],
    "resolution": {"1": "MIT License -> MIT (listed_name)"},
    "tool": TOOL,
    "written": "MIT License",
}
_MIT_FILE = {"LICENSE": MIT_TEXT}
_CASES: dict[str, tuple[Sources, list[_Facets]]] = {
    "stated": (Sources(_STATED), [_stated("MIT"), _concluded("MIT", "sole-statement")]),
    "file": (
        Sources(files=_MIT_FILE),
        [_file(value="MIT"), _concluded("MIT", "sole-statement")],
    ),
    "both-agree": (
        Sources(_STATED, files=_MIT_FILE),
        [_stated("MIT", agrees=[_file()]), _concluded("MIT", "statements-agree")],
    ),
    "three-agree": (
        Sources(
            _STATED,
            files={
                **_MIT_FILE,
                "CITATION.cff": b"cff-version: 1.2.0\ntitle: x\nlicense: MIT\n",
            },
        ),
        [
            _stated(
                "MIT",
                agrees=[
                    {
                        "asserter": "originator",
                        "basis": "declared",
                        "kind": "package-file",
                        "source": "CITATION.cff",
                    },
                    _file(),
                ],
            ),
            _concluded("MIT", "statements-agree"),
        ],
    ),
    "conflict": (
        Sources(_STATED, files={"LICENSE": APACHE_TEXT}),
        [_stated("MIT"), _file(value="Apache-2.0")],
    ),
    "classifiers": (
        Sources(f'classifiers = ["{_MIT_CLASSIFIER}", "{_APACHE_CLASSIFIER}"]\n'),
        [
            _stated("Apache Software License", "project.classifiers"),
            _stated("MIT", "project.classifiers", **_RESPELT),
        ],
    ),
    # One file states the member of a family another names: both are claims.
    "family": (
        Sources(
            'license = {text = "BSD License"}\n', files={"LICENSE": b"BSD-3-Clause\n"}
        ),
        [
            _stated("BSD License", "project.license.text"),
            {
                "asserter": "originator",
                "basis": "declared",
                "kind": "package-file",
                "source": "LICENSE",
                "value": "BSD-3-Clause",
            },
            _concluded("BSD-3-Clause", "narrowed"),
        ],
    ),
}


def _no_other_entry(graph: list[dict[str, Any]]) -> None:
    """No licence element and no relationship of *graph* holds a licence
    entry, and no entry of today's form is on any element."""
    kinds = {e["spdxId"]: e["type"] for e in graph if "spdxId" in e}
    holders = set()
    for element in graph:
        if element["type"] == "Annotation" and element["statement"].startswith("{"):
            statement = json.loads(element["statement"])
            assert "license" not in statement.get("legacy", {})
            assert "license_concluded" not in statement_entries(statement)
            if "license" in statement_entries(statement):
                holders.add(kinds[element["subject"]])
        elif element["type"] in (*LICENSE_TYPES, "Relationship"):
            assert "comment" not in element
    assert holders == {"software_Package"}


@pytest.mark.parametrize("detail", ["minimal", "full"])
@pytest.mark.parametrize("case", _CASES)
def test_the_licences_of_a_project_are_claims_on_the_package(
    case: str, detail: str, tmp_path: Path
) -> None:
    sources, expected = _CASES[case]
    config = ProvenanceConfig(format="both", detail=detail)
    root = write_project(tmp_path / "p", sources)
    graph = graph_of_sbom(generate_project_sbom(root, offline=True, provenance=config))
    assert licence_claims(graph, main_package(graph)) == expected
    _no_other_entry(graph)


@pytest.mark.parametrize("route", ROUTES)
def test_the_claims_are_on_every_route(route: str, tmp_path: Path) -> None:
    """The file that agrees is in the ``agrees`` of the stated licence, by
    the route's own name for the metadata."""
    sources = Sources(_STATED, "License-Expression: MIT\n", _MIT_FILE)
    graph = ROUTES[route](tmp_path, sources)
    declared, concluded = licence_claims(graph, main_package(graph))
    assert (declared["value"], declared["asserter"]) == ("MIT", "originator")
    assert "method" not in declared
    matched = [one for one in declared["agrees"] if one.get("method") == "matched"]
    assert [one["tool"] for one in matched] == [TOOL]
    assert concluded == _concluded("MIT", "statements-agree")
    _no_other_entry(graph)


def test_the_command_writes_the_same_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sources, expected = _CASES["both-agree"]
    out = tmp_path / "out.json"
    root = write_project(tmp_path / "p", sources)
    run_cli(["project", str(root), "--offline", "-o", str(out)], monkeypatch)
    graph = graph_of_sbom(out.read_text(encoding="utf-8"))
    assert licence_claims(graph, main_package(graph)) == expected


def test_a_plain_statement_is_left_out_of_minimal_when_nothing_is_concluded(
    tmp_path: Path,
) -> None:
    """As any plain claim of a manifest."""
    root = write_project(tmp_path / "p", Sources('license = {text = "Dual"}\n'))
    found = {}
    for detail in ("minimal", "full"):
        config = ProvenanceConfig(format="annotation", detail=detail)
        graph = graph_of_sbom(
            generate_project_sbom(root, offline=True, provenance=config)
        )
        found[detail] = [c["value"] for c in licence_claims(graph, main_package(graph))]
    assert found == {"minimal": [], "full": ["Dual"]}


@pytest.mark.parametrize(
    ("table", "files", "named"),
    [
        ("", {"LICENSE": _OWN_WORDS}, False),
        ('license = {text = "Proprietary"}\n', {}, True),
    ],
    ids=["own-words", "short-text"],
)
def test_a_text_is_its_words_or_the_ref_of_its_element(
    table: str, files: dict[str, bytes], named: bool, tmp_path: Path
) -> None:
    root = write_project(tmp_path / "p", Sources(table, files=files))
    graph = graph_of_sbom(generate_project_sbom(root, offline=True, provenance=_FULL))
    (text,) = [e for e in graph if e["type"] == "simplelicensing_SimpleLicensingText"]
    (expression,) = [
        e for e in graph if e["type"] == "simplelicensing_LicenseExpression"
    ]
    value = licence_claims(graph, main_package(graph))[0]["value"]
    if named:
        assert value == text["name"] == text["simplelicensing_licenseText"]
    else:
        assert value == expression["simplelicensing_licenseExpression"]
        assert value.startswith("LicenseRef-loom-text-")


def test_two_packages_of_one_licence_have_each_their_own_claims() -> None:
    """The element is one per document, and holds no source of either."""
    graph = dependency_graph({"License-Expression": "MIT"})
    (element,) = [e for e in graph if e["type"] in LICENSE_TYPES]
    assert element["simplelicensing_licenseExpression"] == "MIT"
    packages = [e["spdxId"] for e in graph if e["type"] == "software_Package"]
    (claims,) = filter(None, (licence_claims(graph, one) for one in packages))
    assert [(c["value"], c.get("package")) for c in claims] == [
        ("MIT", "dep"),
        ("MIT", None),
    ]
    _no_other_entry(graph)


def _sbom(tmp: Path, name: str, table: str = _STATED) -> Path:
    root = write_project(tmp / name / "demo", Sources(table))
    out = tmp / f"{name}.json"
    generate_project_sbom(root, output_path=out, offline=True, provenance=_FULL)
    return out


def _licence_statements(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The licence fields of each ``fields`` statement of *graph*."""
    found = []
    for element in graph:
        if element["type"] == "Annotation" and element["statement"].startswith("{"):
            entries = statement_entries(json.loads(element["statement"]))
            held = {k: v for k, v in entries.items() if k.startswith("license")}
            if held:
                found.append(held)
    return sorted(found, key=json.dumps)


@pytest.mark.parametrize("older", [None, "a", "b"], ids=["claims", "first", "second"])
def test_a_merge_keeps_the_claims_of_both_and_rewrites_neither(
    older: str | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two SBOMs whose packages share ``MIT``; one of them, or neither, is
    in the form before the claims."""
    folder = tmp_path / "in"
    folder.mkdir()
    tables = {"a": _STATED, "b": _STATED + 'dependencies = ["idna"]\n'}
    before = []
    for name, table in tables.items():
        sbom = _sbom(tmp_path, name, table)
        if name == older:
            in_older_form(sbom)
        text = sbom.read_text(encoding="utf-8")
        before += _licence_statements(graph_of_sbom(text))
        (folder / f"{name}.json").write_text(text, encoding="utf-8")
    assert len({json.dumps(one) for one in before}) >= (1 if older is None else 2)
    out = tmp_path / "merged.json"
    run_cli(["merge", str(folder), "-o", str(out)], monkeypatch)
    merged = _licence_statements(graph_of_sbom(out.read_text(encoding="utf-8")))
    assert {json.dumps(one) for one in merged} == {json.dumps(one) for one in before}


_LFS_POINTER = (
    b"version https://git-lfs.github.com/spec/v1\noid sha256:"
    + b"a" * 64
    + b"\nsize 1070\n"
)


@pytest.mark.parametrize(
    ("table", "files"),
    [
        ('license = {file = "LICENSE"}\n', {"LICENSE": _LFS_POINTER}),
        ('license = {text = "  "}\n', {}),
    ],
    ids=["lfs-pointer", "blank"],
)
def test_a_package_with_no_licence_element_has_no_licence_entry(
    table: str, files: dict[str, bytes], tmp_path: Path
) -> None:
    root = write_project(tmp_path / "p", Sources(table, files=files))
    graph = graph_of_sbom(generate_project_sbom(root, offline=True, provenance=_FULL))
    assert not [e for e in graph if e["type"] in LICENSE_TYPES]
    assert _licence_statements(graph) == []


@pytest.mark.parametrize("table", ["", _STATED], ids=["own", "agrees"])
def test_a_match_by_a_licenseid_of_no_version_is_said_once(
    table: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The claim still names the tool."""
    monkeypatch.setattr(_licenseid_tool, "installed_version", lambda _name: None)
    root = write_project(tmp_path / "p", Sources(table, files=_MIT_FILE))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        sboms = [generate_project_sbom(root, offline=True) for _ in range(2)]
    said = [m for code, m in coded(caplog) if code == "tool-version-unreadable"]
    assert said == [
        "licenseid version could not be read; provenance names the tool without it"
    ]
    graph = graph_of_sbom(sboms[1])
    claim = licence_claims(graph, main_package(graph))[0]
    assert (claim["agrees"][0] if table else claim)["tool"] == "licenseid"
