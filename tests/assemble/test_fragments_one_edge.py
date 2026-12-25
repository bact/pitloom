# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two relationships of one id that are not one: two SBOMs can number theirs
differently. Each stays, with what is said of it, once.

See also: tests/assemble/test_fragments_lifecycle.py (one edge stated twice).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom
from tests._license_graph import fragment_graph
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform  # files written, read and merged

_BASE = "https://example.org/base"
_FRAG = "https://example.org/frag"
_ID = f"{_BASE}#Relationship-1"
_ID2 = f"{_BASE}#Relationship-2"
_SCOPED = "LifecycleScopedRelationship"


def _edge(scope: str | None = "", **extra: Any) -> dict[str, Any]:
    """A plain ``dependsOn``; a scoped one with a *scope*, or ``None``."""
    edge: dict[str, Any] = {
        "type": "Relationship" if scope == "" else _SCOPED,
        "spdxId": _ID,
        "from": f"{_BASE}#a",
        "to": [f"{_BASE}#b"],
        "relationshipType": "dependsOn",
    }
    return edge | ({"scope": scope} if scope else {}) | extra


def _document(namespace: str, *elements: dict[str, Any]) -> dict[str, Any]:
    packages = [
        {"type": "software_Package", "spdxId": f"{_BASE}#{n}", "name": n} for n in "abc"
    ]
    licences = [
        {
            "type": "simplelicensing_LicenseExpression",
            "spdxId": f"{_BASE}#{name}",
            "simplelicensing_licenseExpression": name,
        }
        for name in ("MIT", "ISC")
    ]
    return fragment_graph([*packages, *licences, *elements], namespace)


def _merge(folder: Path, *documents: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The elements of the valid merge of *documents*, in that order, by id."""
    folder.mkdir()
    for at, document in enumerate(documents):
        (folder / f"{at}.json").write_text(json.dumps(document), encoding="utf-8")
    merged = generate_merged_sbom(folder)
    (folder.parent / "merged.json").write_text(merged, encoding="utf-8")
    assert_spdx3_valid(folder.parent / "merged.json")
    return {e["spdxId"]: e for e in json.loads(merged)["@graph"] if "spdxId" in e}


def _facts(edge: dict[str, Any]) -> tuple[Any, ...]:
    return edge["from"], edge["relationshipType"], tuple(edge["to"]), edge.get("scope")


_OTHERS: dict[str, tuple[dict[str, Any], dict[str, Any], str]] = {
    "to": (_edge("runtime"), _edge("runtime", to=[f"{_BASE}#c"]), "to"),
    "from": (_edge(None), _edge(None, **{"from": f"{_BASE}#c"}), "from"),
    "type": (
        _edge(""),
        _edge("", relationshipType="hasOptionalDependency"),
        "relationshipType",
    ),
    "completeness": (
        _edge("", completeness="complete"),
        _edge("runtime"),
        "completeness",
    ),
    "scope": (_edge("runtime"), _edge("build"), "scope"),
    "no-dependency": (
        _edge("", relationshipType="contains"),
        _edge("", relationshipType="generates"),
        "relationshipType",
    ),
    "class": (
        _edge("runtime"),
        _edge("", relationshipType="contains"),
        "relationshipType",
    ),
    "base-model": (
        _edge("", relationshipType="descendantOf"),
        _edge("", relationshipType="descendantOf", to=[f"{_BASE}#c"]),
        "to",
    ),
    "licence": (
        _edge("", relationshipType="hasDeclaredLicense", to=[f"{_BASE}#MIT"]),
        _edge("", relationshipType="hasDeclaredLicense", to=[f"{_BASE}#ISC"]),
        "to",
    ),
}


def _stated(name: str, edge: dict[str, Any]) -> dict[str, Any]:
    """The document *name* of *edge*, a note on it and an edge that ends in it."""
    note = {
        "type": "Annotation",
        "spdxId": f"{_FRAG}{name}#Annotation-1",
        "annotationType": "other",
        "subject": _ID,
        "statement": name,
    }
    of_it = {
        "type": "Relationship",
        "spdxId": f"{_FRAG}{name}#of-it",
        "from": f"{_BASE}#a",
        "relationshipType": "affects",
        "to": [_ID],
    }
    return _document(f"{_FRAG}{name}", edge, note, of_it)


def _said_of(merged: dict[str, dict[str, Any]]) -> list[tuple[Any, ...]]:
    """Each edge that *merged* says something of, by each way it does."""
    return sorted(
        [
            (e["statement"], _facts(merged[e["subject"]]))
            for e in merged.values()
            if e.get("statement") in ("one", "two")
        ]
        + [
            (key.removeprefix(_FRAG), _facts(merged[e["to"][0]]))
            for key, e in merged.items()
            if e.get("relationshipType") == "affects"
        ],
        key=str,
    )


@pytest.mark.parametrize("flip", [False, True], ids=["in-order", "reversed"])
@pytest.mark.parametrize("case", list(_OTHERS))
def test_two_edges_of_one_id_stay_two(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], case: str, flip: bool
) -> None:
    """What is said of each, and what each is an end of, stays with it, also
    when the merge is merged again with one of the two."""
    first, second, prop = _OTHERS[case]
    documents = [_stated("one", first), _stated("two", second)]
    want = sorted(
        (key, _facts(edge))
        for name, edge in (("one", first), ("two", second))
        for key in (name, f"{name}#of-it")
    )
    if flip:
        documents.reverse()
    capfd.readouterr()
    merged = _merge(tmp_path / "1", *documents)
    said = capfd.readouterr().err
    assert said.count(f"with another {prop}; both kept") == 1
    assert set(re.findall(r"https://\S+#[\w-]*Relationship-\d+", said)) <= set(merged)
    document = json.loads((tmp_path / "merged.json").read_text(encoding="utf-8"))
    again = _merge(tmp_path / "2", document, documents[1])
    assert "both kept" not in capfd.readouterr().err
    for elements in (merged, again):
        assert _said_of(elements) == sorted(want, key=str)
        assert sum("relationshipType" in e for e in elements.values()) == 4


def test_the_edges_of_two_files_are_renamed_once(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """The second and third file state two edges under the ids of the first's."""
    ids = [_ID, _ID2]
    ends = [[f"{_BASE}#b"], [f"{_BASE}#c"]]
    optional = [
        _edge("", relationshipType="hasOptionalDependency", spdxId=i, to=to)
        for i, to in zip(ids, ends, strict=True)
    ]
    again = [edge | {"type": _SCOPED, "comment": "why"} for edge in optional]
    documents = [
        _document(_BASE, _edge("runtime"), _edge("build", spdxId=ids[1], to=ends[1])),
        _document(_FRAG, *optional),
        _document(f"{_FRAG}2", *again),
    ]
    merged = _merge(tmp_path / "1", *documents)
    edges = [e for e in merged.values() if "relationshipType" in e]
    assert len(edges) == 4
    assert [e.get("comment") for e in edges if e["spdxId"] not in ids] == ["why"] * 2
    assert capfd.readouterr().err.count("both kept") == 2


@pytest.mark.parametrize("statements", [("one", "one"), ("one", "two")])
def test_two_others_of_one_id_and_other_types_stay_apart(
    tmp_path: Path, statements: tuple[str, str]
) -> None:
    """The type ``other`` does not say what it is: an equal one of another id
    is no evidence for the merge to fold on here."""
    others = [_edge("", relationshipType="other", comment=text) for text in statements]
    merged = _merge(
        tmp_path / "1",
        _document(_BASE, _edge("", relationshipType="contains")),
        *(_document(f"{_FRAG}{n}", other) for n, other in enumerate(others)),
    )
    found = [
        e["comment"] for e in merged.values() if e.get("relationshipType") == "other"
    ]
    assert sorted(found) == sorted(set(statements))


def _note(at: int, subject: str, text: str) -> dict[str, Any]:
    return {
        "type": "Annotation",
        "spdxId": f"{_FRAG}#Annotation-{at}",
        "annotationType": "other",
        "subject": subject,
        "statement": text,
    }


def _noted(merged: dict[str, dict[str, Any]], prop: str) -> list[tuple[str, Any]]:
    """Each note on an edge of *merged*, with the *prop* of that edge."""
    return sorted(
        (e["statement"], merged[e["subject"]].get(prop))
        for e in merged.values()
        if "relationshipType" in merged.get(e.get("subject", ""), {})
    )


@pytest.mark.parametrize("flip", [False, True], ids=["in-order", "reversed"])
@pytest.mark.parametrize("later", ["by-id", "by-find"])
def test_two_edges_of_a_file_are_not_folded_into_one(
    tmp_path: Path, later: str, flip: bool
) -> None:
    """Both restate an edge of the other file, and conflict with each other."""
    to_c = {"to": [f"{_BASE}#c"]}
    held = [_edge("runtime"), _edge("runtime", spdxId=_ID2, **to_c)]
    second = _ID2
    if later == "by-find":
        second = f"{_BASE}#Relationship-3"
        held.append(_edge("build", spdxId=second))
    stated = [
        _edge("runtime", completeness="complete", **to_c),
        _edge("runtime", completeness="incomplete", spdxId=second, **to_c),
    ]
    notes = [_note(1, _ID, "complete"), _note(2, second, "incomplete")]
    documents = [_document(_BASE, *held), _document(_FRAG, *stated, *notes)]
    if flip:
        documents.reverse()
    merged = _merge(tmp_path / "1", *documents)
    assert _noted(merged, "completeness") == [
        ("complete", "complete"),
        ("incomplete", "incomplete"),
    ]


@pytest.mark.parametrize("flip", [False, True], ids=["in-order", "reversed"])
def test_two_files_that_number_the_same_edges_otherwise_are_one(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], flip: bool
) -> None:
    """Edges of two classes share one count; each keeps its one note."""
    documents = [
        _document(
            namespace,
            _edge("", relationshipType="contains", spdxId=contains),
            _edge(None, spdxId=depends),
            _note(1, contains, "contains"),
            _note(2, depends, "dependsOn"),
        )
        for namespace, contains, depends in ((_BASE, _ID, _ID2), (_FRAG, _ID2, _ID))
    ]
    if flip:
        documents.reverse()
    merged = _merge(tmp_path / "1", *documents)
    assert sum("relationshipType" in e for e in merged.values()) == 2
    assert _noted(merged, "relationshipType") == [
        ("contains", "contains"),
        ("dependsOn", "dependsOn"),
    ]
    assert "conflict" not in capfd.readouterr().err


def test_no_line_names_an_edge_that_is_folded_later(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """The edge with no scope gets a new id, then is the one that has one."""
    to_c = {"to": [f"{_BASE}#c"]}
    merged = _merge(
        tmp_path / "1",
        _document(_BASE, _edge("runtime"), _edge("runtime", spdxId=_ID2, **to_c)),
        _document(_FRAG, _edge(None, **to_c)),
    )
    assert [key for key, e in merged.items() if "relationshipType" in e] == [_ID, _ID2]
    assert "both kept" not in capfd.readouterr().err


@pytest.mark.parametrize("outer", ["Relationship-0", "Relationship-9"])
def test_an_edge_of_an_edge_names_the_one_its_file_does(
    tmp_path: Path, outer: str
) -> None:
    """Also when its id sorts first."""
    of_it = _edge(
        None, relationshipType="hasRequirement", spdxId=f"{_BASE}#{outer}", to=[_ID]
    )
    merged = _merge(
        tmp_path / "1",
        _document(_BASE, _edge("runtime"), of_it),
        _document(_FRAG, _edge("runtime", to=[f"{_BASE}#c"]), of_it),
    )
    named = [
        [merged[end]["to"] for end in e["to"]]
        for e in merged.values()
        if e.get("relationshipType") == "hasRequirement"
    ]
    assert sorted(named) == [[[f"{_BASE}#b"]], [[f"{_BASE}#c"]]]


@pytest.mark.parametrize("held", ["folded", "kept", "replaced"])
def test_the_line_names_what_the_edges_are_in_the_end(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], held: str
) -> None:
    """An edge that is *folded* into the renamed one is not said to be kept
    beside it; one *replaced* by an equal edge of a lower id is said by that."""
    base = "https://zzz.example/base"  # after the ids that a merge gives
    ids = {name: f"{base}#Relationship-{n}" for name, n in (("one", 1), ("low", 0))}
    if held == "replaced":
        documents = [
            [_edge("runtime", spdxId=ids["one"])],
            [_edge("build", spdxId=ids["one"])],
            [_edge("runtime", spdxId=ids["low"])],
        ]
    else:
        whole = {"completeness": "complete"}
        other = {} if held == "folded" else {"scope": "build"}
        documents = [
            [_edge(None, spdxId=ids["one"], **whole)],
            [_edge("runtime", spdxId=ids["one"])],
            [_edge("runtime", spdxId=f"{base}#Relationship-4", **whole) | other],
        ]
    merged = _merge(
        tmp_path / "1",
        *(_document(f"{base}{n}", *edges) for n, edges in enumerate(documents)),
    )
    edges = {key for key, e in merged.items() if "relationshipType" in e}
    said = [
        re.findall(r"https://\S+#[\w-]*Relationship-\d+", line)
        for line in capfd.readouterr().err.splitlines()
        if "both kept" in line
    ]
    if held == "folded":
        assert (len(edges), said) == (1, [])
        return
    assert all(len(set(pair)) == 2 and set(pair) <= edges for pair in said)
    assert len(said) == 1
    assert (ids["low"] in said[0]) is (held == "replaced")


def test_a_pair_that_the_fold_keeps_apart_is_said_once(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """Two edges of one id name two edges that are one in the end: what is
    left to differ is their completeness."""
    documents = []
    for value, inner in (("complete", "Relationship-5"), ("incomplete", "R-6")):
        outer = _edge(
            None,
            relationshipType="hasRequirement",
            to=[f"{_BASE}#{inner}"],
            completeness=value,
        )
        edges = outer, _edge(None, spdxId=f"{_BASE}#{inner}")
        documents.append(_document(f"{_FRAG}{value}", *edges))
    merged = _merge(tmp_path / "1", *documents)
    assert sum("relationshipType" in e for e in merged.values()) == 3
    said = re.findall(r"with another (\w+); both kept", capfd.readouterr().err)
    assert said == ["completeness"]
