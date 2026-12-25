# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two relationships of the type ``other`` whose texts and lists are equal:
two statements when neither says what it is, or when the notes on them
(``Annotation``) do not say the
same; merged in both file orders.

See also: tests/assemble/test_fragments_relationships_other.py (the texts
and lists) and :mod:`pitloom.assemble.spdx3._fragments_relationships_other`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.claim import SCHEMA_BASE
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
        (_WHERE, _SAID, True),
        (_WHERE, None, False),
        ({}, None, False),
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
        "provenance-and-note",
        "provenance-alone",
        "empty-alone",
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


def test_a_note_on_the_base_s_own_id_adds_to_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    said = _other(_KEPT, comment="a")
    note = _on(_KEPT, 1, statement="x")
    fragment = fragment_graph([said, note], _FRAG)
    sbom = _same(_merged(tmp_path, _base(said), fragment, monkeypatch))
    assert _ids(sbom) == [_KEPT]
    assert _subjects(sbom) == {note["spdxId"]: _KEPT}


def test_another_type_is_one_whatever_its_notes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    given = [_edge(_OTHER), _on(_OTHER, 1, statement="x")]
    base = _base(_edge(_KEPT), _on(_KEPT, 1, statement="y"))
    sbom = _same(_merged(tmp_path, base, fragment_graph(given, _FRAG), monkeypatch))
    assert _ids(sbom) == [_KEPT]
    assert set(_subjects(sbom).values()) == {_KEPT}
