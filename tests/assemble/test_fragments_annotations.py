# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which Annotations of a merge are one
(:mod:`pitloom.assemble.spdx3._fragments_annotations`): a build numbers
them, so SBOMs of one document id may give one number to two statements.

See also: tests/assemble/test_fragments_fields.py (two statements as one).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_project_sbom
from pitloom.core.claim import FIELDS_SCHEMA_V1, FIELDS_SCHEMA_V2
from tests._lfs import lfs_pointer_bytes
from tests._license_graph import fragment_graph, write_fragment

_NS = "https://example.org/doc"
_CLAIM = {"asserter": "sbom-tool", "basis": "measured"}
_OTHER = {"asserter": "originator", "basis": "declared"}


def _fields(**field: Any) -> str:
    return json.dumps({"schema": FIELDS_SCHEMA_V2, "kind": "fields", "field": field})


def _v1(**field: Any) -> str:
    return json.dumps({"schema": FIELDS_SCHEMA_V1, "kind": "fields", "fields": field})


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
    said = [(subject, json.loads(text)) for _, subject, text in _statements(sbom)]
    return sorted(said, key=str)


def _expect(*said: tuple[str, str]) -> list[tuple[str, Any]]:
    return sorted(((s, json.loads(text)) for s, text in said), key=str)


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
        # They shift and a statement gains an entry.
        (
            [(1, "P", _note("p")), (2, "Q", _fields(a=_CLAIM))],
            [(1, "Q", _fields(a=_CLAIM, b=_OTHER))],
            [("P", _note("p")), ("Q", _fields(a=_CLAIM, b=_OTHER))],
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
        # The same numbering: one statement gains an entry.
        (
            [(1, "P", _fields(a=_CLAIM))],
            [(1, "P", _fields(b=_OTHER))],
            [("P", _fields(a=_CLAIM, b=_OTHER))],
        ),
        # The two versions of a statement, renumbered: the newer stays.
        (
            [(1, "P", _note("p")), (2, "Q", _v1(a={"source": "m"}))],
            [
                (
                    1,
                    "Q",
                    json.dumps(
                        {
                            "schema": FIELDS_SCHEMA_V2,
                            "kind": "fields",
                            "legacy": {"a": {"source": "m"}},
                        }
                    ),
                )
            ],
            [
                ("P", _note("p")),
                (
                    "Q",
                    json.dumps(
                        {
                            "schema": FIELDS_SCHEMA_V2,
                            "kind": "fields",
                            "legacy": {"a": {"source": "m"}},
                        }
                    ),
                ),
            ],
        ),
    ],
    ids=[
        "two-elements",
        "shifted",
        "shifted-gains",
        "two-kinds",
        "new-statement",
        "gains",
        "versions",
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


@_BOTH_ORDERS
def test_two_entries_of_one_field_keep_the_first_and_say_so(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, swap: bool
) -> None:
    claims = [_OTHER, _CLAIM] if swap else [_CLAIM, _OTHER]
    with caplog.at_level(logging.WARNING, logger="pitloom.assemble.spdx3"):
        merged = _merged(
            tmp_path, *(_document((1, "P", _fields(a=claim))) for claim in claims)
        )
    assert _said(merged) == _expect(("P", _fields(a=claims[0])))
    (message,) = caplog.messages
    assert "Annotation-1: statement key 'a' differs" in message


def test_two_other_statements_of_one_id_still_conflict(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """With one numbering an id says that two are one."""
    with caplog.at_level(logging.WARNING, logger="pitloom.assemble.spdx3"):
        merged = _merged(
            tmp_path,
            _document((1, "P", "one"), (2, "Q", '["no schema"]')),
            _document((1, "P", "two"), (2, "Q", '{"schema": 1}')),
        )
    kept = [text for _, _, text in _statements(merged)]
    assert kept == ["one", '["no schema"]']
    assert ["statement differs" in m for m in caplog.messages] == [True, True]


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
