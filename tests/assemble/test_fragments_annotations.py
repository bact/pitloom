# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which Annotations of a merge are one
(:mod:`pitloom.assemble.spdx3._fragments_annotations`): a build numbers
them, so SBOMs of one document id may give one number to two statements.

See also: tests/assemble/test_fragments_annotations_subjects.py (subjects,
agents and models of their own).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_project_sbom
from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core.annotation_id import statement_kind
from pitloom.core.claim import FIELDS_SCHEMA_V2
from tests._lfs import lfs_pointer_bytes
from tests._license_graph import fragment_graph, write_fragment
from tests.provenance_helpers import OLD_FIELDS_SCHEMA

_NS = "https://example.org/doc"
_CLAIM = {"asserter": "sbom-tool", "basis": "measured"}
_OTHER = {"asserter": "originator", "basis": "declared"}


def _fields(**field: Any) -> str:
    return json.dumps({"schema": FIELDS_SCHEMA_V2, "kind": "fields", "field": field})


def _earlier(**field: Any) -> str:
    """A statement as 0.25.2 wrote it."""
    return json.dumps({"schema": OLD_FIELDS_SCHEMA, "kind": "fields", "fields": field})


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
        kind = filter(None, [statement_kind(statement)])
        annotation = {
            "type": "Annotation",
            "spdxId": f"{ns}#{'-'.join(['Annotation', *kind, str(number)])}",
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
        if e["type"] == "Annotation" and "#Annotation-run-" not in e["spdxId"]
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
        # Two kinds of statement about one element, each with its count.
        (
            [(1, "P", _note("p"))],
            [(1, "P", _fields(a=_CLAIM)), (1, "P", _note("p"))],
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
        # An earlier release's statement says nothing here; two spellings.
        (
            [(1, "P", _earlier(a={"source": "m"})), (2, "Q", '{"a": 1, "b": 2}')],
            [(1, "P", _fields(a=_CLAIM)), (2, "Q", '{"b":2,"a":1}')],
            [
                ("P", _earlier(a={"source": "m"})),
                ("P", _fields(a=_CLAIM)),
                ("Q", '{"a": 1, "b": 2}'),
            ],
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
        "earlier-release-and-spellings",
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


@pytest.mark.parametrize(
    ("schema", "kind", "renamed"),
    [
        (FIELDS_SCHEMA_V2, "fields", "Annotation-fields-1"),
        (ENRICHMENT_SCHEMA_URL, "enrichment", "Annotation-enrichment-1"),
        # Neither is a record of Pitloom's.
        (ENRICHMENT_SCHEMA_URL, "fields", "Annotation-1"),
        ("https://example.org/note/1", "fields", "Annotation-1"),
    ],
    ids=["fields", "enrichment", "other-kind", "other-tool"],
)
def test_a_renamed_annotation_has_the_id_of_its_kind(
    tmp_path: Path, schema: str, kind: str, renamed: str
) -> None:
    """Also where the inputs give it an id of another form."""
    documents = []
    for subject in "PQ":
        said = {"schema": schema, "kind": kind, "field": {"a": subject}}
        documents.append(_document((0, subject, json.dumps(said))))
        documents[-1]["@graph"][-1]["spdxId"] = f"{_NS}#Annotation-held"
    ids = [spdx_id for spdx_id, _, _ in _statements(_merged(tmp_path, *documents))]
    assert ids == sorted(["Annotation-held", renamed])


def test_a_record_whose_id_a_package_holds_keeps_its_kind(tmp_path: Path) -> None:
    said = {"schema": FIELDS_SCHEMA_V2, "kind": "fields", "field": {"a": "x"}}
    first, second = _document(), _document((1, "P", json.dumps(said)))
    package = next(e for e in first["@graph"] if e["type"] == "software_Package")
    held = {**package, "spdxId": f"{_NS}#Annotation-fields-1", "name": "held"}
    first["@graph"].append(held)
    ids = [spdx_id for spdx_id, _, _ in _statements(_merged(tmp_path, first, second))]
    assert ids == ["Annotation-fields-2"]


@_BOTH_ORDERS
def test_an_annotation_of_one_statement_still_takes_a_comment(
    tmp_path: Path, swap: bool
) -> None:
    """One restated under its id is one element: its comment is folded; and
    one with no statement of its own takes the other's."""
    first = _document((1, "P", _note("p")), (2, "Q", _note("q")))
    second = _document((1, "P", _note("p")), (2, "Q", _note("q")))
    second["@graph"][-2]["comment"] = "seen"
    del second["@graph"][-1]["statement"]
    merged = _merged(tmp_path, *((second, first) if swap else (first, second)))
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
