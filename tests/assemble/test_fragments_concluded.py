# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment that concludes a licence for a package Pitloom concluded one
for: the fragment's stands, on a project build and on ``loom merge``.

See also: tests/assemble/test_root_licences.py (what Pitloom concludes) and
tests/assemble/test_fragments_surfaces.py (fragments on every surface).
"""

from __future__ import annotations

import itertools
import json
import logging
import re
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.provenance import ProvenanceConfig
from tests._code_records import coded
from tests._licence_older_form import in_older_form
from tests._license_graph import fragment_graph, license_elements, license_value
from tests._root_licence import (
    Said,
    Sources,
    graph_of_sbom,
    main_package,
    said,
    write_project,
)
from tests._spdx3_validate import assert_spdx3_valid
from tests.provenance_helpers import licence_claims

from .embed_surfaces_shared import run_cli

pytestmark = pytest.mark.platform

_CODE = "generated-value-conflict"
_NS = "https://example.org/frag"
#: The rule in the claim of the conclusion of every project here.
_RULE = "sole-statement"


def _build(
    tmp: Path,
    licence: str = "MIT",
    more: str = "",
    *,
    older: bool = False,
    **kwargs: Any,
) -> Path:
    """Pitloom's SBOM of a project stating *licence*, its table with the
    lines *more*; *older*: in the form before a licence was a claim."""
    table = f'license = "{licence}"\n{more}'
    root = write_project(tmp / "p" / "demo", Sources(table))
    out = tmp / f"{licence}.spdx3.json"
    generate_project_sbom(root, output_path=out, offline=True, **kwargs)
    if older:
        in_older_form(out)
    return out


def _concluding(tmp: Path, package: str, *licences: str, name: str = "f") -> Path:
    """A fragment that concludes each of *licences* for *package*."""
    elements: list[dict[str, Any]] = [
        {"type": "software_Package", "spdxId": package, "name": "demo"},
        {
            "type": "Annotation",
            "spdxId": f"{_NS}-{name}#N",
            "subject": package,
            "annotationType": "review",
            "statement": "Checked by hand.",
        },
    ]
    for number, licence in enumerate(licences):
        ids = f"{_NS}-{name}#L{number}", f"{_NS}-{name}#R{number}"
        elements += [
            {
                "type": "simplelicensing_LicenseExpression",
                "spdxId": ids[0],
                "simplelicensing_licenseExpression": licence,
            },
            {
                "type": "Relationship",
                "spdxId": ids[1],
                "from": package,
                "to": [ids[0]],
                "relationshipType": "hasConcludedLicense",
            },
        ]
    path = tmp / f"{name}.spdx3.json"
    path.write_text(
        json.dumps(fragment_graph(elements, f"{_NS}-{name}")), encoding="utf-8"
    )
    return path


def _merge(tmp: Path, files: Sequence[Path]) -> list[dict[str, Any]]:
    """``loom merge`` of *files*, in this order (it reads by name)."""
    folder = Path(tempfile.mkdtemp(dir=tmp))
    for number, file in enumerate(files):
        (folder / f"{number}.json").write_bytes(file.read_bytes())
    out = tmp / "merged.spdx3.json"
    with pytest.MonkeyPatch.context() as patch:
        run_cli(["merge", str(folder), "-o", str(out)], patch)
    assert_spdx3_valid(out)
    return graph_of_sbom(out.read_text(encoding="utf-8"))


def _package(sbom: Path) -> str:
    return main_package(graph_of_sbom(sbom.read_text(encoding="utf-8")))


def _values(graph: list[dict[str, Any]]) -> list[str]:
    return sorted(license_value(e) or "" for e in license_elements(graph))


@pytest.mark.parametrize("older", [False, True], ids=["claims", "older"])
@pytest.mark.parametrize("record", ["annotation", "comment", "both"])
def test_the_fragments_conclusion_stands_in_any_order(
    tmp_path: Path, record: str, older: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """Pitloom's conclusion goes with its provenance, wherever that is
    recorded and in either form; what is declared stays."""
    detail = ProvenanceConfig(format=record, detail="full")
    sbom = _build(tmp_path, older=older, provenance=detail)
    text = sbom.read_text(encoding="utf-8")
    assert ("license_concluded" in text) is older and _RULE in text
    package = _package(sbom)
    fragment = _concluding(tmp_path, package, "Apache-2.0")
    for files in itertools.permutations([sbom, fragment]):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="pitloom"):
            graph = _merge(tmp_path, files)
        assert said(graph, package) == Said(["MIT"], ["Apache-2.0"], None, [])
        assert _RULE not in json.dumps(graph)
        assert "project.license" in json.dumps(graph)
        assert [m for c, m in coded(caplog) if c == _CODE] == [
            f"Merge: ELEMENT={package}: licence concluded by Pitloom replaced by "
            "a fragment's; kept 'Apache-2.0', dropped 'MIT'"
        ]


def test_a_dropped_licence_nothing_else_names_goes(tmp_path: Path) -> None:
    """``GPL-2.0-only`` was only Pitloom's conclusion: its element and that
    element's provenance go too."""
    sbom = _build(tmp_path, "GPL-2.0")
    assert "GPL-2.0-only" in sbom.read_text(encoding="utf-8")
    package = _package(sbom)
    fragment = _concluding(tmp_path, package, "GPL-2.0-or-later")
    graph = _merge(tmp_path, [sbom, fragment])
    assert said(graph, package).concluded == ["GPL-2.0-or-later"]
    assert _values(graph) == ["GPL-2.0", "GPL-2.0-or-later"]
    ids = {e.get("spdxId") for e in graph}
    assert {e["subject"] for e in graph if e["type"] == "Annotation"} <= ids


def test_the_same_conclusion_is_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sbom = _build(tmp_path)
    package = _package(sbom)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = _merge(tmp_path, [sbom, _concluding(tmp_path, package, "MIT")])
    assert said(graph, package) == Said(["MIT"], ["MIT"], "sole-statement", [])
    assert _CODE not in [c for c, _ in coded(caplog)]


def test_two_fragments_conclusions_are_both_kept(tmp_path: Path) -> None:
    """Pitloom does not choose between two that are not its own, and one
    that is its own too is the fragment's as well."""
    sbom = _build(tmp_path)
    package = _package(sbom)
    apart = _concluding(tmp_path, package, "Apache-2.0", "ISC", name="a")
    graph = _merge(tmp_path, [sbom, apart])
    assert said(graph, package).concluded == ["Apache-2.0", "ISC"]
    agreeing = _concluding(tmp_path, package, "Apache-2.0", "MIT", name="b")
    graph = _merge(tmp_path, [sbom, agreeing])
    assert said(graph, package).concluded == ["Apache-2.0", "MIT"]


def test_two_conclusions_of_pitlooms_both_stay(tmp_path: Path) -> None:
    """Two of its SBOMs of one package, built from different sources."""
    first, second = _build(tmp_path / "a"), _build(tmp_path / "b", "ISC")
    package = _package(first)
    other = second.read_text(encoding="utf-8").replace("spdxdocs/demo-", "spdxdocs/o-")
    moved = package.replace("spdxdocs/demo-", "spdxdocs/o-")
    second.write_text(other.replace(f'"{moved}"', f'"{package}"'), encoding="utf-8")
    graph = _merge(tmp_path, [first, second])
    assert said(graph, package).concluded == ["ISC", "MIT"]


def test_a_conclusion_of_an_element_pitloom_says_nothing_of(tmp_path: Path) -> None:
    """Two fragments only: nothing is Pitloom's, both stay."""
    package = f"{_NS}#P"
    files = [
        _concluding(tmp_path, package, "MIT", name="a"),
        _concluding(tmp_path, package, "ISC", name="b"),
    ]
    assert said(_merge(tmp_path, files), package).concluded == ["ISC", "MIT"]


def test_a_project_build_takes_the_fragments_conclusion(tmp_path: Path) -> None:
    """The main package, through ``[tool.pitloom.fragment]``."""
    root = write_project(tmp_path / "demo", Sources('license = "MIT"\n'))
    package = main_package(graph_of_sbom(generate_project_sbom(root, offline=True)))
    fragment = _concluding(root, package, "NONE")
    with (root / "pyproject.toml").open("ab") as config:
        config.write(f'[tool.pitloom.fragment]\nfiles = ["{fragment.name}"]\n'.encode())
    graph = graph_of_sbom(generate_project_sbom(root, offline=True))
    assert main_package(graph) == package
    found = said(graph)
    assert found.declared == ["MIT"]
    assert found.rule is None
    assert len(found.concluded) == 1 and found.concluded != ["MIT"]


@pytest.mark.parametrize("note", ["", "By hand.\n"], ids=["alone", "beside-a-note"])
def test_a_comment_loses_only_the_entry_of_the_dropped_licence(
    tmp_path: Path, note: str
) -> None:
    """A fragment that concludes there is no licence, by the individual SPDX
    defines for it; the package's comment holds a user's line, or nothing
    but the entry."""
    sbom = _build(tmp_path, provenance=ProvenanceConfig(format="comment"))
    package = _package(sbom)
    document = json.loads(sbom.read_text(encoding="utf-8"))
    (element,) = [e for e in document["@graph"] if e.get("spdxId") == package]
    (entry,) = [line for line in element["comment"].split("\n") if _RULE in line]
    (claim,) = [part for part in entry.split("; ") if _RULE in part]
    line = f"{entry.partition(': ')[0]}: {claim}"
    element["comment"] = note + line
    sbom.write_text(json.dumps(document), encoding="utf-8")
    fragment = _concluding(tmp_path, package, "MIT-0")
    text = fragment.read_text(encoding="utf-8")
    none = "expandedlicensing_NoneLicense"
    fragment.write_text(
        text.replace(f'"to": ["{_NS}-f#L0"]', f'"to": ["{none}"]'), encoding="utf-8"
    )
    graph = _merge(tmp_path, [sbom, fragment])
    assert said(graph, package).concluded == [none]
    (element,) = [e for e in graph if e.get("spdxId") == package]
    assert element.get("comment", "") == note.strip()


@pytest.mark.parametrize(
    "formats",
    [
        ("both", "both"),
        ("comment", "comment"),
        ("annotation", "comment"),
        ("annotation", "annotation"),
    ],
    ids="-".join,
)
@pytest.mark.parametrize("licences", [("MIT", "ISC"), ("MIT", "MIT")], ids="-".join)
def test_a_fragment_replaces_the_conclusion_of_each_sbom(
    tmp_path: Path, formats: tuple[str, str], licences: tuple[str, str]
) -> None:
    """Two SBOMs of two builds, whose packages fold into one: both of
    Pitloom's conclusions stay, and both go for the fragment's, with their
    entries, whatever the order and wherever they are recorded."""
    first, second = (
        _build(
            tmp_path / name,
            licence,
            f'dependencies = ["{name}"]\n',
            provenance=ProvenanceConfig(format=written),
        )
        for name, licence, written in zip(
            ("six", "idna"), licences, formats, strict=True
        )
    )
    assert _package(first) != _package(second)
    for pair in itertools.permutations([first, second]):
        graph = _merge(tmp_path, pair)
        assert said(graph, _named(graph)).concluded == sorted(set(licences))
        # Of the package whose id the fold keeps.
        fragment = _concluding(tmp_path, _package(pair[0]), "Apache-2.0")
        for files in ([*pair, fragment], [pair[0], fragment, pair[1]]):
            graph = _merge(tmp_path, files)
            package = _named(graph)
            assert said(graph, package).concluded == ["Apache-2.0"]
            # The two dependencies keep theirs.
            assert _RULE not in json.dumps(
                [e for e in graph if package in (e.get("spdxId"), e.get("subject"))]
            )


def _named(graph: list[dict[str, Any]]) -> str:
    """The one package ``demo`` of *graph*."""
    (package,) = [
        e["spdxId"]
        for e in graph
        if e["type"] == "software_Package" and e.get("name") == "demo"
    ]
    return str(package)


def test_the_callers_entry_stays_with_the_callers_conclusion(tmp_path: Path) -> None:
    """Only the entry of what Pitloom concluded goes."""
    ours = _build(tmp_path)
    package = _package(ours)
    document = json.loads(ours.read_text(encoding="utf-8"))
    fragment = _concluding(tmp_path, package, "Apache-2.0")
    held = json.loads(fragment.read_text(encoding="utf-8"))
    (note,) = [
        e
        for e in document["@graph"]
        if e["type"] == "Annotation" and _RULE in e["statement"]
    ]
    statement = json.loads(note["statement"])
    (claim,) = [c for c in statement["field"]["license"] if c.get("rule")]
    claim.update(asserter="sbom-author", value="Apache-2.0")
    claim.pop("rule")
    claim.pop("method")
    statement["field"] = {"license": claim}
    (mine,) = [e for e in held["@graph"] if e["type"] == "Annotation"]
    mine.update(statement=json.dumps(statement), annotationType="other")
    mine["contentType"] = "application/json"
    fragment.write_text(json.dumps(held), encoding="utf-8")
    for files in itertools.permutations([ours, fragment]):
        graph = _merge(tmp_path, files)
        assert said(graph, package).concluded == ["Apache-2.0"]
        asserters = [c["asserter"] for c in licence_claims(graph, package)]
        assert sorted(asserters) == ["originator", "sbom-author"]


def test_a_claim_of_a_match_is_no_conclusion(tmp_path: Path) -> None:
    """LicenseID's own match of the dropped licence stays in the entry."""
    sbom = _build(tmp_path)
    package = _package(sbom)
    document = json.loads(sbom.read_text(encoding="utf-8"))
    (note,) = [
        e
        for e in document["@graph"]
        if e["type"] == "Annotation" and _RULE in e["statement"]
    ]
    statement = json.loads(note["statement"])
    statement["field"]["license"][0].update(asserter="sbom-tool", method="matched")
    note["statement"] = json.dumps(statement)
    sbom.write_text(json.dumps(document), encoding="utf-8")
    fragment = _concluding(tmp_path, package, "Apache-2.0")
    graph = _merge(tmp_path, [sbom, fragment])
    assert said(graph, package).concluded == ["Apache-2.0"]
    (claim,) = licence_claims(graph, package)
    assert (claim["method"], claim["value"]) == ("matched", "MIT")


@pytest.mark.parametrize("use", ["relationship", "annotation"])
def test_a_dropped_licence_a_fragment_refers_to_stays(tmp_path: Path, use: str) -> None:
    sbom = _build(tmp_path, "GPL-2.0")
    package = _package(sbom)
    (licence,) = [
        e["spdxId"]
        for e in graph_of_sbom(sbom.read_text(encoding="utf-8"))
        if e.get("simplelicensing_licenseExpression") == "GPL-2.0-only"
    ]
    fragment = _concluding(tmp_path, package, "Apache-2.0")
    held = json.loads(fragment.read_text(encoding="utf-8"))
    (note,) = [e for e in held["@graph"] if e["type"] == "Annotation"]
    if use == "annotation":
        note["subject"] = licence
    else:
        extra = {
            "type": "Relationship",
            "spdxId": f"{_NS}-f#X",
            "creationInfo": note["creationInfo"],
            "from": licence,
            "to": [package],
            "relationshipType": "other",
        }
        held["@graph"].append(extra)
    fragment.write_text(json.dumps(held), encoding="utf-8")
    graph = _merge(tmp_path, [sbom, fragment])
    assert said(graph, package).concluded == ["Apache-2.0"]
    assert "GPL-2.0-only" in _values(graph)


def test_an_annotation_of_nothing_but_the_dropped_entry_goes(tmp_path: Path) -> None:
    sbom = _build(tmp_path, provenance=ProvenanceConfig(format="annotation"))
    package = _package(sbom)
    document = json.loads(sbom.read_text(encoding="utf-8"))
    (note,) = [
        e
        for e in document["@graph"]
        if e["type"] == "Annotation" and _RULE in e["statement"]
    ]
    statement = json.loads(note["statement"])
    (entry,) = [c for c in statement["field"]["license"] if c.get("rule")]
    note["statement"] = json.dumps(
        {
            "schema": statement["schema"],
            "kind": statement["kind"],
            "field": {"license": entry},
        }
    )
    sbom.write_text(json.dumps(document), encoding="utf-8")
    fragment = _concluding(tmp_path, package, "Apache-2.0")
    graph = _merge(tmp_path, [sbom, fragment])
    assert said(graph, package).concluded == ["Apache-2.0"]
    assert note["spdxId"] not in [e.get("spdxId") for e in graph]


@pytest.mark.parametrize("written", ["annotation", "comment"])
def test_an_older_sboms_conclusion_is_not_the_authors(
    tmp_path: Path, written: Literal["annotation", "comment"]
) -> None:
    """An entry of LicenseID's detection names no asserter: that licence
    neither goes nor replaces Pitloom's conclusion."""
    older, ours = (
        _build(
            tmp_path / name,
            licence,
            f'dependencies = ["{name}"]\n',
            older=name == "six",
            provenance=ProvenanceConfig(format=written),
        )
        for name, licence in (("six", "MIT"), ("idna", "ISC"))
    )
    document = json.loads(older.read_text(encoding="utf-8"))
    entry = "Source: LICENSE | Method: licenseid_detection | Rule: single-text"
    for element in document["@graph"]:
        if element["type"] == "Annotation" and "license_concluded" in element.get(
            "statement", ""
        ):
            held = json.loads(element["statement"])
            del held["field"]["license_concluded"]
            held["legacy"] = {
                "license_concluded": {
                    "source": "LICENSE",
                    "method": "licenseid_detection",
                }
            }
            element["statement"] = json.dumps(held)
        if "license_concluded: " in element.get("comment", ""):
            element["comment"] = re.sub(
                r"license_concluded: [^;\n]*",
                f"license_concluded: {entry}",
                element["comment"],
            )
    older.write_text(json.dumps(document), encoding="utf-8")
    for files in itertools.permutations([older, ours]):
        graph = _merge(tmp_path, files)
        assert said(graph, _named(graph)).concluded == ["ISC", "MIT"]


def _take_the_id_of(sbom: Path, kind: str, fragment: Path) -> None:
    """Give the conclusion of *fragment* the id of the relationship of the
    type *kind* of the main package of *sbom*."""
    package = _package(sbom)
    (taken,) = (
        e["spdxId"]
        for e in graph_of_sbom(sbom.read_text(encoding="utf-8"))
        if e.get("relationshipType") == kind and e["from"] == package
    )
    text = fragment.read_text(encoding="utf-8")
    fragment.write_text(text.replace(f"{_NS}-one#R0", taken), encoding="utf-8")


def test_a_conclusion_by_hand_is_not_pitlooms_of_another_id(tmp_path: Path) -> None:
    """Of the licence Pitloom concluded, under the id of another relationship
    of the SBOM: another fragment's conclusion does not replace it."""
    sbom = _build(tmp_path)
    package = _package(sbom)
    by_hand = _concluding(tmp_path, package, "MIT", name="one")
    _take_the_id_of(sbom, "hasDeclaredLicense", by_hand)
    other = _concluding(tmp_path, package, "ISC", name="two")
    for files in itertools.permutations([sbom, by_hand, other]):
        merged = _merge(tmp_path, files)
        by_id = {e["spdxId"]: e for e in merged if "spdxId" in e}
        concluded = [
            license_value(by_id[end])
            for e in merged
            if e.get("relationshipType") == "hasConcludedLicense"
            for end in e["to"]
        ]
        assert sorted(map(str, concluded)) == ["ISC", "MIT"], files


def test_pitlooms_conclusion_that_goes_is_not_said_to_be_kept(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """The fragment's has the same id, so it got one of its own."""
    sbom = _build(tmp_path)
    fragment = _concluding(tmp_path, _package(sbom), "ISC", name="one")
    _take_the_id_of(sbom, "hasConcludedLicense", fragment)
    capfd.readouterr()
    merged = _merge(tmp_path, [sbom, fragment])
    kinds = [e.get("relationshipType") for e in merged]
    assert kinds.count("hasConcludedLicense") == 1
    said = capfd.readouterr().err
    assert _CODE in said
    assert "both kept" not in said
