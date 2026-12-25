# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two relationships of the type ``other`` whose texts and lists are equal:
two statements when neither says what it is, or when the notes on them
(``Annotation``) do not say the same; merged in both file orders.

See also: tests/assemble/test_fragments_relationships_other.py (the texts
and lists) and :mod:`pitloom.assemble.spdx3._fragments_relationships_other`.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3 import _fragments_relationships as relationships
from pitloom.core.claim import SCHEMA_BASE
from pitloom.messages.fragment_merges import (
    RELATIONSHIP_NOTES,
    RELATIONSHIP_UNSAID,
    say_relationship_both_kept,
)
from tests._license_graph import fragment_graph
from tests.assemble.test_fragments_relationships import (
    _FRAG,
    _KEPT,
    _MERGES,
    _OTHER,
    _base,
    _coded,
    _edge,
    _merged,
    _relationships,
    _same,
)

pytestmark = pytest.mark.platform

_THIRD = f"{_FRAG}#Relationship-10"
_UNSAID = "neither says what it is; both kept"
_NOTES = "the Annotations of the two differ; both kept"
_JSON = {"contentType": "application/json"}


def _other(spdx_id: str, **extra: Any) -> dict[str, Any]:
    return _edge(spdx_id, relationshipType="other", **extra)


def _on(subject: str, number: int, **said: Any) -> dict[str, Any]:
    note = {"type": "Annotation", "annotationType": "other", "subject": subject}
    return note | {"spdxId": f"{subject}-note-{number}"} | said


def _record(schema: str, **data: Any) -> dict[str, Any]:
    return _JSON | {"statement": json.dumps({"schema": schema} | data)}


def _ref(number: int) -> dict[str, Any]:
    return {"type": "ExternalRef", "locator": [f"https://h.example/{number}"]}


def _ids(sbom: str) -> list[str]:
    return [e["spdxId"] for e in _relationships(sbom)]


def _subjects(sbom: str) -> dict[str, str]:
    graph = json.loads(sbom)["@graph"]
    return {
        e["spdxId"]: e["subject"]
        for e in graph
        if e["type"] == "Annotation" and "-note-" in e["spdxId"]
    }


@pytest.fixture(autouse=True, name="_pinned")
def pinned_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")


@pytest.mark.parametrize(
    ("first", "second"),
    [({}, {}), ({"comment": ""}, {}), ({"completeness": "complete"}, {})],
    ids=["nothing", "empty", "completeness-alone"],
)
@pytest.mark.parametrize("surface", sorted(_MERGES))
def test_two_that_do_not_say_what_they_are_are_two(
    surface: str,
    first: dict[str, Any],
    second: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fragment = fragment_graph([_other(_OTHER, **second)], _FRAG)
    base = _base(_other(_KEPT, **first))
    with caplog.at_level(logging.INFO):
        sbom = _same(_merged(tmp_path, base, fragment, monkeypatch, surface))
    assert _ids(sbom) == [_KEPT, _OTHER]
    line = (
        f"Merge: ELEMENT={_KEPT}: relationship of the type other also stated as "
        f"{_OTHER}; {_UNSAID}"
    )
    assert [text.startswith(line) for text in _coded(caplog)] == [True, True]


def test_one_that_says_nothing_is_still_itself_when_merged_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fragment = fragment_graph([_other(_OTHER)], _FRAG)
    first = _same(_merged(tmp_path, _base(_other(_KEPT)), fragment, monkeypatch))
    (tmp_path / "again").mkdir()
    again = _merged(tmp_path / "again", json.loads(first), fragment, monkeypatch)
    assert [_ids(sbom) for sbom in again.values()] == [[_KEPT, _OTHER]] * len(again)


_SAID = {"statement": "distilled"}
_EARLIER = "https://pitloom.dev/provenance/fields/1"
_WHERE = _record(f"{SCHEMA_BASE}fields/2", fields={"a": 1})


@pytest.mark.parametrize(
    ("mine", "theirs", "apart"),
    [
        (_SAID, {"statement": "pruned"}, True),
        (_SAID, _SAID, False),
        (_SAID, _SAID | {"comment": "c"}, True),
        (_SAID, None, True),
        (None, _SAID, True),
        ({"comment": "a"}, {"comment": "b"}, True),
        ({"comment": "a"}, {}, True),
        (_record("https://o.example/1", a=1, b=2), None, True),
        (
            _record("https://o.example/1", a=1, b=2),
            _JSON | {"statement": '{"b":2, "a":1,"schema":"https://o.example/1"}'},
            False,
        ),
        (_record("https://o.example/1"), _record("https://o.example/2"), True),
        (_WHERE, _record(f"{SCHEMA_BASE}fields/2", fields={"b": 2}), False),
        (_record(_EARLIER, a=1), _record(_EARLIER, a=2), False),
        (_WHERE, _SAID, True),
        (_record(f"see {SCHEMA_BASE}"), _SAID, True),
        (_record(f"see {SCHEMA_BASE}"), None, True),
        *(({prop: "a"}, {prop: "b"}, True) for prop in ("name", "description")),
        *(({prop: "a"}, None, True) for prop in ("name", "summary")),
        (_WHERE, None, False),
        ({}, None, False),
        (_WHERE | {"comment": "a"}, _WHERE | {"comment": "b"}, True),
        (_SAID, _SAID | {"annotationType": "review"}, True),
        (_SAID, _SAID | {"contentType": "text/plain"}, True),
        (_SAID | {"externalRef": [_ref(1), _ref(2)]}, _SAID, True),
        (
            _SAID | {"externalRef": [_ref(1), _ref(2)]},
            _SAID | {"externalRef": [_ref(2), _ref(1)]},
            False,
        ),
        (_SAID | {"comment": ""}, _SAID, False),
        ({"statement": f'["{SCHEMA_BASE}"]'}, _SAID, True),
        ({"statement": '{"schema": 1}'}, _SAID, True),
        ({"statement": f"see {SCHEMA_BASE}"}, _SAID, True),
    ],
    ids=[
        "two-notes",
        "one-note",
        "comment",
        "mine-alone",
        "theirs-alone",
        "comments",
        "empty-note",
        "json-alone",
        "same-json",
        "other-schemas",
        "provenance",
        "earlier-provenance",
        "provenance-and-note",
        "schema-with-the-address",
        "schema-with-the-address-alone",
        "names",
        "descriptions",
        "name-alone",
        "summary-alone",
        "provenance-alone",
        "empty-alone",
        "provenance-comments",
        "kind",
        "content-type",
        "references",
        "order-of-references",
        "empty-comment",
        "array",
        "schema-no-text",
        "text-with-the-address",
    ],
)
def test_two_that_say_the_same_are_two_when_their_notes_differ(
    mine: dict[str, Any] | None,
    theirs: dict[str, Any] | None,
    apart: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    held = [] if mine is None else [_on(_KEPT, 1, **mine)]
    given = [] if theirs is None else [_on(_OTHER, 1, **theirs)]
    fragment = fragment_graph([_other(_OTHER, comment="a"), *given], _FRAG)
    base = _base(_other(_KEPT, comment="a"), *held)
    with caplog.at_level(logging.INFO):
        sbom = _same(_merged(tmp_path, base, fragment, monkeypatch))
    assert _ids(sbom) == ([_KEPT, _OTHER] if apart else [_KEPT])
    assert [_NOTES in text for text in _coded(caplog)] == [True] * (2 * apart)
    moved = {note["spdxId"]: _OTHER if apart else _KEPT for note in given}
    assert _subjects(sbom) == {note["spdxId"]: _KEPT for note in held} | moved


@pytest.mark.parametrize(
    ("mine", "theirs", "why"),
    [
        ([_SAID], [_SAID], None),
        ([_SAID, {"statement": "b"}], [{"statement": "b"}, _SAID], None),
        ([_SAID, {"statement": "b"}], [_SAID], _NOTES),
        ([{"statement": "b"}, _SAID], [_SAID], _NOTES),
        ([_SAID], [], _NOTES),
        ([_WHERE], [_WHERE], _UNSAID),
        ([_record(_EARLIER)], [_record(_EARLIER)], _UNSAID),
    ],
    ids=[
        "same",
        "same-two",
        "first-more",
        "last-more",
        "one-side",
        "provenance",
        "earlier",
    ],
)
def test_notes_alone_say_what_two_are(
    mine: list[dict[str, Any]],
    theirs: list[dict[str, Any]],
    why: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The two have no text of their own."""
    held = [_on(_KEPT, i, **note) for i, note in enumerate(mine)]
    given = [_on(_OTHER, i, **note) for i, note in enumerate(theirs)]
    fragment = fragment_graph([_other(_OTHER), *given], _FRAG)
    with caplog.at_level(logging.INFO):
        sbom = _same(
            _merged(tmp_path, _base(_other(_KEPT), *held), fragment, monkeypatch)
        )
    assert _ids(sbom) == ([_KEPT, _OTHER] if why else [_KEPT])
    assert [str(why) in text for text in _coded(caplog)] == [True] * (2 * bool(why))


def test_an_edge_nothing_is_said_of_takes_no_part_in_a_fold(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Between two that say the same: those are one, it stays."""
    base = _base(_other(_KEPT, comment="a"))
    edges = [_other(_THIRD), _other(_OTHER, comment="a")]
    fragment = fragment_graph(edges, _FRAG)
    assert _ids(_same(_merged(tmp_path, base, fragment, monkeypatch))) == [
        _KEPT,
        _THIRD,
    ]


@pytest.mark.parametrize("merge", [True, False])
@pytest.mark.parametrize("why", [RELATIONSHIP_NOTES, RELATIONSHIP_UNSAID])
def test_the_line_of_a_build_names_no_merge(
    why: str, merge: bool, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        say_relationship_both_kept(
            logging.getLogger("pitloom.x"),
            spdx_id=_KEPT,
            other_id=_OTHER,
            prop=why,
            merge=merge,
        )
    prefix = "Merge: " if merge else ""
    assert caplog.messages == [
        f"{prefix}ELEMENT={_KEPT}: relationship of the type other also stated as "
        f"{_OTHER}; {why}; both kept"
    ]


def test_three_with_two_notes_are_two_whatever_the_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    edges = [_other(i, comment="a") for i in (_OTHER, _THIRD)]
    notes = [_on(_OTHER, 1, statement="x"), _on(_THIRD, 1, statement="x")]
    fragment = fragment_graph([*edges, *notes], _FRAG)
    base = _base(_other(_KEPT, comment="a"))
    sbom = _same(_merged(tmp_path, base, fragment, monkeypatch))
    assert sorted(_ids(sbom)) == sorted([_KEPT, _OTHER])
    assert set(_subjects(sbom).values()) == {_OTHER}


@pytest.mark.parametrize(
    ("said", "note", "left"),
    [
        (lambda n: {"comment": "a"}, lambda n: {"statement": f"s{n}"}, 40),
        (lambda n: {"comment": f"c{n}"}, None, 40),
        (lambda n: {}, None, 40),
        (lambda n: {"comment": f"c{n % 2}"}, lambda n: {"statement": "s"}, 2),
    ],
    ids=["notes", "comments", "nothing", "two-kinds"],
)
def test_many_are_not_compared_each_with_each(
    said: Callable[[int], dict[str, Any]],
    note: Callable[[int], dict[str, Any]] | None,
    left: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """At most two comparisons an edge in each pass over them."""
    ids = [f"{_FRAG}#Relationship-{n}" for n in range(1, 41)]
    held = [_other(one, **said(n)) for n, one in enumerate(ids)]
    if note is not None:
        held += [_on(one, 1, **note(n)) for n, one in enumerate(ids)]
    passes: list[int] = []
    # pylint: disable-next=protected-access
    compare, amend = relationships._first_conflict, relationships._amend_group

    def compared(*args: Any, **named: Any) -> str | None:
        passes[-1] += 1
        return compare(*args, **named)

    def amended(*args: Any) -> None:
        passes.append(0)
        amend(*args)

    monkeypatch.setattr(relationships, "_first_conflict", compared)
    monkeypatch.setattr(relationships, "_amend_group", amended)
    sboms = _merged(tmp_path, _base(), fragment_graph(held, _FRAG), monkeypatch)
    assert len(_ids(_same(sboms))) == left
    assert max(passes) in range(39, 2 * len(ids))


def test_a_comment_a_fold_rewrites_is_found_as_it_is_now(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first fold gives the kept comment the form the later two have, so
    the third is one with the first, not the one the fourth folds into."""
    apart, joined = "derivation: finetune; derivation: merge", "finetune, merge"
    fourth = f"{_FRAG}#Relationship-11"
    edges = [
        _other(_OTHER, comment=apart),
        _other(_THIRD, comment=f"derivation: {joined}"),
        _other(fourth, comment=f"derivation: {joined}", completeness="incomplete"),
    ]
    base = _base(_other(_KEPT, comment=apart, completeness="complete"))
    sbom = _same(_merged(tmp_path, base, fragment_graph(edges, _FRAG), monkeypatch))
    assert sorted(_ids(sbom)) == sorted([_KEPT, fourth])


def test_a_note_on_the_base_s_own_id_adds_to_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    said = _other(_KEPT, comment="a")
    note = _on(_KEPT, 1, statement="x")
    fragment = fragment_graph([said, note], _FRAG)
    sbom = _same(_merged(tmp_path, _base(said), fragment, monkeypatch))
    assert _ids(sbom) == [_KEPT]
    assert _subjects(sbom) == {note["spdxId"]: _KEPT}


def test_another_type_folds_into_any_kept_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also one nothing is said of: the second of two kept apart."""
    part = {"completeness": "incomplete"}
    edges = [_edge(_OTHER, **part), _edge(_THIRD, **part)]
    base = _base(_edge(_KEPT, completeness="complete"))
    sbom = _same(_merged(tmp_path, base, fragment_graph(edges, _FRAG), monkeypatch))
    assert _ids(sbom) == [_KEPT, _OTHER]


def test_another_type_is_one_whatever_its_notes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    given = [_edge(_OTHER), _on(_OTHER, 1, statement="x")]
    base = _base(_edge(_KEPT), _on(_KEPT, 1, statement="y"))
    sbom = _same(_merged(tmp_path, base, fragment_graph(given, _FRAG), monkeypatch))
    assert _ids(sbom) == [_KEPT]
    assert set(_subjects(sbom).values()) == {_KEPT}
