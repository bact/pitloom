# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which Annotations of a merge are one
(:mod:`pitloom.assemble.spdx3._fragments_annotations`): a build numbers
them, so SBOMs of one document id may give one number to two statements.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom, generate_project_sbom
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.claim import FIELDS_SCHEMA_V1, FIELDS_SCHEMA_V2
from pitloom.core.config import FragmentConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._lfs import lfs_pointer_bytes
from tests._license_graph import fragment_graph, write_fragment

_NS = "https://example.org/doc"
_CLAIM = {"asserter": "sbom-tool", "basis": "measured"}
_OTHER = {"asserter": "originator", "basis": "declared"}


def _fields(**field: Any) -> str:
    return json.dumps({"schema": FIELDS_SCHEMA_V2, "kind": "fields", "field": field})


def _v1(**field: Any) -> str:
    return json.dumps({"schema": FIELDS_SCHEMA_V1, "kind": "fields", "fields": field})


def _flipped(**legacy: Any) -> str:
    """:func:`_v1`'s statement in version 2."""
    return json.dumps({"schema": FIELDS_SCHEMA_V2, "kind": "fields", "legacy": legacy})


def _note(text: str) -> str:
    return json.dumps({"schema": "https://example.org/note/1", "text": text})


#: One Annotation: number, subject, statement (and a digest).
_Said = tuple[Any, ...]


def _document(*said: _Said, ns: str = _NS) -> dict[str, Any]:
    """Packages ``P`` and ``Q``, a relationship between them, and an
    Annotation per *said*."""
    elements: list[dict[str, Any]] = [
        {"type": "software_Package", "spdxId": f"{ns}#{n}", "name": n} for n in "PQ"
    ]
    elements.append(
        {
            "type": "Relationship",
            "spdxId": f"{ns}#R",
            "from": f"{ns}#P",
            "relationshipType": "dependsOn",
            "to": [f"{ns}#Q"],
        }
    )
    for number, subject, statement, *digest in said:
        annotation = {
            "type": "Annotation",
            "spdxId": f"{ns}#Annotation-{number}",
            "annotationType": "other",
            "contentType": "application/json",
            "subject": f"{ns}#{subject}",
            "statement": statement,
        }
        if digest:
            annotation["verifiedUsing"] = [
                {"type": "Hash", "algorithm": "sha256", "hashValue": digest[0] * 64}
            ]
        elements.append(annotation)
    return fragment_graph(elements, ns=ns)


def _merged(tmp_path: Path, *documents: dict[str, Any]) -> str:
    folder = tmp_path / "merge"
    for number, document in enumerate(documents):
        write_fragment(folder / f"{number}.json", document)
    return generate_merged_sbom(folder)


def _statements(sbom: str) -> list[tuple[str, str, str]]:
    """``(id, subject, statement)`` of each Annotation but the merge's own
    run record, less the id's and the subject's namespace, by id."""
    return sorted(
        (
            e["spdxId"].partition("#")[2],
            e["subject"].partition("#")[2],
            e["statement"],
        )
        for e in json.loads(sbom)["@graph"]
        if e["type"] == "Annotation" and "#RunRecord-" not in e["spdxId"]
    )


def _said(sbom: str) -> list[tuple[str, Any]]:
    """Each Annotation's subject and statement, in no order of its ids."""
    return _expect(*((subject, text) for _, subject, text in _statements(sbom)))


def _expect(*said: tuple[str, str]) -> list[tuple[str, Any]]:
    return sorted(
        ((s, json.loads(text) if text[0] == "{" else text) for s, text in said),
        key=str,
    )


_BOTH_ORDERS = pytest.mark.parametrize("swap", [False, True], ids=["AB", "BA"])


@_BOTH_ORDERS
@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        # Two elements under one number.
        (
            [(1, "Q", _fields(a=_CLAIM))],
            [(1, "P", _fields(a=_CLAIM))],
            [("P", _fields(a=_CLAIM)), ("Q", _fields(a=_CLAIM))],
        ),
        # The numbers shift: one statement under two numbers is one.
        (
            [(1, "P", _note("p")), (2, "Q", _note("q"))],
            [(1, "Q", _note("q"))],
            [("P", _note("p")), ("Q", _note("q"))],
        ),
        # They shift and a statement gains an entry: two say what they say.
        (
            [(1, "P", _note("p")), (2, "Q", _fields(a=_CLAIM))],
            [(1, "Q", _fields(a=_CLAIM, b=_OTHER))],
            [
                ("P", _note("p")),
                ("Q", _fields(a=_CLAIM)),
                ("Q", _fields(a=_CLAIM, b=_OTHER)),
            ],
        ),
        # Two kinds of statement about one element.
        (
            [(1, "P", _note("p"))],
            [(1, "P", _fields(a=_CLAIM)), (2, "P", _note("p"))],
            [("P", _note("p")), ("P", _fields(a=_CLAIM))],
        ),
        # Another numbering, and a statement no other one is.
        (
            [(1, "P", _note("p")), (2, "Q", _note("one"))],
            [(1, "Q", _note("two")), (2, "R", _note("r"))],
            [
                ("P", _note("p")),
                ("Q", _note("one")),
                ("Q", _note("two")),
                ("R", _note("r")),
            ],
        ),
        # Two statements of one kind about one element.
        (
            [(1, "P", _fields(a=_CLAIM)), (2, "P", _note("version"))],
            [(1, "P", _fields(a=_OTHER)), (2, "P", _note("licence"))],
            [
                ("P", _fields(a=_CLAIM)),
                ("P", _fields(a=_OTHER)),
                ("P", _note("version")),
                ("P", _note("licence")),
            ],
        ),
        # One of them shifts: it is said once.
        (
            [(1, "P", _note("licence"))],
            [(1, "P", _note("version")), (2, "P", _note("licence"))],
            [("P", _note("version")), ("P", _note("licence"))],
        ),
        # Text that is no JSON.
        (
            [(1, "P", "one")],
            [(1, "P", "two")],
            [("P", "one"), ("P", "two")],
        ),
        # One statement in two versions, the newer kept; in two spellings.
        (
            [(1, "P", _v1(a={"source": "m"})), (2, "Q", '{"a": 1, "b": 2}')],
            [(1, "P", _flipped(a={"source": "m"})), (2, "Q", '{"b":2,"a":1}')],
            [("P", _flipped(a={"source": "m"})), ("Q", '{"a": 1, "b": 2}')],
        ),
    ],
    ids=[
        "two-elements",
        "shifted",
        "shifted-gains",
        "two-kinds",
        "new-statement",
        "one-kind",
        "one-kind-shifted",
        "text",
        "versions-and-spellings",
    ],
)
# One value per part of a case.
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_no_statement_is_lost_and_none_is_said_twice(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    first: list[_Said],
    second: list[_Said],
    expected: list[tuple[str, str]],
    swap: bool,
) -> None:
    documents = [_document(*first), _document(*second)]
    if swap:
        documents.reverse()
    with caplog.at_level(logging.INFO, logger="pitloom.assemble.spdx3"):
        merged = _merged(tmp_path, *documents)
    assert _said(merged) == _expect(*expected)
    ids = [spdx_id for spdx_id, _, _ in _statements(merged)]
    assert len(ids) == len(set(ids))
    # Nothing was dropped, so nothing is said.
    assert not caplog.records
    # The merge states what its inputs state: again, it adds nothing.
    again = _merged(tmp_path / "again", json.loads(merged), *documents)
    assert _said(again) == _said(merged)


def test_a_renamed_annotation_stays_in_its_namespace(tmp_path: Path) -> None:
    merged = _merged(
        tmp_path,
        _document((1, "P", _note("p"))),
        _document((1, "Q", _note("q")), (2, "R", _note("r"))),
    )
    assert _statements(merged) == [
        ("Annotation-1", "P", _note("p")),
        ("Annotation-2", "R", _note("r")),
        ("Annotation-3", "Q", _note("q")),
    ]
    assert f'"{_NS}#Annotation-3"' in merged


def test_an_annotation_of_one_statement_still_takes_a_comment(tmp_path: Path) -> None:
    """One restated under its id is one element: its comment is folded; and
    one with no statement of its own takes the other's."""
    first = _document((1, "P", _note("p")), (2, "Q", _note("q")))
    second = _document((1, "P", _note("p")), (2, "Q", _note("q")))
    second["@graph"][-2]["comment"] = "seen"
    del second["@graph"][-1]["statement"]
    merged = _merged(tmp_path, first, second)
    assert _said(merged) == _expect(("P", _note("p")), ("Q", _note("q")))
    assert '"seen"' in merged


def test_an_equal_statement_of_another_id_stays_with_one_numbering(
    tmp_path: Path,
) -> None:
    merged = _merged(
        tmp_path,
        _document((1, "P", _note("p"))),
        _document((1, "P", _note("p")), (2, "P", _note("p"))),
    )
    assert _said(merged) == _expect(("P", _note("p")), ("P", _note("p")))


def test_the_statement_of_its_own_id_is_preferred_among_equals(
    tmp_path: Path,
) -> None:
    """``P`` has one statement under two numbers: each folds into its own."""
    twice = [(2, "P", _note("p")), (3, "P", _note("p"))]
    merged = _merged(
        tmp_path,
        _document((1, "P", _note("x")), *twice),
        _document((1, "Q", _note("q")), *twice),
    )
    assert [(i, s) for i, s, _ in _statements(merged)] == [
        ("Annotation-1", "P"),
        ("Annotation-2", "P"),
        ("Annotation-3", "P"),
        ("Annotation-4", "Q"),
    ]


def test_another_document_numbers_its_own(tmp_path: Path) -> None:
    """The numbering of one namespace says nothing of another's: the equal
    statement of the second one stays its fragment's own."""
    other = "https://example.org/other"
    merged = _merged(
        tmp_path,
        _document((1, "P", _note("p"))),
        _document((1, "P", _note("p")), ns=other),
    )
    assert _said(merged) == _expect(("P", _note("p")), ("P", _note("p")))


def test_a_conflicting_digest_keeps_two_annotations_and_says_so(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom.assemble.spdx3"):
        merged = _merged(
            tmp_path,
            _document((1, "P", _note("p"), "a")),
            _document((1, "P", _note("p"), "b")),
        )
    assert len(_said(merged)) == 2
    (message,) = caplog.messages
    assert "id held by two 'Annotation' elements" in message


def test_a_subject_folded_under_another_id_is_the_one_kept(tmp_path: Path) -> None:
    """The file of the second SBOM, one by digest with the first's under
    another id: its equal Annotation is one, the numbers shifted."""
    documents = []
    for name, number in (("F", 1), ("G", 2)):
        file = {
            "type": "software_File",
            "spdxId": f"{_NS}#{name}",
            "name": "f",
            "verifiedUsing": [
                {"type": "Hash", "algorithm": "sha256", "hashValue": "a" * 64}
            ],
        }
        document = _document((number, name, _note("f")), (3 - number, "P", _note("p")))
        document["@graph"].append({**file, "creationInfo": "_:ci"})
        documents.append(document)
    merged = _merged(tmp_path, *documents)
    notes = [(s, t) for i, s, t in _statements(merged) if "unification" not in i]
    assert _expect(*notes) == _expect(("F", _note("f")), ("P", _note("p")))


def test_an_annotation_follows_its_renamed_relationship(tmp_path: Path) -> None:
    """Two relationships of one id and other ends are two, so an equal
    statement about each is one of its own."""
    documents = [_document((1, "R", _note("r"))) for _ in range(2)]
    for document, base in zip(documents, "PQ", strict=True):
        for element in document["@graph"]:
            if element["type"] == "software_Package":
                element["type"] = "ai_AIPackage"
            elif element["type"] == "Relationship":
                other = "Q" if base == "P" else "P"
                element["from"] = f"{_NS}#{base}"
                element["to"] = [f"{_NS}#{other}"]
                element["relationshipType"] = "descendantOf"
    said = _said(_merged(tmp_path, *documents))
    assert [text for _, text in said] == [json.loads(_note("r"))] * 2
    assert len({subject for subject, _ in said}) == 2


@pytest.mark.parametrize("model", [True, False], ids=["own-model", "own-package"])
def test_a_projects_own_statement_and_a_renumbered_fragments(
    tmp_path: Path, model: bool
) -> None:
    """About a model of the document, whose generated values a fragment may
    replace, a fragment's equal statement stays its own; about any other
    element it is one."""
    created = spdx3.CreationInfo(
        _id="_:base",
        specVersion="3.0.1",
        created=datetime(2026, 1, 1, tzinfo=timezone.utc),
        createdBy=["https://example.org/agent"],
    )
    base = Spdx3JsonExporter()
    base.add_document(
        spdx3.SpdxDocument(spdxId=_NS, creationInfo=created, rootElement=[f"{_NS}#P"])
    )
    kind = spdx3.ai_AIPackage if model else spdx3.software_Package
    base.object_set.add(kind(spdxId=f"{_NS}#P", name="P", creationInfo=created))
    base.object_set.add(
        spdx3.Annotation(
            spdxId=f"{_NS}#Annotation-1",
            creationInfo=created,
            annotationType=spdx3.AnnotationType.other,
            contentType="application/json",
            subject=f"{_NS}#P",
            statement=_note("p"),
        )
    )
    fragment = _document((1, "Q", _note("q")), (2, "P", _note("p")))
    if model:
        (package,) = [e for e in fragment["@graph"] if e.get("name") == "P"]
        package["type"] = "ai_AIPackage"
    write_fragment(tmp_path / "f.json", fragment)
    merge_fragments(tmp_path, [FragmentConfig(path="f.json")], base)
    said = [s for _, s, _ in _statements(base.to_json())]
    assert sorted(said) == (["P", "P", "Q"] if model else ["P", "Q"])


def _claims(sbom: str, field: str) -> dict[str, dict[str, Any]]:
    """The claim of *field* by the name of the element it is about."""
    graph = json.loads(sbom)["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    return {
        names[e["subject"]]: claim
        for e in graph
        if e["type"] == "Annotation"
        and (claim := json.loads(e["statement"]).get("field", {}).get(field))
    }


@pytest.mark.platform
@pytest.mark.parametrize("provenance", ["annotation", "comment", "both"])
@_BOTH_ORDERS
def test_sboms_from_before_and_after_git_lfs_pull(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, provenance: str, swap: bool
) -> None:
    """The root of the pulled tree keeps its claim and the pointer's hash
    its own, whichever SBOM comes first."""
    content = b"the data"
    project = tmp_path / "project"
    (project / "demo").mkdir(parents=True)
    (project / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n'
        f'[tool.pitloom.provenance]\nformat = "{provenance}"\n',
        encoding="utf-8",
    )
    (project / "demo" / "__init__.py").write_bytes(b"")
    sboms = []
    for data in (lfs_pointer_bytes(content), content):
        (project / "demo" / "data.bin").write_bytes(data)
        sboms.append(json.loads(generate_project_sbom(project, offline=True)))
    if swap:
        sboms.reverse()
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="pitloom.assemble.spdx3"):
        merged = _merged(tmp_path, *sboms)
    assert not caplog.records
    package = next(
        e
        for e in json.loads(merged)["@graph"]
        if e["type"] == "software_Package" and e["name"] == "demo"
    )
    assert package["verifiedUsing"]
    if provenance != "annotation":
        assert "Technique: merkle-root" in package["comment"]
    if provenance != "comment":
        claims = _claims(merged, "verified_using")
        assert claims["demo"]["technique"] == "merkle-root"
        assert claims["demo/data.bin"]["technique"] == "pointer-oid"
