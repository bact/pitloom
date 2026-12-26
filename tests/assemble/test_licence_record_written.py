# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How the conflict record of a licence is written, and what a merge does to
it: the schema on every route, a record that breaks a rule, hostile text, a
fragment's conclusion in place of Pitloom's, and a record of an older SBOM.

See also: test_licence_conflict_records.py (what each record says),
test_fragments_concluded.py (a fragment's conclusion) and
tests/extract/test_license_root_record.py (how a record is made).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3._license_record import without_conclusion
from pitloom.assemble.spdx3.provenance import CONFLICT_SCHEMA_URL
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import parse_conflict_statement
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from tests._code_records import coded
from tests._license_graph import project_graph
from tests._root_licence import main_package, said
from tests.assemble._licence_conflict_cases import TROVE, with_setup_py
from tests.assemble._licence_conflict_records import licence_records
from tests.assemble.fragment_licences_shared import (
    build_sbom,
    concluding,
    merge_files,
    package_of,
)
from tests.assemble.test_licence_conflict_records import CASES
from tests.assemble.test_licence_conflict_records_lists import CASES as LISTS

pytestmark = pytest.mark.platform

_APACHE = 'classifiers = ["License :: OSI Approved :: Apache Software License"]\n'
_ALL = {**CASES, **LISTS}


@pytest.mark.parametrize("name", _ALL)
def test_no_route_writes_an_old_licence_record(name: str, tmp_path: Path) -> None:
    """A licence is in ``conflict/2`` alone, whoever is a side of it."""
    said_of_licences = [
        json.loads(e["statement"])
        for e in _ALL[name].build(tmp_path)
        if e.get("type") == "Annotation" and '"kind":"conflict"' in e["statement"]
    ]
    schemas = {s["schema"] for s in said_of_licences if "licen" in s["field"]}
    assert schemas == {cm.CONFLICT_SCHEMA}


def test_a_record_that_breaks_a_rule_is_said_and_left_out(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A library caller's claim that says Pitloom concluded the licence the
    caller declares: the licences are written, their record is not."""
    model = ProjectMetadata(name="demo", version="1", license_name="Apache-2.0")
    model.license_concluded = "MIT"
    claim = cm.Claim(
        field=cm.LICENSE_FIELD,
        asserter=cm.SBOM_TOOL,
        basis=cm.INFERRED,
        method=cm.SYNTHESIZED,
        rule="sole-statement",
    )
    model.provenance["license"] = claims_entry(claim)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = project_graph(model)
    assert not licence_records(graph, main_package(graph))
    found = said(graph)
    assert (found.declared, found.concluded) == (["Apache-2.0"], ["MIT"])
    assert [m for c, m in coded(caplog) if c == "license-record-invalid"] == [
        "PACKAGE=demo: conflict record of the licence breaks its rules "
        "(licence-slot-wrong); not written"
    ]


@pytest.mark.handed_in_bad_data
def test_a_bad_entry_of_agrees_alone_is_left_out(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A library caller's claim with an ``agrees`` entry that breaks a rule:
    the record is written, less the entry."""
    model = ProjectMetadata(name="demo", version="1", license_name="Apache-2.0")
    model.license_concluded = "MIT"
    bad = cm.Agreeing(source="z", asserter=cm.AI_AGENT, basis=cm.MEASURED)
    good = cm.Agreeing(source="y")
    source = cm.SourceRef(label="setup.cfg", kind=cm.KIND_MANIFEST)
    claim = cm.Claim(
        field=cm.LICENSE_FIELD,
        source=source,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        agrees=(bad, good),
    )
    model.provenance["license"] = claims_entry(held=[claim])
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = project_graph(model)
    ((_, record),) = licence_records(graph, main_package(graph))
    declared = next(c for c in record["candidate"] if c["value"] == "Apache-2.0")
    assert [one["source"] for one in declared["agrees"]] == ["y"]
    assert "claim-invalid/agreeing-source" in [code for code, _ in coded(caplog)]


def test_a_hostile_value_is_escaped_and_its_credential_masked(tmp_path: Path) -> None:
    root = tmp_path / "demo"
    root.mkdir()
    (root / "setup.py").write_bytes(
        b"from setuptools import setup\nsetup(name='demo', version='1', "
        b"license='see https://user:s3cret@h.example/x\\n\\x1b[31m\\u202e')\n"
    )
    (root / "setup.cfg").write_bytes(b"[metadata]\nlicense = MIT\n")
    (root / "LICENSE").write_bytes(b"ISC\n")
    graph = project_graph(read_project(root)[0])
    assert "s3cret" not in json.dumps(graph)
    ((_, record),) = licence_records(graph, main_package(graph))
    passed = [c["value"] for c in record["candidate"] if c["status"] == cm.PASSED_OVER]
    (value,) = [one for one in passed if one != "MIT"]
    assert "https://***:***@h.example/x" in value
    assert not {"\x1b", "\u202e"} & set(value)
    assert not parse_conflict_statement(record).problems


def test_a_list_left_out_is_in_the_record(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The list of a source whose field names no licence gives way to a
    licence of another: the line that says so and the record name the same."""
    lists = [TROVE + "BSD License", TROVE + "MIT License"]
    py = f"license='see the wiki', classifiers={lists!r}"
    build = with_setup_py(py, "license = ISC", LICENSE="Apache-2.0\n")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = build(tmp_path)
    said_so = [m for c, m in coded(caplog) if c == "license-ambiguous"]
    ((_, record),) = licence_records(graph, main_package(graph))
    passed = {c["value"] for c in record["candidate"] if c["status"] == cm.PASSED_OVER}
    assert len(said_so) == 1 and all(name in said_so[0] for name in lists)
    assert passed == {"BSD License", "MIT", "ISC", "see the wiki"}


def _records(graph: list[dict[str, Any]], package: str) -> list[dict[str, Any]]:
    return [record for _, record in licence_records(graph, package)]


def test_a_fragments_conclusion_takes_the_candidate_out(tmp_path: Path) -> None:
    """The record says nothing that the merged relationships do not: only
    Pitloom's conclusion goes from it, and only when another replaces it."""
    sbom = build_sbom(tmp_path, more=_APACHE)
    package = package_of(sbom)
    (before,) = _records(json.loads(sbom.read_text("utf-8"))["@graph"], package)
    assert before["rule"].keys() == {"license_concluded", "license_declared"}
    same = merge_files(tmp_path, [sbom, concluding(tmp_path, package, "MIT")])
    assert _records(same, package) == [before]
    graph = merge_files(tmp_path, [sbom, concluding(tmp_path, package, "ISC")])
    assert said(graph, package).concluded == ["ISC"]
    (after,) = _records(graph, package)
    kept = [c for c in before["candidate"] if c.get("slot") != "license_concluded"]
    assert after == {
        **before,
        "candidate": kept,
        "rule": {"license_declared": cm.RULE_SOURCE_ORDER},
    }
    assert not parse_conflict_statement(after).problems


def _statement(*slots: str | None, **more: Any) -> dict[str, Any]:
    """A record of a candidate for each of *slots*; ``None`` is passed over."""
    author = {"asserter": cm.ORIGINATOR, "basis": cm.DECLARED}
    author |= {"kind": cm.KIND_MANIFEST, "source": "setup.py"}
    ours = {"asserter": cm.SBOM_TOOL, "basis": cm.INFERRED, "method": cm.SYNTHESIZED}
    names = ("MIT", "MIT", "ISC", "Zlib")
    candidates = []
    for name, slot in zip(names, slots, strict=False):
        one = {**(ours if slot == cm.LICENSE_CONCLUDED_SLOT else author), "value": name}
        if slot is None:
            one["status"] = cm.PASSED_OVER
        else:
            one |= {"status": cm.COEXISTING, "slot": slot, "ref": f"#{name}"}
        if slot == cm.LICENSE_CONCLUDED_SLOT:
            one |= {"status": cm.SELECTED, "rule": "sole-statement"}
        candidates.append(one)
    record = {"schema": cm.CONFLICT_SCHEMA, "kind": cm.CONFLICT_KIND}
    return {**record, "field": cm.LICENSE_FIELD, "candidate": candidates, **more}


_OURS, _DECLARED = cm.LICENSE_CONCLUDED_SLOT, cm.LICENSE_DECLARED_SLOT
_RULE = {"rule": {_OURS: "sole-statement"}}


def test_the_grades_follow_their_candidates() -> None:
    grades = [{"pair": [1, 2], "grade": cm.COMPATIBLE}]
    text = _statement(_OURS, _DECLARED, _DECLARED, None, grade=grades, **_RULE)
    assert parse_conflict_statement(text).usable_record is not None
    changed = json.loads(without_conclusion(json.dumps(text), {"MIT"}) or "")
    assert changed["candidate"] == text["candidate"][1:]
    assert changed["grade"] == [{"pair": [0, 1], "grade": cm.COMPATIBLE}]
    assert "rule" not in changed
    assert not parse_conflict_statement(changed).problems


@pytest.mark.parametrize("declared", [True, False], ids=["one-left", "none-left"])
def test_a_grade_of_the_conclusion_goes_with_it(declared: bool) -> None:
    """Pitloom grades no candidate it concluded; another writer may."""
    grades = [{"pair": [0, 1], "grade": cm.COMPATIBLE}]
    grades += [{"pair": [2, 1], "grade": cm.COMPATIBLE}] if declared else []
    grades += [{"pair": [2, 0], "grade": cm.COMPATIBLE}]
    text = _statement(_OURS, _DECLARED, _DECLARED, None, grade=grades, **_RULE)
    assert parse_conflict_statement(text).usable_record is not None
    changed = json.loads(without_conclusion(json.dumps(text), {"MIT"}) or "")
    left = [{"pair": [1, 0], "grade": cm.COMPATIBLE}] if declared else None
    assert changed.get("grade") == left
    assert not parse_conflict_statement(changed).problems


def test_a_record_of_one_candidate_goes() -> None:
    text = json.dumps(_statement(_OURS, None, **_RULE))
    assert without_conclusion(text, {"MIT"}) == ""


def _edited(edit: Callable[[dict[str, Any]], Any]) -> str:
    record = _statement(_OURS, _DECLARED, None, **_RULE)
    edit(record)
    return json.dumps(record)


def _by_a_caller() -> str:
    """A record that breaks no rule, its MIT concluded by a library caller."""
    record = _statement(_OURS, _DECLARED, None)
    facets = {"asserter": cm.SBOM_AUTHOR, "basis": cm.DECLARED, "value": "MIT"}
    facets |= {"kind": cm.KIND_CALLER, "source": "app.py"}
    record["candidate"][0] = {**facets, "status": cm.SELECTED, "slot": _OURS}
    assert parse_conflict_statement(record).usable_record is not None
    return json.dumps(record)


@pytest.mark.parametrize(
    ("text", "value"),
    [
        (_edited(lambda r: None), "ISC"),
        (_edited(lambda r: r.update(field="version")), "MIT"),
        (_edited(lambda r: r.pop("candidate")), "MIT"),
        (_by_a_caller(), "MIT"),
        ("Checked by hand.", "MIT"),
        ("[" * 100_000, "MIT"),
        ("[]", "MIT"),
    ],
    ids=["another", "field", "broken", "not-ours", "words", "deep", "a-list"],
)
def test_any_other_statement_stays(text: str, value: str) -> None:
    assert without_conclusion(text, {value}) is None


def test_an_older_record_passes_a_merge(tmp_path: Path) -> None:
    """``conflict/1`` of a licence is what an SBOM of an older Pitloom holds:
    it is read, and kept as written, a fragment's conclusion or none."""
    sbom = build_sbom(tmp_path, more=_APACHE)
    package = package_of(sbom)
    document = json.loads(sbom.read_text("utf-8"))
    (note,) = [
        e
        for e in document["@graph"]
        if e.get("type") == "Annotation" and cm.CONFLICT_SCHEMA in e["statement"]
    ]
    old = {
        "schema": CONFLICT_SCHEMA_URL,
        "kind": "conflict",
        "field": "license",
        "candidates": [
            {"value": "MIT", "role": "declared", "source": "Source: pyproject.toml"},
            {"value": "Apache-2.0", "role": "detected", "source": "Source: LICENSE"},
        ],
    }
    note["statement"] = json.dumps(old)
    sbom.write_text(json.dumps(document), encoding="utf-8")
    for files in ([sbom], [sbom, concluding(tmp_path, package, "ISC")]):
        assert _records(merge_files(tmp_path, files), package) == [old]
