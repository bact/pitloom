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
from pitloom.core.claim._candidate_json import CANDIDATE_OWN_KEYS
from pitloom.core.claim._check_conflict import conflict_problems
from pitloom.core.claim._conflict_json import (
    CONFLICT_STATEMENT_KEYS,
    conflict_statement,
    parse_conflict_statement,
)
from pitloom.core.claim._records import (
    Agreeing,
    Candidate,
    ChangeSteps,
    Claim,
    ConflictRecord,
    Grade,
    SourceRef,
)
from pitloom.core.claim._string import KEY_ORDER, claim_record, record_key
from tests._candidates import candidate, changed

_DECL, _CONC = v.LICENSE_DECLARED_SLOT, v.LICENSE_CONCLUDED_SLOT
_MANIFEST = SourceRef(
    label="pyproject.toml", kind="manifest", location="project.license"
)
_MIT = candidate(
    "license",
    "coexisting",
    value="MIT",
    slot=_DECL,
    asserter="originator",
    basis="declared",
    source=_MANIFEST,
    ref="urn:mit",
)
_APACHE = candidate(
    "license",
    "coexisting",
    value="Apache-2.0",
    slot=_DECL,
    asserter="originator",
    basis="declared",
    method="matched",
    technique="license-text",
    tool="licenseid 0.10.0",
    source=SourceRef(label="LICENSE", kind="package-file"),
    ref="urn:apache",
)
#: The record of conflict.md, "Record shape".
PAGE = ConflictRecord(
    field="license",
    candidates=(_MIT, _APACHE),
    grades=(Grade((0, 1), "compatible"),),
)
_PIN = candidate(
    "version",
    "selected",
    value="1.15.0",
    slot="version",
    asserter="originator",
    basis="declared",
    source=SourceRef(
        label="pyproject.toml", kind="manifest", location="project.dependencies[0]"
    ),
)
_LOCK = candidate(
    "version",
    "passed-over",
    value="1.16.0",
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
_HOSTILE_WRITTEN = "MIT | Apache\nline\\u0007\\u202e\\udc80"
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
                "slot": "license_declared",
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
                "slot": "license_declared",
                "source": "LICENSE",
                "status": "coexisting",
                "technique": "license-text",
                "tool": "licenseid 0.10.0",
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
    ({"rule": "variant-default"}, "rule"),
    ({"eligibility_rule": "not-comparable"}, "eligibility_rule"),
    ({"package": "p"}, "package"),
    ({"change": ChangeSteps(written="w")}, "written"),
    ({"agrees": (Agreeing(source="s"),)}, "agrees"),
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
    bare = candidate(
        "version",
        "passed-over",
        value="1",
    )
    record = dataclasses.replace(VERSION, candidates=(_PIN, bare))
    assert _statement(record)["candidate"][1] == {
        "status": "passed-over",
        "value": "1",
    }
    assert _round_trip(record) == _marked(record)
    full = dataclasses.replace(record, candidates=(_PIN, changed(bare, **change)))
    written = _statement(full)["candidate"][1]
    assert key in written
    assert None not in written.values()
    assert _round_trip(full) == _marked(full)


@pytest.mark.parametrize("key", ["slot", "ref", "value_type", "fragment", "note"])
def test_an_empty_text_is_written_and_is_not_absent(key: str) -> None:
    """Empty is a value given: the key is there, and comes back empty."""
    change: dict[str, Any] = {key: ""}
    empty = changed(_LOCK, **change)
    record = dataclasses.replace(VERSION, candidates=(_PIN, empty))
    assert _statement(record)["candidate"][1][key] == ""
    assert _round_trip(record) == _marked(record)
    assert _round_trip(record) != _marked(VERSION)


def test_a_location_of_several_keys_is_a_list() -> None:
    several = SourceRef(label="m.gguf", kind="artifact-content", location=("a", "b"))
    record = dataclasses.replace(
        VERSION, candidates=(changed(_PIN, source=several), _LOCK)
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
    """Step 9, Q13: a ``|`` and a line break stay, a display control and a
    lone surrogate are escaped; the statement is then UTF-8 text, and
    printing what was read changes nothing."""
    hostile = changed(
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
        candidates=(changed(_PIN, slot=_HOSTILE), hostile),
        rules=((_HOSTILE, _HOSTILE),),
        no_conclusion=_HOSTILE,
    )
    statement = _statement(record)
    text = json.dumps(statement, ensure_ascii=False)
    assert text.encode("utf-8")  # no lone surrogate is left
    assert "MIT | Apache" in text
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
    assert back.candidates[1].claim.value == _HOSTILE_WRITTEN
    assert back != _marked(record)  # the display escape: the input changed
    assert _statement(back) == statement


def _full_claim() -> Claim:
    """A claim with every optional part, some hostile. ``Tool`` is written
    once, so the change names none."""
    return Claim(
        field="version",
        source=SourceRef(
            label="a|b",
            kind="manifest",
            location=("x", "y|z"),
            container="c\x07",
            listed="l",
        ),
        package="p",
        asserter="sbom-tool",
        method="parsed",
        technique="license-name",
        tool="t==1",
        reference="r",
        basis="detected",
        reason="near-miss",
        budget="1 B",
        count="2",
        change=ChangeSteps(written=_HOSTILE, kinds=("respelled", "cut")),
        superseded="s",
        rule="explicit-pin",
        value=_HOSTILE,
        note="n|m",
        resolutions=((2, "r1"), (10, "r2")),
        expansions=((1, "e1"),),
        agrees=(
            Agreeing(
                source="q|r",
                kind="lock-file",
                asserter="originator",
                basis="declared",
                method="matched",
                technique="license-text",
                tool="u==2",
            ),
        ),
    )


def test_a_candidate_prints_as_its_claim_whatever_keys_the_claim_has() -> None:
    """Step 8 Q13 b: the statement of a candidate is its claim's record and
    its own keys, for every key of a claim, also one added later."""
    claim = _full_claim()
    unset = {f.name for f in dataclasses.fields(Claim) if not getattr(claim, f.name)}
    assert unset == {"element"}  # a key added to a claim is set above
    record = claim_record(claim)
    assert set(record) == {record_key(key) for key in KEY_ORDER}
    own = {key: f"{key}|\x07" for key in CANDIDATE_OWN_KEYS}
    full = changed(Candidate(claim=claim, status="selected"), **own)
    whole = dataclasses.replace(VERSION, candidates=(full, _LOCK))
    written = _statement(whole)["candidate"][0]
    assert {key: written.pop(key) for key in own} == {
        key: f"{key}|\\u0007" for key in own
    }
    assert written == record
    # Read back by the claim record's own reader: nothing is lost.
    read = dataclasses.replace(
        whole, candidates=(Candidate(claim=claim, status="passed-over"),)
    )
    back = _round_trip(read).candidates[0]
    assert claim_record(back.claim) == record


def test_the_keys_are_singular_snake_case_and_no_key_has_two_meanings() -> None:
    """README, rule 3; and a candidate's own keys are no claim record's."""
    claim_keys = {record_key(key) for key in KEY_ORDER}
    assert not CANDIDATE_OWN_KEYS & claim_keys
    assert CANDIDATE_OWN_KEYS == {
        "status",
        "slot",
        "ref",
        "value_type",
        "fragment",
        "eligibility_rule",
    }
    every = CONFLICT_STATEMENT_KEYS | CANDIDATE_OWN_KEYS | claim_keys
    assert all(_SNAKE.fullmatch(key) for key in every)
    assert not every & {"candidates", "grades", "rules", "fragments", "value-type"}
    written = {key for key in _statement(PAGE) if key != "candidate"}
    added = {"candidate", "rule", "no_conclusion", "reason_class"}
    assert written | added == CONFLICT_STATEMENT_KEYS


def test_the_parser_names_the_element_it_is_given() -> None:
    parsed = parse_conflict_statement(_statement(VERSION), element="urn:e")
    assert parsed.record == dataclasses.replace(_marked(VERSION), element="urn:e")
    assert not parsed.problems


def test_an_empty_tuple_location_is_written_as_none_and_reads_as_none() -> None:
    """What does not come back equal: the printer leaves an empty tuple
    out, and the checks report such a location."""
    empty = SourceRef(label="pylock.toml", kind="lock-file", location=())
    record = dataclasses.replace(
        VERSION, candidates=(_PIN, changed(_LOCK, source=empty))
    )
    assert _statement(record) == _statement(VERSION)
    assert _round_trip(VERSION) == _marked(VERSION)
    assert [item.code for item in conflict_problems(record)] == ["location-not-several"]
