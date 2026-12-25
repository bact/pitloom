# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of a package's licences: one entry on the package, and none on
the licence element or the relationship.

See also: test_root_licences.py (which licences are declared and concluded),
test_fragments_concluded.py (a fragment that concludes another) and
tests/_licence_older_form.py (the form before the claims).
"""

from __future__ import annotations

import json
import logging
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest

from pitloom.__about__ import __version__
from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._license_package_claims import with_licence_claims
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.extract import _licenseid_tool
from pitloom.extract._license_root import RootLicence, RootLicences
from pitloom.messages import CodedValueError
from tests._code_records import coded
from tests._licence_older_form import in_older_form
from tests._license_graph import LICENSE_TYPES, dependency_graph, project_graph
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

from .embed_surfaces_shared import run_cli

# Licence files, and SBOMs in files.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_TOOL = f"licenseid {version('licenseid')}"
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
        "tool": _TOOL,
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
    "resolution": ["MIT License -> MIT (listed_name)"],
    "tool": _TOOL,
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
    assert [one["tool"] for one in matched] == [_TOOL]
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


@pytest.mark.parametrize(
    ("given", "asserter", "note"),
    [
        ({}, "sbom-author", None),
        ({"license": "Source: a wiki"}, "sbom-author", "Source: a wiki"),
        (
            {"license": claims_entry(caller_claim("license", "told"))},
            "sbom-author",
            "told",
        ),
    ],
    ids=["none", "words", "claim"],
)
def test_a_library_callers_licence_is_the_callers_claim(
    given: dict[str, str], asserter: str, note: str | None
) -> None:
    metadata = ProjectMetadata(name="demo", license_name="MIT", provenance=given)
    graph = project_graph(metadata)
    declared = licence_claims(graph, main_package(graph))[0]
    assert (declared["value"], declared["asserter"]) == ("MIT", asserter)
    assert (declared["kind"], declared.get("note")) == ("caller", note)


_UNSOUND = {
    "asserter-basis-pair": cm.Claim(
        field="license",
        source=cm.SourceRef(label="a", kind=cm.KIND_MANIFEST),
        asserter=cm.AI_AGENT,
        basis=cm.DECLARED,
    ),
    "source-missing": cm.Claim(
        field="license", asserter=cm.ORIGINATOR, basis=cm.DECLARED
    ),
}


@pytest.mark.handed_in_bad_data
@pytest.mark.parametrize("rule", _UNSOUND)
def test_a_library_callers_claim_that_breaks_a_rule_is_refused(rule: str) -> None:
    entry = ClaimEntry.of((_UNSOUND[rule],))
    metadata = ProjectMetadata(
        name="demo", license_name="MIT", provenance={"license": entry}
    )
    with pytest.raises(CodedValueError, match=rf"license: .*\({rule}\)") as raised:
        project_graph(metadata)
    assert raised.value.pitloom_code == "claim-invalid/entry"


def _licence(value: str, *claims: cm.Claim) -> RootLicence:
    return RootLicence(value, claims_entry(*claims))


def _claim(source: str, location: str | None = None, **more: Any) -> cm.Claim:
    ref = cm.SourceRef(label=source, kind=cm.KIND_MANIFEST, location=location)
    return cm.Claim(
        field=cm.LICENSE_FIELD,
        source=ref,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        **more,
    )


def _entry(*licences: RootLicence) -> tuple[cm.Claim, ...]:
    entry = with_licence_claims({}, RootLicences(licences))["license"]
    assert isinstance(entry, ClaimEntry)
    return entry.claims


_MATCHED = {
    "method": cm.MATCHED,
    "technique": cm.TECHNIQUE_LICENSE_TEXT,
    "tool": _TOOL,
}


def test_the_statement_stands_before_a_match_and_two_keys_are_one_source() -> None:
    matched = _licence("MIT", _claim("LICENSE", **_MATCHED))
    stated = _licence("MIT", _claim("pyproject.toml", "project.license"))
    listed = _licence("MIT", _claim("pyproject.toml", "project.classifiers"))
    (claim,) = _entry(matched, stated, listed)
    assert claim.source is not None and claim.source.location == "project.license"
    assert [one.source for one in claim.agrees] == ["LICENSE"]


def test_a_statement_read_by_a_parser_stands_before_a_later_file() -> None:
    """``setup.py`` is parsed: its claim has a method, and is no match."""
    parsed = {"method": cm.PARSED, "technique": "call-keyword"}
    script = _licence("MIT", _claim("setup.py", "license", **parsed))
    cited = _licence("MIT", _claim("CITATION.cff", "license"))
    (claim,) = _entry(script, cited)
    assert claim.source is not None and claim.source.label == "setup.py"
    assert [one.source for one in claim.agrees] == ["CITATION.cff"]


def test_a_claim_with_no_source_is_listed_by_no_other() -> None:
    concluded = _UNSOUND["source-missing"]
    (claim,) = _entry(
        _licence("MIT", _claim("p")),
        RootLicence("MIT", LegacyEntry.of("Note: x", concluded)),
    )
    assert claim.source is not None and claim.source.label == "p"
    assert claim.agrees == ()


def test_two_matched_files_keep_the_first_and_the_source_it_lists() -> None:
    other = cm.Agreeing(
        source="NOTICE",
        kind=cm.KIND_PACKAGE_FILE,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
    first = _licence("MIT", _claim("LICENSE", agrees=(other,), **_MATCHED))
    second = _licence("MIT", _claim("COPYING", **_MATCHED))
    (claim,) = _entry(first, second)
    assert claim.source is not None and claim.source.label == "LICENSE"
    assert [one.source for one in claim.agrees] == ["NOTICE", "COPYING"]


def test_a_placeholder_is_respelt_by_pitloom() -> None:
    (claim,) = _entry(_licence("UNKNOWN", _claim("PKG-INFO")))
    assert (claim.value, claim.tool) == ("NOASSERTION", None)
    assert claim.change is not None
    assert (claim.change.written, claim.change.kinds, claim.change.tool) == (
        "UNKNOWN",
        ("respelled",),
        f"pitloom {__version__}",
    )


def test_the_tool_of_the_change_is_the_claims() -> None:
    """A claim holds one ``Tool``: LicenseID's, which read the value, before
    that of the build backend that handed it on."""
    (kept,) = _entry(_licence("MIT", _claim("p", tool="hatchling 1.0")))
    (read,) = _entry(_licence("Apache2", _claim("p", tool="hatchling 1.0")))
    assert (kept.tool, kept.change) == ("hatchling 1.0", None)
    assert (read.value, read.tool) == ("Apache-2.0", None)
    assert read.change is not None and read.change.tool == _TOOL


def test_a_blank_licence_has_no_claim_and_the_entry_given_stays() -> None:
    held = {"license": "Source: a", "license_concluded": "Source: b", "name": "x"}
    blank = RootLicences((_licence(" ", _claim("p")),))
    assert with_licence_claims(held, blank) == {"license": "Source: a", "name": "x"}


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
