# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the JSON statement of a conflict record: what the printer
writes, that the parser reads it back, and the order of the candidates.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._conflict_json`,
``test_conflict_json_parse.py`` (what the parser refuses),
``test_check_conflict.py`` (the rules of a record).
"""

from __future__ import annotations

import dataclasses
import json
import re
from typing import Any

import pytest

from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import _vocab as v
from pitloom.core.claim._check_conflict import conflict_problems
from pitloom.core.claim._conflict_json import (
    CANDIDATE_CLAIM_KEYS,
    CANDIDATE_OWN_KEYS,
    CONFLICT_STATEMENT_KEYS,
    conflict_statement,
    ordered_conflict,
    parse_conflict_statement,
)
from pitloom.core.claim._records import (
    Candidate,
    Claim,
    ConflictRecord,
    Grade,
    SourceRef,
)
from pitloom.core.claim._string import KEY_ORDER, claim_record

_DECL, _CONC = v.DECLARED_LICENSE_SLOT, v.CONCLUDED_LICENSE_SLOT
_MANIFEST = SourceRef(
    label="pyproject.toml", kind="manifest", location="project.license"
)
_MIT = Candidate(
    value="MIT",
    status="coexisting",
    slot=_DECL,
    asserter="originator",
    basis="declared",
    source=_MANIFEST,
    ref="urn:mit",
)
_APACHE = Candidate(
    value="Apache-2.0",
    status="coexisting",
    slot=_DECL,
    asserter="originator",
    basis="declared",
    method="matched",
    technique="license-text",
    tool="licenseid==0.10.0",
    source=SourceRef(label="LICENSE", kind="package-file"),
    ref="urn:apache",
)
#: The record of conflict.md, "Record shape".
PAGE = ConflictRecord(
    field="license",
    candidates=(_MIT, _APACHE),
    grades=(Grade((0, 1), "compatible"),),
)
_PIN = Candidate(
    value="1.15.0",
    status="selected",
    slot="version",
    asserter="originator",
    basis="declared",
    source=SourceRef(
        label="pyproject.toml", kind="manifest", location="project.dependencies[0]"
    ),
)
_LOCK = Candidate(
    value="1.16.0",
    status="passed-over",
    asserter="originator",
    basis="declared",
    source=SourceRef(label="pylock.toml", kind="lock-file"),
)
#: A field with one slot (step 8, Q2): a pin against the lock.
VERSION = ConflictRecord(
    field="version", candidates=(_PIN, _LOCK), rules=(("version", "explicit-pin"),)
)
# A `|`, a line break, a display control (BEL), a bidi override and a lone
# surrogate, and what the claim sanitiser makes of them.
_HOSTILE = "MIT | Apache\nline\x07\u202e\udc80"
_HOSTILE_WRITTEN = "MIT / Apache\nline\\u0007\\u202e\\udc80"
_SNAKE = re.compile(r"[a-z]+(_[a-z]+)*")


def _marked(record: ConflictRecord) -> ConflictRecord:
    """*record* as the parser gives it back: its schema and kind set."""
    return dataclasses.replace(record, schema=v.CONFLICT_SCHEMA, kind=v.CONFLICT_KIND)


def _statement(record: ConflictRecord) -> Any:
    """The statement of *record*, its values untyped for the asserts."""
    return conflict_statement(record)


def _round_trip(record: ConflictRecord) -> ConflictRecord:
    statement = _statement(record)
    # As a reader meets it: through JSON text.
    parsed = parse_conflict_statement(json.loads(json.dumps(statement)))
    assert parsed.record is not None, parsed.problems
    assert parsed.problems == conflict_problems(parsed.record)
    return parsed.record


def test_the_record_of_the_design_page_is_written_as_drawn() -> None:
    """conflict.md, "Record shape": singular keys, flat candidates, no
    key for what is not given."""
    assert _statement(PAGE) == {
        "candidate": [
            {
                "asserter": "originator",
                "basis": "declared",
                "kind": "manifest",
                "location": "project.license",
                "ref": "urn:mit",
                "slot": "declared_license",
                "source": "pyproject.toml",
                "status": "coexisting",
                "value": "MIT",
            },
            {
                "asserter": "originator",
                "basis": "declared",
                "kind": "package-file",
                "method": "matched",
                "ref": "urn:apache",
                "slot": "declared_license",
                "source": "LICENSE",
                "status": "coexisting",
                "technique": "license-text",
                "tool": "licenseid==0.10.0",
                "value": "Apache-2.0",
            },
        ],
        "field": "license",
        "grade": [{"grade": "compatible", "pair": [0, 1]}],
        "kind": "conflict",
        "schema": "https://bact.github.io/pitloom/provenance/conflict/2",
    }


def test_a_field_with_one_slot_names_it_by_the_field() -> None:
    """Step 8, Q2 e to g: the slot word and the key of ``rule`` are the
    field name; a candidate passed over has no ``slot`` key at all."""
    statement = _statement(VERSION)
    selected, passed = statement["candidate"]
    assert selected["slot"] == "version"
    assert selected["status"] == "selected"
    assert "slot" not in passed
    assert passed["status"] == "passed-over"
    assert statement["rule"] == {"version": "explicit-pin"}
    assert "grade" not in statement
    assert "no_conclusion" not in statement
    assert not conflict_problems(VERSION)


def test_the_schema_and_kind_are_the_constants_whatever_the_record_holds() -> None:
    odd = dataclasses.replace(VERSION, schema="conflict/1", kind="clash", element="e")
    assert _statement(odd) == _statement(VERSION)
    assert "element" not in _statement(odd)


_OPTIONAL: list[tuple[dict[str, Any], str]] = [
    ({"slot": "version"}, "slot"),
    ({"ref": "urn:x"}, "ref"),
    ({"value_type": "specifier"}, "value_type"),
    ({"fragment": "b.json"}, "fragment"),
    ({"note": "n"}, "note"),
    ({"rule": "not-comparable"}, "rule"),
    ({"reason": "near-miss"}, "reason"),
    ({"method": "parsed"}, "method"),
    ({"technique": "license-name"}, "technique"),
    ({"tool": "t==1"}, "tool"),
    ({"asserter": "other-party"}, "asserter"),
    ({"basis": "detected"}, "basis"),
    ({"source": SourceRef(label="s")}, "source"),
    ({"source": SourceRef(label="s", kind="registry")}, "kind"),
    ({"source": SourceRef(label="s", location="a")}, "location"),
    ({"source": SourceRef(label="s", container="c.tar.gz")}, "container"),
]


@pytest.mark.parametrize(
    ("change", "key"), _OPTIONAL, ids=[key for _, key in _OPTIONAL]
)
def test_an_optional_key_of_a_candidate_is_absent_never_null(
    change: dict[str, Any], key: str
) -> None:
    """``None`` writes no key, a value its key; both come back as given,
    whatever rule the candidate then breaks."""
    bare = Candidate(value="1", status="passed-over")
    record = dataclasses.replace(VERSION, candidates=(_PIN, bare))
    assert _statement(record)["candidate"][1] == {
        "status": "passed-over",
        "value": "1",
    }
    assert _round_trip(record) == _marked(record)
    full = dataclasses.replace(
        record, candidates=(_PIN, dataclasses.replace(bare, **change))
    )
    written = _statement(full)["candidate"][1]
    assert key in written
    assert None not in written.values()
    assert _round_trip(full) == _marked(full)


@pytest.mark.parametrize("key", ["slot", "ref", "value_type", "fragment", "note"])
def test_an_empty_text_is_written_and_is_not_absent(key: str) -> None:
    """Empty is a value given: the key is there, and comes back empty."""
    change: dict[str, Any] = {key: ""}
    empty = dataclasses.replace(_LOCK, **change)
    record = dataclasses.replace(VERSION, candidates=(_PIN, empty))
    assert _statement(record)["candidate"][1][key] == ""
    assert _round_trip(record) == _marked(record)
    assert _round_trip(record) != _marked(VERSION)


def test_a_location_of_several_keys_is_a_list() -> None:
    several = SourceRef(label="m.gguf", kind="artifact-content", location=("a", "b"))
    record = dataclasses.replace(
        VERSION, candidates=(dataclasses.replace(_PIN, source=several), _LOCK)
    )
    written = _statement(record)["candidate"][0]
    assert written["location"] == ["a", "b"]
    assert _round_trip(record) == _marked(record)


@pytest.mark.parametrize(
    ("change", "key", "written"),
    [
        ({"rules": ()}, "rule", None),
        ({"grades": ()}, "grade", None),
        ({"no_conclusion": None}, "no_conclusion", None),
        ({"no_conclusion": ""}, "no_conclusion", ""),
        ({"no_conclusion": "differs"}, "no_conclusion", "differs"),
        (
            {"grades": (Grade((1, 0), "incompatible"), Grade((0, 1), "compatible"))},
            "grade",
            [
                {"grade": "incompatible", "pair": [1, 0]},
                {"grade": "compatible", "pair": [0, 1]},
            ],
        ),
    ],
    ids=["no-rule", "no-grade", "concluded", "empty", "differs", "grades-as-given"],
)
def test_a_key_of_the_record_is_absent_when_nothing_is_given(
    change: dict[str, Any], key: str, written: object
) -> None:
    record = dataclasses.replace(PAGE, **change)
    assert _statement(record).get(key) == written
    assert (key in _statement(record)) == (written is not None)
    assert _round_trip(record) == _marked(record)


def test_the_rule_map_has_its_slots_in_one_order_whatever_order_is_given() -> None:
    """A licence's two slots: sorted as RFC 8785 sorts an object's keys,
    and read back in that order."""
    rules = ((_DECL, "source-order"), (_CONC, "stated-tie"))
    record = dataclasses.replace(PAGE, rules=rules)
    turned = dataclasses.replace(PAGE, rules=rules[::-1])
    assert rules[0][0] > rules[1][0]  # the order given is not the order written
    for one in (record, turned):
        statement = _statement(one)
        assert list(statement["rule"].items()) == list(rules[::-1])
        assert _round_trip(one) == _marked(turned)
    assert canonical_json(_statement(record)) == canonical_json(_statement(turned))


def test_every_object_has_its_keys_in_the_order_of_rfc_8785() -> None:
    """UTF-16 code units, not code points: U+10000 (D800 DC00) sorts
    before U+E000. Held against the canonical writer."""
    low, high = "\ue000", "\U00010000"
    assert low < high  # by code point the other way round
    record = dataclasses.replace(
        PAGE, rules=((low, "latest"), (high, "latest"), (_CONC, "stated-tie"))
    )
    statement = _statement(record)
    assert list(statement["rule"]) == [_CONC, high, low]
    canonical = json.loads(canonical_json(statement))
    assert list(canonical) == list(statement)
    assert list(canonical["rule"]) == list(statement["rule"])
    for mine, theirs in zip(
        statement["candidate"], canonical["candidate"], strict=True
    ):
        assert list(mine) == list(theirs)
    assert list(statement["grade"][0]) == list(canonical["grade"][0])
    assert [slot for slot, _ in _round_trip(record).rules] == [_CONC, high, low]


def test_of_a_slot_given_two_rules_the_first_is_written() -> None:
    twice = dataclasses.replace(
        VERSION, rules=(("version", "explicit-pin"), ("version", "latest"))
    )
    assert _statement(twice)["rule"] == {"version": "explicit-pin"}


def test_a_value_is_sanitised_as_a_claim_s_and_comes_back_sanitised() -> None:
    """Step 8, Q3: a ``|`` becomes ``/`` (a loss), a line break stays, a
    display control and a lone surrogate are escaped; the statement is
    then UTF-8 text, and printing what was read changes nothing."""
    hostile = dataclasses.replace(
        _LOCK,
        value=_HOSTILE,
        note=_HOSTILE,
        ref=_HOSTILE,
        value_type=_HOSTILE,
        fragment=_HOSTILE,
        source=SourceRef(label=_HOSTILE, kind="lock-file", container=_HOSTILE),
    )
    record = dataclasses.replace(
        VERSION,
        field=_HOSTILE,
        candidates=(dataclasses.replace(_PIN, slot=_HOSTILE), hostile),
        rules=((_HOSTILE, _HOSTILE),),
        no_conclusion=_HOSTILE,
    )
    statement = _statement(record)
    text = json.dumps(statement, ensure_ascii=False)
    assert text.encode("utf-8")  # no lone surrogate is left
    assert "|" not in text
    assert "\x07" not in text
    assert "\u202e" not in text
    written = statement["candidate"][1]
    for key in ("value", "note", "ref", "value_type", "fragment", "source"):
        assert written[key] == _HOSTILE_WRITTEN, key
    assert written["container"] == _HOSTILE_WRITTEN
    assert statement["candidate"][0]["slot"] == _HOSTILE_WRITTEN
    assert statement["field"] == _HOSTILE_WRITTEN
    assert statement["no_conclusion"] == _HOSTILE_WRITTEN
    assert statement["rule"] == {_HOSTILE_WRITTEN: _HOSTILE_WRITTEN}
    back = _round_trip(record)
    assert back.candidates[1].value == _HOSTILE_WRITTEN
    assert back != _marked(record)  # the input changed: the loss is real
    assert _statement(back) == statement


def test_a_selected_candidate_reads_as_its_standing_claim() -> None:
    """One printer: a candidate's facets are the claim record of the
    claim it is, key for key, a hostile value included."""
    source = SourceRef(
        label="a|b", kind="manifest", location=("x", "y|z"), container="c\x07"
    )
    claim = Claim(
        field="version",
        source=source,
        asserter="sbom-tool",
        method="parsed",
        technique="license-name",
        tool="t==1",
        basis="detected",
        rule="explicit-pin",
        value=_HOSTILE,
        note="n|m",
    )
    candidate = Candidate(
        value=_HOSTILE,
        status="selected",
        slot="version",
        asserter=claim.asserter,
        basis=claim.basis,
        method=claim.method,
        technique=claim.technique,
        tool=claim.tool,
        source=source,
        note=claim.note,
        rule=claim.rule,
    )
    record = dataclasses.replace(VERSION, candidates=(candidate, _LOCK))
    written = dict(_statement(record)["candidate"][0])
    assert written.pop("status") == "selected"
    assert written.pop("slot") == "version"
    assert written == claim_record(claim)


def test_the_keys_are_singular_snake_case_and_no_key_has_two_meanings() -> None:
    """README, rule 3; and a candidate's own keys are no claim record's."""
    claim_keys = {key.lower() for key in KEY_ORDER}
    assert not CANDIDATE_OWN_KEYS & claim_keys
    assert CANDIDATE_CLAIM_KEYS <= claim_keys
    every = CONFLICT_STATEMENT_KEYS | CANDIDATE_OWN_KEYS | CANDIDATE_CLAIM_KEYS
    assert all(_SNAKE.fullmatch(key) for key in every)
    assert not every & {"candidates", "grades", "rules", "fragments", "value-type"}
    # Each field of the typed candidate has its key; the source has four.
    fields = {field.name for field in dataclasses.fields(Candidate)} - {"source"}
    parts = {"source", "kind", "location", "container"}
    assert fields | parts == CANDIDATE_OWN_KEYS | CANDIDATE_CLAIM_KEYS
    written = {key for key in _statement(PAGE) if key != "candidate"}
    assert written | {"candidate", "rule", "no_conclusion"} == CONFLICT_STATEMENT_KEYS


def test_the_parser_names_the_element_it_is_given() -> None:
    parsed = parse_conflict_statement(_statement(VERSION), element="urn:e")
    assert parsed.record == dataclasses.replace(_marked(VERSION), element="urn:e")
    assert not parsed.problems


def test_the_candidates_are_sorted_and_the_grades_follow_them() -> None:
    """Status first (``selected``, ``coexisting``, ``passed-over``, an
    unknown word last), then slot, value and source label; equal ones in
    the order given."""
    bad: Any = "won"
    passed = dataclasses.replace(_LOCK, value="b")
    no_source = dataclasses.replace(passed, source=None)
    other_label = dataclasses.replace(passed, source=SourceRef(label="a.lock"))
    given = (
        dataclasses.replace(_MIT, status=bad),  # 0 -> 8
        passed,  # 1 -> 7
        dataclasses.replace(passed, value="a"),  # 2 -> 4
        other_label,  # 3 -> 6
        no_source,  # 4 -> 5
        _MIT,  # 5 -> 3
        _APACHE,  # 6 -> 2
        dataclasses.replace(_MIT, status="selected", slot=_CONC),  # 7 -> 0
        dataclasses.replace(_MIT, slot=_CONC),  # 8 -> 1
    )
    record = ConflictRecord(
        field="license",
        candidates=given,
        grades=(Grade((5, 6), "compatible"), Grade((6, 9), "compatible")),
    )
    found = ordered_conflict(record)
    assert [given.index(one) for one in found.candidates] == [7, 8, 6, 5, 2, 4, 3, 1, 0]
    # A place outside the list stays as given; the checks report it.
    assert found.grades == (Grade((3, 2), "compatible"), Grade((2, 9), "compatible"))
    assert ordered_conflict(found) == found


def test_candidates_equal_in_every_sort_key_keep_their_order() -> None:
    first = dataclasses.replace(_LOCK, note="first")
    second = dataclasses.replace(_LOCK, note="second")
    record = dataclasses.replace(VERSION, candidates=(first, second, _PIN))
    assert ordered_conflict(record).candidates == (_PIN, first, second)
    turned = dataclasses.replace(VERSION, candidates=(second, first, _PIN))
    assert ordered_conflict(turned).candidates == (_PIN, second, first)


@pytest.mark.parametrize("record", [PAGE, VERSION], ids=["licence", "version"])
def test_an_ordered_record_breaks_no_rule_and_comes_back(
    record: ConflictRecord,
) -> None:
    turned = dataclasses.replace(
        record,
        candidates=record.candidates[::-1],
        grades=tuple(
            Grade((1 - g.pair[0], 1 - g.pair[1]), g.grade) for g in record.grades
        ),
    )
    found = ordered_conflict(turned)
    assert not conflict_problems(found)
    assert _round_trip(found) == _marked(found)
    assert found.candidates[0].status != "passed-over"
