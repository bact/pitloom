# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two relationships of the type ``other``: one statement only when their
texts (comment, name, ...) and lists (externalRef, ...) are equal too, else
both kept and no comment joined; in a merge (library and CLI, both file orders), in a
project build with a fragment and in one build.

See also: tests/assemble/test_fragments_relationships.py (the rule for
every type), tests/assemble/test_fragments_relationships_unsaid.py (what
says nothing, and notes) and :mod:`pitloom.assemble.spdx3._fragments_relationships`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._document_finish import finish_built_document
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import fragment_graph
from tests.assemble.embed_surfaces_shared import demo_project
from tests.assemble.test_fragments_relationships import (
    _BASE,
    _FRAG,
    _KEPT,
    _MERGES,
    _OTHER,
    _PROJECT_SURFACES,
    _annotation,
    _base,
    _coded,
    _edge,
    _merged,
    _note,
    _relationships,
    _same,
)

pytestmark = pytest.mark.platform

_THIRD = f"{_FRAG}#Relationship-10"
_A = "distilled from"
_B = "weight match: sharesWeightsWith"
#: A source outcome's line, which a fold keeps once however often it is given.
_LINE = "Source outcome/1: Source: a | Kind: card | Outcome: failed | Reason: r"
_REF = {"type": "ExternalRef", "locator": ["https://example.org/a"]}
_REF_B = _REF | {"locator": ["https://example.org/b"]}
_ID = {
    "type": "ExternalIdentifier",
    "externalIdentifierType": "other",
    "identifier": "i",
}
_HASH = {"type": "Hash", "algorithm": "sha256", "hashValue": "a" * 64}
_SAID = ("comment", "name", "description", "summary", "completeness")


def _extension(kind: Any, of: str = "E") -> dict[str, Any]:
    """An extension of a type the bindings do not know."""
    return {"type": f"https://example.org/{of}", "https://example.org/kind": kind}


def _other(spdx_id: str, **extra: Any) -> dict[str, Any]:
    return _edge(spdx_id, relationshipType="other", **extra)


def _statements(sbom: str) -> list[tuple[str, dict[str, Any]]]:
    return [
        (e["spdxId"], {k: e[k] for k in _SAID if k in e}) for e in _relationships(sbom)
    ]


@pytest.fixture(autouse=True, name="_pinned")
def pinned_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")


@pytest.mark.parametrize("surface", sorted(_MERGES))
def test_two_comments_of_other_are_two_statements(
    surface: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fragment = fragment_graph([_other(_OTHER, comment=_B)], _FRAG)
    with caplog.at_level(logging.INFO):
        outputs = _merged(
            tmp_path,
            _base(_other(_KEPT, comment=_A)),
            fragment,
            monkeypatch,
            surface,
        )
    assert _statements(_same(outputs)) == [
        (_KEPT, {"comment": _A}),
        (_OTHER, {"comment": _B}),
    ]
    line = (
        f"Merge: ELEMENT={_KEPT}: relationship also stated as {_OTHER} with "
        "another comment; both kept"
    )
    said = _coded(caplog)
    assert len(said) == 2  # once per input order
    assert all(text.startswith(line) for text in said)


@pytest.mark.parametrize(
    ("first", "second", "differs"),
    [
        pytest.param({"comment": _A}, {}, "comment", id="base-comment-only"),
        pytest.param({}, {"comment": _A}, "comment", id="fragment-comment-only"),
        pytest.param({"name": "n"}, {}, "name", id="name-one-side"),
        pytest.param(
            {"comment": _A, "description": "d"},
            {"comment": _A, "description": "e"},
            "description",
            id="description",
        ),
        pytest.param({}, {"summary": "s"}, "summary", id="summary-one-side"),
        pytest.param(
            {"comment": _A, "completeness": "complete"},
            {"comment": _A, "completeness": "incomplete"},
            "completeness",
            id="completeness",
        ),
        pytest.param(
            {"description": "d"}, {}, "description", id="description-one-side"
        ),
        pytest.param({"comment": _A}, {"comment": f"{_A} "}, "comment", id="space"),
        pytest.param({"externalRef": [_REF]}, {}, "externalRef", id="ref-one-side"),
        pytest.param(
            {"externalRef": [_REF]}, {"externalRef": [_REF_B]}, "externalRef", id="ref"
        ),
        pytest.param({}, {"externalIdentifier": [_ID]}, "externalIdentifier", id="id"),
        pytest.param({"verifiedUsing": [_HASH]}, {}, "verifiedUsing", id="hash"),
        pytest.param(
            {"extension": [_extension("distilled")]},
            {"extension": [_extension("teacher")]},
            "extension",
            id="extension-value",
        ),
        pytest.param(
            {"extension": [_extension("x")]},
            {"extension": [_extension("x", "F")]},
            "extension",
            id="extension-type",
        ),
        pytest.param(
            {"externalRef": [_REF, _REF_B], "extension": [_extension("x")]},
            {"externalRef": [_REF_B, _REF], "extension": [_extension("x")]},
            None,
            id="equal-lists-in-another-order",
        ),
        pytest.param(
            {"extension": [_extension("x")]},
            {"extension": [_extension(["x"])]},
            None,
            id="one-value-and-a-list-of-it",
        ),
        pytest.param(
            {"extension": [_extension(["x", "y"])]},
            {"extension": [_extension(["y", "x"])]},
            None,
            id="values-in-another-order",
        ),
        pytest.param({"comment": _A}, {"comment": _A}, None, id="equal-comment"),
        pytest.param(
            {"comment": _A, "name": ""}, {"comment": _A}, None, id="empty-is-absent"
        ),
        pytest.param(
            {"comment": _A, "completeness": "noAssertion"},
            {"comment": _A, "completeness": "complete"},
            None,
            id="no-assertion-yields",
        ),
        pytest.param(
            {"comment": _LINE},
            {"comment": f"{_LINE}\n{_LINE}"},
            None,
            id="one-comment-form",
        ),
        pytest.param(
            {"comment": f"{_LINE}\n{_LINE}"},
            {"comment": _LINE},
            None,
            id="one-comment-form-swapped",
        ),
    ],
)
def test_what_makes_two_other_statements_one(
    first: dict[str, Any],
    second: dict[str, Any],
    differs: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fragment = fragment_graph([_other(_OTHER, **second)], _FRAG)
    with caplog.at_level(logging.INFO):
        outputs = _merged(
            tmp_path, _base(_other(_KEPT, **first)), fragment, monkeypatch
        )
    ids = [e["spdxId"] for e in _relationships(_same(outputs))]
    if differs is None:
        assert ids == [_KEPT]
        assert not _coded(caplog)
    else:
        assert ids == [_KEPT, _OTHER]
        assert all(f"another {differs}; both kept" in t for t in _coded(caplog))
        assert len(_coded(caplog)) == 2


@pytest.mark.parametrize(
    ("comments", "expected"),
    [
        pytest.param((_A, _B, _B), [(_KEPT, _A), (_OTHER, _B)], id="later-two-equal"),
        pytest.param(
            (_B, _A, _B), [(_KEPT, _B), (_OTHER, _A)], id="first-and-last-equal"
        ),
        pytest.param((_LINE, _LINE, _LINE), [(_KEPT, _LINE)], id="all-equal"),
    ],
)
@pytest.mark.parametrize("swapped", [False, True], ids=["in-order", "swapped"])
def test_three_other_statements(
    comments: tuple[str, str, str],
    expected: list[tuple[str, str]],
    swapped: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first, second, third = comments
    edges = [_other(_OTHER, comment=second), _other(_THIRD, comment=third)]
    fragment = fragment_graph(edges[::-1] if swapped else edges, _FRAG)
    outputs = _merged(
        tmp_path, _base(_other(_KEPT, comment=first)), fragment, monkeypatch
    )
    # Natural order: Relationship-9 before Relationship-10.
    assert [(e["spdxId"], e["comment"]) for e in _relationships(_same(outputs))] == (
        sorted(expected)
    )


@pytest.mark.parametrize("surface", sorted(_PROJECT_SURFACES))
def test_a_project_fragment_keeps_two_other_statements_apart(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    models = [
        {"type": "ai_AIPackage", "spdxId": e, "name": e[-4:]}
        for e in (f"{_FRAG}#model", f"{_FRAG}#base")
    ]
    ends = {"from": models[0]["spdxId"], "to": [models[1]["spdxId"]]}
    edges = [
        _other(_KEPT, comment=_A, **ends),
        _other(_OTHER, comment=_B, **ends),
        _other(_THIRD, comment=_B, **ends),
    ]
    project = demo_project(
        tmp_path, '\n[tool.pitloom.fragment]\nfiles = ["frag.spdx3.json"]\n'
    )
    (project / "frag.spdx3.json").write_text(
        json.dumps(fragment_graph([*models, *edges], _FRAG)), encoding="utf-8"
    )
    sbom = _PROJECT_SURFACES[surface](tmp_path, project, monkeypatch)
    got = [
        e["comment"] for e in _relationships(sbom) if e["relationshipType"] == "other"
    ]
    assert sorted(got) == [_A, _B]


def test_one_build_keeps_two_other_statements_apart(
    caplog: pytest.LogCaptureFixture,
) -> None:
    doc = "https://example.org/doc#"
    exporter = Spdx3JsonExporter()
    for n, comment in ((1, _A), (2, _B), (3, _B), (4, None)):
        edge = spdx3.Relationship(
            spdxId=f"{doc}Relationship-{n}",
            from_=f"{doc}model",
            to=[f"{doc}base"],
            relationshipType=spdx3.RelationshipType.other,
        )
        if comment is not None:
            edge.comment = comment
        exporter.add_relationship(edge)
    with caplog.at_level(logging.INFO):
        finish_built_document(exporter)
    edges = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Relationship)
    ]
    assert sorted((str(e.spdxId)[-1], e.comment) for e in edges) == [
        ("1", _A),
        ("2", _B),
        ("4", None),
    ]
    assert _coded(caplog) == [
        f"ELEMENT={doc}Relationship-1: relationship also stated as "
        f"{doc}Relationship-{n} with another comment; both kept"
        for n in (2, 4)
    ]


def test_an_annotation_on_one_side_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fragment = fragment_graph([_other(_OTHER, comment=_A), _note(_OTHER)], _FRAG)
    base = _base(_other(_KEPT, comment=_A))
    sbom = _same(_merged(tmp_path, base, fragment, monkeypatch))
    assert _statements(sbom) == [(_KEPT, {"comment": _A})]
    assert _annotation(sbom)["subject"] == _KEPT


def test_a_union_keeps_both_extensions_of_an_unknown_type(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another type than ``other`` still unites its lists; an extension the
    bindings do not know is told apart by its type and its properties."""
    held = [_extension("x"), _extension("y"), _extension("x", "F")]
    fragment = fragment_graph([_edge(_OTHER, extension=held)], _FRAG)
    base = _base(_edge(_KEPT, extension=held[:1]))
    (edge,) = _relationships(_same(_merged(tmp_path, base, fragment, monkeypatch)))
    kinds = [(e["type"][-1], e["https://example.org/kind"]) for e in edge["extension"]]
    assert kinds == [("E", ["x"]), ("E", ["y"]), ("F", ["x"])]


def test_a_line_names_only_relationships_the_document_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Two edges on a folded edge are compared again once re-pointed: the
    pair of an earlier pass, one id of which is gone, is not said."""

    def on(number: int, end: str, comment: str) -> dict[str, Any]:
        ends = {"from": end, "to": [f"{_BASE}#base"]}
        return _other(f"{_FRAG}#Relationship-{number}", comment=comment, **ends)

    edges = [_edge(_OTHER), on(11, _KEPT, "a"), on(14, _KEPT, "b"), on(12, _OTHER, "b")]
    fragment = fragment_graph(edges, _FRAG)
    with caplog.at_level(logging.INFO):
        sbom = _same(_merged(tmp_path, _base(_edge(_KEPT)), fragment, monkeypatch))
    ids = {e["spdxId"] for e in _relationships(sbom)}
    assert ids == {_KEPT, *(f"{_FRAG}#Relationship-{n}" for n in (11, 12))}
    said = _coded(caplog)
    assert len(said) == 2  # once per input order
    assert all("Relationship-12 with another comment" in line for line in said)


@pytest.mark.parametrize("rel_type", ["other", "dependsOn"])
@pytest.mark.parametrize(
    "value",
    ["NaN", [], ["x"], "x", 1, True, 1.5],
    ids=["nan", "empty", "list", "text", "int", "bool", "float"],
)
def test_merging_the_output_again_adds_nothing(
    value: Any, rel_type: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bindings read ``NaN`` as a float, which does not equal itself,
    and leave an empty list out of what they write."""
    said = {"relationshipType": rel_type, "extension": [_extension(value)]}
    fragment = fragment_graph([_edge(_OTHER, **said)], _FRAG)
    first = _same(_merged(tmp_path, _base(_edge(_KEPT, **said)), fragment, monkeypatch))
    (tmp_path / "again").mkdir()
    again = _merged(tmp_path / "again", json.loads(first), fragment, monkeypatch)
    for sbom in again.values():
        (edge,) = _relationships(sbom)
        assert len(edge["extension"]) == 1


def test_an_object_in_an_extension_is_refused_by_what_it_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bindings write no nested object: the merge fails with their line,
    not with one of the comparison."""
    fragment = fragment_graph([_edge(_OTHER, extension=[_extension({"a": 1})])], _FRAG)
    base = _base(_edge(_KEPT, extension=[_extension("a")]))
    with pytest.raises(TypeError, match="Unsupported serialized type"):
        _merged(tmp_path, base, fragment, monkeypatch)
