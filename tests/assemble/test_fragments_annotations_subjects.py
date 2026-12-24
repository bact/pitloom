# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a merged Annotation is about, by whom, when its subject is folded,
renamed or the document's own
(:mod:`pitloom.assemble.spdx3._fragments_annotations`).

See also: tests/assemble/test_fragments_annotations.py (the statements).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.config import FragmentConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import write_fragment
from tests.assemble.test_fragments_annotations import (
    _BOTH_ORDERS,
    _NS,
    _document,
    _expect,
    _merged,
    _note,
    _said,
    _statements,
)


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


@_BOTH_ORDERS
def test_a_held_subject_is_read_in_its_own_document(tmp_path: Path, swap: bool) -> None:
    """The second SBOM's file ``a`` is the first's ``b`` by digest: what each
    says of its ``a`` is of two files."""
    documents = []
    for files in ({"a": "1", "b": "2"}, {"a": "2"}):
        document = _document((1, "a", _note("s")))
        for name, digest in files.items():
            document["@graph"].append(
                {
                    "type": "software_File",
                    "spdxId": f"{_NS}#{name}",
                    "name": name,
                    "creationInfo": "_:ci",
                    "verifiedUsing": [
                        {
                            "type": "Hash",
                            "algorithm": "sha256",
                            "hashValue": digest * 64,
                        }
                    ],
                }
            )
        documents.append(document)
    merged = _merged(tmp_path, *(documents[::-1] if swap else documents))
    made = ("unification", "conflict")  # the merge's own records
    notes = [s for i, s, _ in _statements(merged) if not any(m in i for m in made)]
    assert len(set(notes)) == len(notes) == 2


@_BOTH_ORDERS
def test_the_equal_statements_of_two_agents_are_two(tmp_path: Path, swap: bool) -> None:
    first = _document((1, "P", _note("ok")))
    second = _document((1, "Q", _note("q")), (2, "P", _note("ok")))
    second["@graph"][0]["createdBy"] = [f"{_NS}#Bob"]
    second["@graph"].append(
        {
            "type": "Person",
            "spdxId": f"{_NS}#Bob",
            "name": "Bob",
            "creationInfo": "_:ci",
        }
    )
    merged = _merged(tmp_path, *((second, first) if swap else (first, second)))
    assert _said(merged) == _expect(
        ("P", _note("ok")), ("P", _note("ok")), ("Q", _note("q"))
    )


@_BOTH_ORDERS
def test_an_annotation_about_an_annotation_follows_it(
    tmp_path: Path, swap: bool
) -> None:
    """``#1`` is about ``#2``, which is another statement in each SBOM."""
    documents = [
        _document((1, "Annotation-2", _note("ok")), (2, element, _note(element)))
        for element in "PQ"
    ]
    merged = _merged(tmp_path, *(documents[::-1] if swap else documents))
    statements = _statements(merged)
    about = {i: s for i, s, text in statements if text == _note("ok")}
    said = {i: s for i, s, text in statements if text != _note("ok")}
    assert sorted(said.values()) == ["P", "Q"]
    assert sorted(about.values()) == sorted(said)


def test_two_annotations_about_each_other_end(tmp_path: Path) -> None:
    loop = _document((1, "Annotation-2", _note("a")), (2, "Annotation-1", _note("b")))
    assert len(_said(_merged(tmp_path, loop, loop))) == 2


def test_only_a_renumbered_namespace_is_read_by_statement(tmp_path: Path) -> None:
    """A fragment with elements of two documents, one of them renumbered."""
    other = "https://example.org/other"
    first = _document((1, "P", _note("p")))
    first["@graph"] += _document((1, "P", _note("o")), ns=other)["@graph"][2:]
    second = _document((1, "Q", _note("q")))
    extra = _document((2, "P", _note("o")), ns=other)["@graph"][2:]
    extra[-1]["subject"] = f"{other}#P"
    second["@graph"] += extra
    # The same statement about the other document's P, in this namespace.
    second["@graph"].append(
        {**extra[-1], "spdxId": f"{_NS}#Annotation-2", "creationInfo": "_:ci"}
    )
    assert _said(_merged(tmp_path, first, second)) == _expect(
        ("P", _note("p")), ("Q", _note("q")), *[("P", _note("o"))] * 3
    )


def test_an_id_an_element_of_another_type_holds_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    first, second = _document(), _document((1, "P", _note("p")))
    first["@graph"].append(
        {
            "type": "software_Package",
            "spdxId": f"{_NS}#Annotation-1",
            "name": "x",
            "creationInfo": "_:ci",
        }
    )
    with caplog.at_level(logging.WARNING, logger="pitloom.assemble.spdx3"):
        merged = _merged(tmp_path, first, second)
    assert _said(merged) == _expect(("P", _note("p")))
    (message,) = caplog.messages
    assert "id held by a 'software_Package'" in message


def _project(annotated: str) -> Spdx3JsonExporter:
    """A document with the model or package *annotated* and one Annotation."""
    created = spdx3.CreationInfo(
        _id="_:base",
        specVersion="3.0.1",
        created=datetime(2026, 1, 1, tzinfo=timezone.utc),
        createdBy=[f"{_NS}#A"],
    )
    base = Spdx3JsonExporter()
    base.add_document(
        spdx3.SpdxDocument(spdxId=_NS, creationInfo=created, rootElement=[f"{_NS}#P"])
    )
    package = getattr(spdx3, annotated)(
        spdxId=f"{_NS}#P", name="P", creationInfo=created
    )
    package.verifiedUsing = [
        spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue="a" * 64)
    ]
    base.object_set.add(package)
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
    return base


_PINNED = "https://example.org/pinned"


@pytest.mark.parametrize("pinned", [False, True], ids=["own-id", "promoted"])
@pytest.mark.parametrize(
    ("annotated", "times"), [("ai_AIPackage", 2), ("software_Package", 1)]
)
def test_a_projects_own_statement_and_a_renumbered_fragments(
    tmp_path: Path, annotated: str, times: int, pinned: bool
) -> None:
    """About a model of the document, whose generated values a fragment may
    replace, a fragment's equal statement stays its own, also when the
    fragment gives the model a pinned id; about another element it is one."""
    base = _project(annotated)
    fragment = _document((1, "Q", _note("q")), (2, "P", _note("p")))
    subject = f"{_PINNED}#P" if pinned else f"{_NS}#P"
    for element in fragment["@graph"]:
        if element.get("name") == "P":
            element |= {
                "type": annotated,
                "spdxId": subject,
                "verifiedUsing": [
                    {"type": "Hash", "algorithm": "sha256", "hashValue": "a" * 64}
                ],
            }
        elif element["type"] == "Relationship":
            element["from"] = subject
        elif element.get("spdxId") == f"{_NS}#Annotation-2":
            element["subject"] = subject
    write_fragment(tmp_path / "f.json", fragment)
    paths = ["f.json"]
    if pinned:  # more fragments than the base's namespace has
        for number in range(3):
            paths.append(f"{number}.json")
            other = _document(ns=f"https://example.org/{number}")
            other["@graph"][2]["spdxId"] = f"{_PINNED}#X"
            del other["@graph"][4]
            write_fragment(tmp_path / paths[-1], other)
    merge_fragments(tmp_path, [FragmentConfig(path=p) for p in paths], base)
    graph = json.loads(base.to_json())["@graph"]
    (model,) = [e for e in graph if e.get("name") == "P" and "verifiedUsing" in e]
    assert model["spdxId"] == subject
    said = [t for _, _, t in _statements(base.to_json()) if t == _note("p")]
    assert len(said) == times


def test_an_earlier_fragments_model_is_not_the_documents_own(tmp_path: Path) -> None:
    documents = [
        _document((1, "P", _note("p"))),
        _document((1, "Q", _note("q")), (2, "P", _note("p"))),
    ]
    for document in documents:
        for element in document["@graph"]:
            if element["type"] == "software_Package":
                element["type"] = "ai_AIPackage"
    assert _said(_merged(tmp_path, *documents)) == _expect(
        ("P", _note("p")), ("Q", _note("q"))
    )
