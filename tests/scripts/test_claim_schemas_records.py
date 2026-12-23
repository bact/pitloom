# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The generated schemas accept the records Pitloom's own writers make
(from synthetic claims) and refuse
a record with an unknown word, a missing key or a plural key; where a
reader of the code checks a statement, the schema agrees with it, and
each limit of ``checks.md`` is pinned by a statement the schema accepts
and the code refuses.

See also: ``tests/scripts/test_claim_schemas_rules.py`` (the rules of one
claim, one candidate and one outcome string) and
``tests/scripts/test_claim_schemas_sbom.py`` (the statements of one SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_encoders import PitloomV2Encoder
from pitloom.assemble.spdx3._run_record import run_statement
from pitloom.assemble.spdx3.provenance import build_unification_annotation
from pitloom.assemble.spdx3.run_record_check import run_record_is_valid
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement, parse_conflict_statement
from pitloom.core.claim.entry import ClaimEntry, stand_in_text
from pitloom.core.provenance import provenance_note
from tests._assembling import DEFAULT_RUN
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_Statement = dict[str, Any]
_MANIFEST = cm.SourceRef(
    label="pyproject.toml", kind=cm.KIND_MANIFEST, location="project.name"
)
_OUTCOME = cm.SourceOutcome(
    source=cm.SourceRef(label="big.gguf", kind=cm.KIND_ARTIFACT_CONTENT),
    outcome=cm.OUTCOME_REFUSED,
    reason=cm.REASON_OVER_MODEL_EXTRACT_SIZE,
)


def _claim(**changes: Any) -> cm.Claim:
    base = cm.Claim(
        field="name", source=_MANIFEST, asserter=cm.ORIGINATOR, basis=cm.DECLARED
    )
    return replace(base, **changes)


def _fields() -> _Statement:
    """A ``fields`` statement with each of its four parts, as the encoder
    writes it."""
    measured = _claim(
        source=cm.SourceRef(label="m.bin", kind=cm.KIND_ARTIFACT_CONTENT),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=cm.TECHNIQUE_BYTE_COUNT,
        basis=cm.MEASURED,
    )
    several = _claim(source=replace(_MANIFEST, location=("a", "b")))
    provenance: dict[str, str] = {
        "name": ClaimEntry.of((_claim(),)),
        "size": ClaimEntry.of((measured, several)),
        "version": stand_in_text(
            cm.StandIn(field="version", technique=cm.STAND_IN_VERSION, value="unknown")
        ),
        "summary": "Source: pyproject.toml | Field: project.description",
    }
    text = PitloomV2Encoder().encode(provenance, (_OUTCOME,))
    statement: _Statement = json.loads(text)
    return statement


def _run() -> _Statement:
    scope = {"namespace": "https://example.org/d", "element": ["urn:example:e"]}
    return run_statement(DEFAULT_RUN, scope)


def _candidate(status: cm.CandidateStatus, **changes: Any) -> cm.Candidate:
    base = cm.Candidate(
        value="MIT",
        status=status,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        source=cm.SourceRef(label="pyproject.toml", kind=cm.KIND_MANIFEST),
    )
    return replace(base, **changes)


def _conflict_record() -> cm.ConflictRecord:
    return cm.ConflictRecord(
        field=cm.LICENSE_FIELD,
        candidates=(
            _candidate(
                cm.SELECTED,
                value="Apache-2.0",
                slot=cm.CONCLUDED_LICENSE_SLOT,
                asserter=cm.SBOM_AUTHOR,
                source=cm.SourceRef(label="pyproject.toml", kind=cm.KIND_CONFIG),
            ),
            _candidate(cm.COEXISTING, slot=cm.DECLARED_LICENSE_SLOT),
            _candidate(cm.PASSED_OVER, value="BSD", reason=cm.NO_CLAIM_NEAR_MISS),
        ),
        grades=(cm.Grade((0, 1), cm.INCOMPATIBLE),),
        rules=((cm.CONCLUDED_LICENSE_SLOT, cm.RULE_SOURCE_ORDER),),
    )


def _conflict() -> _Statement:
    record = _conflict_record()
    assert not cm.conflict_problems(record)
    return conflict_statement(record)


def _unification() -> _Statement:
    annotation = build_unification_annotation(
        "urn:example:e",
        "sha256",
        ["urn:b", "urn:a"],
        ["f.json"],
        spdx3.CreationInfo(),
        "urn:example:a",
    )
    statement: _Statement = json.loads(annotation.statement or "")
    return statement


_REAL: dict[str, Callable[[], _Statement]] = {
    cs.FIELDS: _fields,
    cs.RUN: _run,
    cs.CONFLICT: _conflict,
    cs.UNIFICATION: _unification,
}


@pytest.mark.parametrize("name", list(_REAL), ids=lambda name: name.split(".")[0])
def test_a_statement_the_writer_made_meets_its_schema(name: str) -> None:
    statement = _REAL[name]()
    assert cs.schema(name)["properties"]["schema"]["const"] == statement["schema"]
    assert cs.meets(name, statement)
    # The schema is closed and names every key the writer wrote.
    assert set(statement) <= set(cs.schema(name)["properties"])


def test_the_fields_statement_of_the_test_holds_every_part() -> None:
    statement = _fields()
    assert set(statement) == set(cm.V2_STATEMENT_KEYS)
    assert isinstance(statement["field"]["size"], list)
    assert statement["field"]["size"][1]["location"] == ["a", "b"]
    assert not cm.parse_fields_statement_v2(statement).problems


def test_the_unification_schema_has_the_keys_its_writer_writes() -> None:
    schema = cs.schema(cs.UNIFICATION)
    assert set(schema["properties"]) == set(_unification()) == set(schema["required"])


def _at(statement: _Statement, path: tuple[Any, ...]) -> Any:
    found: Any = statement
    for key in path:
        found = found[key]
    return found


def _set(path: tuple[Any, ...], value: object) -> Callable[[_Statement], None]:
    return lambda statement: _at(statement, path[:-1]).__setitem__(path[-1], value)


def _drop(*path: Any) -> Callable[[_Statement], None]:
    return lambda statement: _at(statement, path[:-1]).__delitem__(path[-1])


def _rename(old: str, new: str, *path: Any) -> Callable[[_Statement], None]:
    def change(statement: _Statement) -> None:
        holder = _at(statement, path)
        holder[new] = holder.pop(old)

    return change


_FAULTS: list[tuple[str, str, Callable[[_Statement], None]]] = [
    (cs.FIELDS, "word", _set(("field", "name", "asserter"), "nobody")),
    (cs.FIELDS, "missing", _drop("field", "name", "basis")),
    (cs.FIELDS, "plural", _rename("field", "fields")),
    (cs.FIELDS, "plural-inner", _rename("source", "sources", "field", "name")),
    (cs.RUN, "word", _set(("setting", "model_reader"), "some")),
    (cs.RUN, "missing", _drop("scope")),
    (cs.RUN, "plural", _rename("setting", "settings")),
    (cs.RUN, "plural-inner", _rename("element", "elements", "scope")),
    (cs.CONFLICT, "word", _set(("candidate", 0, "status"), "chosen")),
    (cs.CONFLICT, "missing", _drop("field")),
    (cs.CONFLICT, "plural", _rename("candidate", "candidates")),
    (cs.CONFLICT, "plural-inner", _rename("grade", "grades", "grade", 0)),
    (cs.UNIFICATION, "word", _set(("kind",), "merge")),
    (cs.UNIFICATION, "missing", _drop("criterion")),
    (cs.UNIFICATION, "plural", _rename("fragment", "fragments")),
]


@pytest.mark.parametrize(
    ("name", "fault", "change"),
    _FAULTS,
    ids=[f"{name.split('-')[0]}-{fault}" for name, fault, _ in _FAULTS],
)
def test_a_statement_with_one_fault_is_refused(
    name: str, fault: str, change: Callable[[_Statement], None]
) -> None:
    statement = _REAL[name]()
    assert cs.meets(name, statement)
    before = copy.deepcopy(statement)
    change(statement)
    assert statement != before, fault
    assert not cs.meets(name, statement)


@pytest.mark.parametrize(
    "text",
    [
        "Source: a | Kind: card | Outcome: lost",
        "Source: a | Outcome: used",
        "Source: a | Kind: card | Outcomes: used",
    ],
    ids=["word", "missing", "plural"],
)
def test_an_outcome_string_with_one_fault_is_refused(text: str) -> None:
    assert cs.meets(cs.OUTCOME, cm.outcome_string(_OUTCOME))
    assert cs.meets(cs.OUTCOME, "Source: a | Kind: card | Outcome: used")
    assert not cs.meets(cs.OUTCOME, text)


_SHAPES: list[tuple[str, Callable[[_Statement], None]]] = [
    ("kind", _set(("kind",), "field")),
    ("empty-map", _set(("field",), {})),
    ("map-list", _set(("legacy",), [])),
    ("one-list", _set(("field", "name"), [{"asserter": "originator"}])),
    ("entry-text", _set(("legacy", "summary"), "text")),
    ("stand-in", _set(("stand_in", "version"), cm.TECHNIQUE_VCS_TAG)),
    ("no-outcome", _set(("source_outcome",), [])),
    ("outcome-map", _set(("source_outcome",), {})),
    ("outcome-item", _set(("source_outcome", 0), 1)),
    ("outcome-text", _set(("source_outcome", 0), "Kind: card | Outcome: used")),
    ("old-key", _set(("field", "name", "evidence"), "measured")),
    ("number", _set(("field", "name", "value"), 1)),
    ("no-change", _set(("field", "name", "change"), [])),
    ("location", _set(("field", "name", "location"), [])),
]


@pytest.mark.parametrize(
    ("fault", "change"), _SHAPES, ids=[fault for fault, _ in _SHAPES]
)
def test_the_fields_schema_refuses_what_its_reader_reports(
    fault: str, change: Callable[[_Statement], None]
) -> None:
    statement = _fields()
    change(statement)
    assert cm.parse_fields_statement_v2(statement).problems, fault
    assert not cs.meets(cs.FIELDS, statement)


_RUN_FAULTS: list[tuple[str, Callable[[_Statement], None]]] = [
    ("kind", _set(("kind",), "runs")),
    ("setting-name", _set(("setting", "hub-file-timeout"), "1 s")),
    ("setting-number", _set(("setting", "hub_file_timeout"), 1)),
    ("size", _set(("setting", "dataset_hash_size"), "1 kB")),
    ("size-sign", _set(("setting", "dataset_hash_size"), "-1 B")),
    ("fixed", _set(("setting", "size_number_limit"), "9 B")),
    ("number", _set(("setting", "model_reader"), 1)),
    ("no-setting", _drop("setting")),
    ("no-default", _drop("default")),
    ("field", _rename("verified_using", "name", "default")),
    ("no-applies", _drop("default", "verified_using", "applies_to")),
    ("applies-none", _set(("default", "verified_using", "applies_to"), [])),
    ("applies-word", _set(("default", "verified_using", "applies_to"), ["wheel"])),
    ("applies-twice", _set(("default", "verified_using", "applies_to"), ["file"] * 2)),
    ("no-basis", _drop("default", "verified_using", "basis")),
    ("basis", _set(("default", "verified_using", "basis"), cm.DETECTED)),
    ("extra", _set(("default", "verified_using", "evidence"), "measured")),
    ("scope-key", _set(("scope", "document"), "urn:d")),
    ("scope-list", _set(("scope", "element"), "urn:e")),
    ("id-empty", _set(("scope", "namespace"), "")),
    ("id-long", _set(("scope", "namespace"), "u" * 2049)),
    ("id-control", _set(("scope", "element", 0), "urn:\x7f")),
    ("id-bidi", _set(("scope", "element", 0), "urn:\u202e")),
    ("id-white-space", _set(("scope", "namespace"), "urn:\u3000")),
    ("id-tag", _set(("scope", "namespace"), "urn:\U000e0041")),
    ("id-number", _set(("scope", "element", 0), 1)),
    ("top", _set(("note",), "n")),
    ("seconds", _set(("setting", "hub_timeout"), "1.0 s")),
    ("seconds-unit", _set(("setting", "hub_timeout"), "1")),
    ("fetch-limit", _set(("setting", "hub_fetch_limit"), "2")),
    ("asked-target", _set(("asked",), {"version": "1"})),
    ("asked-key", _set(("asked",), {"target": "t", "branch": "b"})),
    ("asked-empty", _set(("asked",), {"target": ""})),
    ("asked-long", _set(("asked",), {"target": "t" * 2049})),
    ("asked-map", _set(("asked",), ["t"])),
]


@pytest.mark.parametrize(
    ("fault", "change"), _RUN_FAULTS, ids=[fault for fault, _ in _RUN_FAULTS]
)
def test_the_run_schema_refuses_what_the_merge_refuses(
    fault: str, change: Callable[[_Statement], None]
) -> None:
    statement = _run()
    assert run_record_is_valid(statement) and cs.meets(cs.RUN, statement)
    change(statement)
    assert not run_record_is_valid(statement), fault
    assert not cs.meets(cs.RUN, statement)


_RUN_ACCEPTED: dict[str, Callable[[_Statement], None]] = {
    "no-scope-key": _set(("scope",), {}),
    "id-longest": _set(("scope", "namespace"), "u" * 2048),
    "fewer": _drop("setting", "model_reader"),
    "no-default": _set(("default",), {}),
    "source": _set(("default", "verified_using", "source"), "a"),
    "seconds": _set(("setting", "hub_timeout"), "2.5 s"),
    "fetch-limit": _set(("setting", "hub_fetch_limit"), "fixed"),
    "new-setting": _set(("setting", "hub_file_timeout"), "1 s"),
    "new-setting-longest": _set(("setting", "a" * 64), "x" * 2048),
    "size-long": _set(("setting", "download_size"), f"{10**21} B"),
    "id-non-ascii": _set(("scope", "namespace"), "urn:s\u03b2\U00020000"),
    "asked": _set(("asked",), {"target": "t", "version": "1", "revision": "r"}),
}


@pytest.mark.parametrize("change", _RUN_ACCEPTED.values(), ids=_RUN_ACCEPTED)
def test_the_run_schema_accepts_what_the_merge_accepts(
    change: Callable[[_Statement], None],
) -> None:
    statement = _run()
    change(statement)
    if "source" in statement["default"].get("verified_using", {}):
        statement["default"]["verified_using"]["kind"] = cm.KIND_CONFIG
    assert run_record_is_valid(statement)
    assert cs.meets(cs.RUN, statement)


_Change = Callable[[cm.ConflictRecord], cm.ConflictRecord]


def _with(index: int, **changes: Any) -> _Change:
    def change(record: cm.ConflictRecord) -> cm.ConflictRecord:
        found = list(record.candidates)
        found[index] = replace(found[index], **changes)
        return replace(record, candidates=tuple(found))

    return change


_SAID: list[tuple[str, _Change]] = [
    ("selected-repeated", _with(1, status=cm.SELECTED, slot=cm.CONCLUDED_LICENSE_SLOT)),
    ("no-conclusion-with-selected", lambda r: replace(r, no_conclusion="differs")),
    (
        "candidates-too-few",
        lambda r: replace(r, candidates=r.candidates[:1], grades=()),
    ),
    (
        "candidate-repeated",
        lambda r: replace(r, candidates=r.candidates + r.candidates[2:]),
    ),
    (
        "grade-pair-invalid",
        lambda r: replace(r, grades=(cm.Grade((1, 1), cm.COMPATIBLE),)),
    ),
    (
        "rule-unknown",
        lambda r: replace(r, rules=((cm.CONCLUDED_LICENSE_SLOT, "a-rule"),)),
    ),
    ("rule-slot-not-of-field", lambda r: replace(r, rules=(("name", cm.RULE_LATEST),))),
    ("licence-slot-wrong", _with(1, asserter=cm.OTHER_PARTY)),
    (
        "coexisting-wrong-slot",
        _with(1, slot=cm.CONCLUDED_LICENSE_SLOT, asserter=cm.SBOM_AUTHOR),
    ),
    ("why-not-passed-over", _with(1, reason=cm.NO_CLAIM_NEAR_MISS)),
    ("rule-and-reason", _with(2, rule=cm.RULE_NOT_COMPARABLE)),
    ("reason-not-naming", _with(2, reason=cm.NO_CLAIM_NO_MATCH)),
    ("rule-not-selection", _with(2, reason=None, rule=cm.CONCLUSION_NARROWED)),
    ("passed-over-with-slot", _with(2, slot=cm.DECLARED_LICENSE_SLOT)),
    (
        "tool-missing-matched",
        _with(1, method=cm.MATCHED, technique=cm.TECHNIQUE_LICENSE_TEXT),
    ),
]


@pytest.mark.parametrize(("code", "change"), _SAID, ids=[code for code, _ in _SAID])
def test_the_conflict_schema_refuses_what_the_check_reports(
    code: str, change: _Change
) -> None:
    record = change(_conflict_record())
    assert code in {found.code for found in cm.conflict_problems(record)}
    statement = conflict_statement(record)
    assert not parse_conflict_statement(statement).usable_record
    assert not cs.meets(cs.CONFLICT, statement)


_NOT_SAID: list[tuple[str, str, _Change]] = [
    (
        "grade-pair-invalid",
        cm.LICENSE_FIELD,
        lambda r: replace(r, grades=(cm.Grade((0, 9), cm.COMPATIBLE),)),
    ),
    (
        "grade-pair-repeated",
        cm.LICENSE_FIELD,
        lambda r: replace(r, grades=r.grades + (cm.Grade((1, 0), cm.COMPATIBLE),)),
    ),
    ("slot-not-of-field", "name", _with(0, slot="version")),
    (
        "rule-slot-not-of-field",
        "name",
        lambda r: replace(r, rules=(("version", cm.RULE_LATEST),)),
    ),
]


@pytest.mark.parametrize(
    ("code", "field", "change"), _NOT_SAID, ids=[f"{c}-{f}" for c, f, _ in _NOT_SAID]
)
def test_a_limit_of_the_conflict_schema_is_what_the_list_says(
    code: str, field: str, change: _Change
) -> None:
    """A fault the list calls unsaid, or said in part, passes the schema
    while the check reports it: the list is no stricter than the truth."""
    record = _conflict_record()
    if field != cm.LICENSE_FIELD:
        record = replace(
            record,
            field=field,
            candidates=(
                _candidate(cm.SELECTED, slot=field),
                _candidate(cm.PASSED_OVER, value="b"),
            ),
            grades=(),
            rules=(),
        )
    assert not cm.conflict_problems(record)
    record = change(record)
    assert {found.code for found in cm.conflict_problems(record)} == {code}
    assert cs.meets(cs.CONFLICT, conflict_statement(record))
    rows = {row[0]: row[2] for row in cs.part("checks").code_rows()}
    assert rows[code] in ("no", "in part")


def test_the_limits_with_no_code_are_what_the_list_says() -> None:
    unsorted = _run()
    unsorted["default"]["verified_using"]["applies_to"] = ["model", "file"]
    assert cs.meets(cs.RUN, unsorted) and not run_record_is_valid(unsorted)
    hidden = _run()
    hidden["setting"]["new_one"] = "a\u202e"
    assert cs.meets(cs.RUN, hidden) and not run_record_is_valid(hidden)
    both = _fields()
    both["legacy"]["name"] = {}
    assert cs.meets(cs.FIELDS, both)
    assert {p.code for p in cm.parse_fields_statement_v2(both).problems} == {
        "key-in-both-maps"
    }
    unruled = _fields()
    unruled["source_outcome"][0] = "Source: a | Outcome: used"
    # The reader parses an outcome; its rules are another check's.
    assert not cm.parse_fields_statement_v2(unruled).problems
    assert cm.outcome_text_problems(unruled["source_outcome"][0])
    assert not cs.meets(cs.FIELDS, unruled)
    narrower = _fields()
    narrower["field"]["name"]["resolution"] = []
    assert not cm.parse_fields_statement_v2(narrower).problems
    assert not cs.meets(cs.FIELDS, narrower)


def test_a_legacy_entry_holds_its_notes_as_a_list() -> None:
    """Ruling 1A: ``note`` is a list of exact strings, never one string."""
    value = " | ".join(provenance_note(n) for n in ("a |", "b"))
    statement = json.loads(PitloomV2Encoder().encode({"declared_constraint": value}))
    assert statement["legacy"]["declared_constraint"]["note"] == ["a |", "b"]
    assert cs.meets(cs.FIELDS, statement)
    statement["legacy"]["declared_constraint"]["note"] = "a | | b"
    assert not cs.meets(cs.FIELDS, statement)
