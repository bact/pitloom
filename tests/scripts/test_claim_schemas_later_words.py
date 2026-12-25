# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A closed list is open in a generated schema (step 9, Q5 and Q19): in
each place that holds a word of one, a word registered later is accepted
by the schema and refused by Pitloom's own check, a misspelt one is
refused by both, and a registered one is accepted or refused as the check
says. No rule of a schema refuses a sound record for a later word in it.

See also: ``scripts/claim_schemas/parts.py`` (the word),
``tests/scripts/test_claim_schemas_later_outcome.py`` (an outcome string),
``tests/scripts/test_claim_schemas_open_lists.py`` (no list is closed),
``tests/scripts/test_claim_schemas_rules.py`` (the grids of registered
words) and ``tests/scripts/test_claim_schemas_records.py`` (whole
statements).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
import itertools
import re
from collections.abc import Iterator
from typing import Any, Final

import pytest

from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.assemble.spdx3.run_record_check import run_record_is_valid
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement, parse_conflict_statement
from pitloom.core.claim.technique_names import TECHNIQUE_MERKLE_ROOT
from pitloom.core.run_settings import APPLIES_TO_WORDS
from tests._candidates import candidate, changed
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_Json = dict[str, Any]
_Path = tuple[str | int, ...]

_CLAIM: Final[_Json] = {
    "agrees": [
        {
            "asserter": cm.OTHER_PARTY,
            "basis": cm.DETECTED,
            "kind": cm.KIND_REGISTRY,
            "method": cm.READ,
            "source": "PyPI JSON API",
            "technique": cm.TECHNIQUE_VCS_TAG,
        }
    ],
    "asserter": cm.SBOM_TOOL,
    "basis": cm.MEASURED,
    "change": [cm.CHANGE_CUT],
    "kind": cm.KIND_ARTIFACT_CONTENT,
    "method": cm.DERIVED,
    "rule": cm.RULE_LATEST,
    "source": "m.bin",
    "technique": cm.TECHNIQUE_CONTENT_HASH,
}
_UNMEASURED: Final[_Json] = {
    "asserter": cm.SBOM_TOOL,
    "basis": cm.NOT_MEASURED,
    "kind": cm.KIND_ARTIFACT_CONTENT,
    "reason": cm.REASON_LFS_POINTER,
    "reason_class": "reference",
    "source": "m.bin",
}
_UNREAD: Final[_Json] = {"reason_class": "inconclusive"}
_HEAD: Final = "Source: a | Kind: card | Outcome: refused | Reason: lfs-pointer"
_OUTCOME: Final = f"{_HEAD} | Reason-Class: reference"


def _fields() -> _Json:
    return {
        "schema": cm.FIELDS_SCHEMA_V2,
        "kind": cm.FIELDS_KIND,
        "field": {"a": copy.deepcopy(_CLAIM), "b": dict(_UNMEASURED)},
        "stand_in": {"version": cm.STAND_IN_VERSION},
        "source_outcome": [_OUTCOME],
    }


def _enrichment(claim: _Json) -> _Json:
    return {
        "schema": ENRICHMENT_SCHEMA_URL,
        "kind": "enrichment",
        "field": {"a": {**copy.deepcopy(claim), "value": "v"}},
    }


def _run(claim: _Json) -> _Json:
    default = {**copy.deepcopy(claim), "applies_to": ["file"]}
    return {
        "schema": cm.RUN_SCHEMA,
        "kind": cm.RUN_KIND,
        "setting": {},
        "default": {"verified_using": default},
        "scope": {},
    }


def _conflict() -> _Json:
    """A record with nothing concluded: three candidates, each of its own
    status or why."""
    tool = {
        "asserter": cm.SBOM_TOOL,
        "basis": cm.INFERRED,
        "kind": cm.KIND_ARTIFACT_NAME,
        "method": cm.SYNTHESIZED,
        "source": "m.bin",
        "status": cm.PASSED_OVER,
        "technique": cm.TECHNIQUE_VCS_TAG,
    }
    steps = {key: copy.deepcopy(_CLAIM[key]) for key in ("agrees", "change", "rule")}
    coexisting = {
        "asserter": cm.ORIGINATOR,
        "basis": cm.DECLARED,
        "kind": cm.KIND_MANIFEST,
        "slot": cm.LICENSE_DECLARED_SLOT,
        "source": "pyproject.toml",
        "status": cm.COEXISTING,
        "value": "MIT",
    }
    return {
        "schema": cm.CONFLICT_SCHEMA,
        "kind": cm.CONFLICT_KIND,
        "field": cm.LICENSE_FIELD,
        "candidate": [
            coexisting,
            {**tool, **steps, "eligibility_rule": _SHUT_OUT, "value": "b"},
            {**tool, **_UNREAD, "reason": cm.NO_CLAIM_NEAR_MISS, "value": "c"},
        ],
        "grade": [{"grade": cm.INCOMPATIBLE, "pair": [0, 1]}],
        "rule": {cm.LICENSE_CONCLUDED_SLOT: cm.RULE_LATEST},
        "no_conclusion": cm.NO_CONCLUSION_DIFFERS,
    }


def _later_in_default(statement: _Json) -> bool:
    """Whether a default of a run record holds a word the checks refuse."""
    record = statement["default"]["verified_using"]
    claim = {k: v for k, v in record.items() if k != "applies_to"}
    parsed = cm.parse_claim_record(claim, field="verified_using")
    problems = (*parsed.problems, *cm.default_problems(parsed.claim))
    return bool(problems) or not set(record["applies_to"]) <= set(APPLIES_TO_WORDS)


def _sound(name: str, statement: _Json) -> bool:
    """Whether Pitloom's own checks find no problem in *statement*."""
    if name == cs.RUN:  # a merge reads one whose class is bad, and a later word
        return run_record_is_valid(statement) and not (
            cs.bad_default_class(statement) or _later_in_default(statement)
        )
    if name == cs.CONFLICT:
        read = parse_conflict_statement(statement)  # a bad class is usable
        return read.record is not None and not read.problems
    if name == cs.ENRICHMENT:  # a fields statement with values
        fields = {"schema": cm.FIELDS_SCHEMA_V2, "kind": cm.FIELDS_KIND}
        statement = {**statement, **fields}
    parsed = cm.parse_fields_statement_v2(statement)
    problems = [*parsed.problems]
    for claim in parsed.claims.values():
        problems += cm.claim_problems(claim.claim)
    for text in statement.get("source_outcome", ()):
        problems += cm.outcome_text_problems(text)
    return not problems


_DECLARED: Final = cm.LICENSE_DECLARED_SLOT
_CONCLUDED: Final = cm.LICENSE_CONCLUDED_SLOT
_REASONS: Final = (*cm.VOCABULARIES["reason"], *cm.NO_CONCLUSION_REASONS)
_SHUT_OUT: Final = cm.ELIGIBILITY_NOT_COMPARABLE
_RULES: Final = (*cm.SELECTION_RULES, *cm.CONCLUSION_RULES, _SHUT_OUT)
_TECHNIQUES: Final = tuple(cm.TECHNIQUES_BY_NAME)
#: Each key of a claim record that holds a word, with the words of its
#: name; a candidate has each of them too.
_CLAIM_WORDS: Final[dict[_Path, tuple[str, ...]]] = {
    ("change", 0): cm.CHANGE_KINDS,
    ("asserter",): cm.ASSERTERS,
    ("basis",): cm.BASES,
    ("kind",): cm.SOURCE_KINDS,
    ("method",): cm.METHOD_CLASSES,
    ("technique",): _TECHNIQUES,
    ("rule",): _RULES,
    ("reason",): _REASONS,
    ("reason_class",): cm.REASON_CLASSES,
    ("agrees", 0, "asserter"): cm.ASSERTERS,
    ("agrees", 0, "basis"): cm.BASES,
    ("agrees", 0, "kind"): cm.SOURCE_KINDS,
    ("agrees", 0, "method"): cm.METHOD_CLASSES,
    ("agrees", 0, "technique"): _TECHNIQUES,
}


def _places() -> Iterator[tuple[str, str, _Json, _Path, tuple[str, ...]]]:
    """Each place of a word: its schema, its name there, a sound
    statement, the path in it and the registered words of its name."""
    for path, words in _CLAIM_WORDS.items():
        key = " ".join(str(part) for part in path if part != 0)
        own = str(path[0]).startswith("reason")
        field: _Path = ("field", "b" if own else "a", *path)
        yield cs.FIELDS, f"claim {key}", _fields(), field, words
        if not own:  # an added claim has a value, so no reason
            added = _enrichment(_CLAIM)
            yield cs.ENRICHMENT, f"claim {key}", added, field, words
        default: _Path = ("default", "verified_using", *path)
        run = _run(_UNMEASURED if own else _CLAIM)
        yield cs.RUN, f"default {key}", run, default, words
        in_record: _Path = ("candidate", 2 if own else 1, *path)
        yield cs.CONFLICT, f"candidate {key}", _conflict(), in_record, words
    in_run: _Path = ("default", "verified_using", "applies_to", 0)
    yield cs.RUN, "default applies_to", _run(_CLAIM), in_run, APPLIES_TO_WORDS
    yield cs.FIELDS, "stand_in", _fields(), ("stand_in", "version"), _TECHNIQUES
    rest: list[tuple[str, _Path, tuple[str, ...]]] = [
        ("candidate status", ("candidate", 0, "status"), cm.CANDIDATE_STATUSES),
        ("candidate eligibility_rule", ("candidate", 1, "eligibility_rule"), _RULES),
        ("grade grade", ("grade", 0, "grade"), cm.GRADES),
        ("rule", ("rule", cm.LICENSE_CONCLUDED_SLOT), _RULES),
        ("no_conclusion", ("no_conclusion",), _REASONS),
    ]
    for name, path, words in rest:
        yield cs.CONFLICT, name, _conflict(), path, words
    held = {**_conflict(), **_UNREAD, "no_conclusion": "near-miss"}
    yield cs.CONFLICT, "reason_class", held, ("reason_class",), cm.REASON_CLASSES


_PLACES: Final = list(_places())
_IDS: Final = [f"{place[0].split('-')[0]}-{place[1]}" for place in _PLACES]


def _with(statement: _Json, path: _Path, value: str) -> _Json:
    altered = copy.deepcopy(statement)
    holder: Any = altered
    for key in path[:-1]:
        holder = holder[key]
    last: Any = path[-1]
    assert isinstance(holder, list) or last in holder
    holder[last] = value
    return altered


def _refs(schema: object, path: tuple[str, ...] = ()) -> Iterator[str]:
    """The place of each reference to the word in *schema*, by the keys a
    record has there."""
    if isinstance(schema, dict):
        if schema.get("$ref") == "#/$defs/word":
            skipped = {"$defs", "properties", "items", "additionalProperties"}
            yield " ".join(key for key in path if key not in skipped)
        for key, value in schema.items():
            yield from _refs(value, (*path, key))


def test_the_table_of_places_has_every_word_of_every_schema() -> None:
    names = cs.EVERY
    found = {(name, place) for name in names for place in _refs(cs.schema(name))}
    # A claim with a reason has no value, and an added one has: see below.
    found -= {(cs.ENRICHMENT, f"claim {k}") for k in ("reason", "reason_class")}
    # Read by no check: see test_claim_schemas_artifact_metadata.py.
    found.remove((cs.ARTIFACT_METADATA, "value_type"))
    assert found == {place[:2] for place in _PLACES}
    assert len(_PLACES) == len(found)


def test_an_added_claim_has_no_reason_this_version_knows_a_basis_for() -> None:
    later = _enrichment({**_UNMEASURED, "basis": cs.LATER})
    assert cs.meets(cs.ENRICHMENT, later)
    for basis in cm.BASES:
        added = _enrichment({**_UNMEASURED, "basis": basis})
        assert not cs.meets(cs.ENRICHMENT, added)
        assert not _sound(cs.ENRICHMENT, added)


@pytest.mark.parametrize(
    ("name", "place", "statement", "path", "words"), _PLACES, ids=_IDS
)
def test_a_place_accepts_a_later_word_and_refuses_what_is_wrong(
    name: str, place: str, statement: _Json, path: _Path, words: tuple[str, ...]
) -> None:
    assert _sound(name, statement) and cs.meets(name, statement)
    later = _with(statement, path, cs.LATER)
    assert cs.meets(name, later)
    # An entry of agrees may name any technique.
    assert _sound(name, later) == place.endswith("agrees technique")
    for text in cs.MISSPELT:
        wrong = _with(statement, path, text)
        assert not cs.meets(name, wrong) and not _sound(name, wrong), text
    # A registered word is held as strictly as by the check.
    verdicts = {}
    for word in words:
        known = _with(statement, path, word)
        verdicts[word] = cs.meets(name, known)
        assert verdicts[word] == _sound(name, known), word
    assert any(verdicts.values())


def test_the_spelling_is_the_codes_own_in_python_and_whole() -> None:
    """Read with ``re.search``, as a Python validator does, whose ``$``
    matches before a final line feed."""
    word = cs.part("parts").WORD["word"]
    verdicts = set()
    for size in range(6):
        for parts in itertools.product("a9-A\n", repeat=size):
            text = "".join(parts)
            met = bool(re.search(word["pattern"], text))
            met = met and not re.search(word["not"]["pattern"], text)
            assert met == cm.is_kebab_case(text), repr(text)
            verdicts.add(met)
    assert verdicts == {True, False}


def _word_keys(record: _Json, more: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    """Each one and each two of the keys of *record* that hold a word."""
    names = ("asserter", "basis", "kind", "method", "technique", "reason", *more)
    held = [key for key in names if key in record]
    return [*itertools.combinations(held, 1), *itertools.combinations(held, 2)]


_SOURCES: Final[tuple[cm.SourceRef | None, ...]] = (
    None,
    cm.SourceRef(label="a", kind=cm.KIND_MANIFEST),
    cm.SourceRef(label="a", kind=cm.KIND_FRAGMENT),
    cm.SourceRef(label="a", kind=cm.KIND_LINKED_DOCUMENT),
)
_ONE_OF_A_CLASS: Final = (
    cm.TECHNIQUE_POINTER_OID,
    cm.TECHNIQUE_LIST_SPLIT,
    cm.TECHNIQUE_LICENSE_TEXT,
    cm.TECHNIQUE_CONTENT_HASH,
    cm.TECHNIQUE_VCS_TAG,
)
_WRITTEN: Final[tuple[cm.MethodClass | None, ...]] = (None, *cm.METHOD_CLASSES[1:])


#: What a basis or a class asks beside it.
_BY_BASIS: Final[dict[str, _Json]] = {
    cm.NOT_MEASURED: {"reason": cm.REASON_LFS_POINTER},
    cm.LOWER_BOUND: {"budget": "1 B"},
}
_BY_METHOD: Final[dict[cm.MethodClass | None, _Json]] = {
    cm.MATCHED: {"tool": "t 1", "reference": "r"},
    cm.DERIVED: {"change": cm.ChangeSteps(written="w", kinds=(cm.CHANGE_CUT,))},
}


#: And the one whose claim has no source without a ``synthesized`` method.
_CLAIM_TECHNIQUES: Final = (None, *_ONE_OF_A_CLASS, TECHNIQUE_MERKLE_ROOT)


def _claims() -> Iterator[cm.Claim]:
    """Sound claims, each rule of a claim that reads a word met by some."""
    for source, asserter, method, basis, technique in itertools.product(
        _SOURCES, cm.ASSERTERS, _WRITTEN, cm.BASES, _CLAIM_TECHNIQUES
    ):
        claim = cm.Claim(
            field="f",
            source=source,
            asserter=asserter,
            method=method,
            technique=technique,
            basis=basis,
            **_BY_BASIS.get(basis, {}),
            **_BY_METHOD.get(method, {}),
        )
        if not cm.claim_problems(claim):
            yield claim


def test_no_rule_refuses_a_sound_claim_for_its_later_words() -> None:
    refused = []
    cases = 0
    for claim in _claims():
        record = cm.claim_record(claim)
        assert cs.meets(cs.FIELDS, record, "claim")
        for keys in _word_keys(record):
            cases += 1
            altered = {**record, **dict.fromkeys(keys, cs.LATER)}
            if not cs.meets(cs.FIELDS, altered, "claim"):
                refused.append((keys, record))
    assert not refused and cases > 500


def _records() -> Iterator[cm.ConflictRecord]:
    other = candidate(
        cm.LICENSE_FIELD,
        cm.PASSED_OVER,
        value="other",
        asserter=cm.OTHER_PARTY,
        basis=cm.DECLARED,
        source=cm.SourceRef(label="b", kind=cm.KIND_REGISTRY),
    )
    slots = (None, cm.LICENSE_DECLARED_SLOT, cm.LICENSE_CONCLUDED_SLOT, "name")
    whys = ((None, None), (_SHUT_OUT, None), (None, cm.NO_CLAIM_NEAR_MISS))
    for field in (cm.LICENSE_FIELD, "name"):
        for asserter, status, slot, source, (shut_out, reason) in itertools.product(
            cm.ASSERTERS, cm.CANDIDATE_STATUSES, slots, _SOURCES[1:], whys
        ):
            one = changed(
                other,
                field=field,
                value="v",
                status=status,
                slot=slot,
                asserter=asserter,
                basis=cm.INFERRED if asserter != cm.ORIGINATOR else cm.DECLARED,
                source=source,
                rule=cm.RULE_STRENGTH,
                reason=reason,
                eligibility_rule=shut_out,
            )
            # A licence is selected as the declared one by a named rule.
            rules = ((slot, cm.RULE_LATEST),) if slot == _DECLARED else ()
            both = (one, other)
            record = cm.ConflictRecord(field=field, candidates=both, rules=rules)
            if not cm.conflict_problems(record):
                yield record


def test_no_rule_refuses_a_sound_candidate_for_its_later_words() -> None:
    refused = []
    cases = 0
    for record in _records():
        statement = conflict_statement(record)
        assert cs.meets(cs.CONFLICT, statement)
        candidates: Any = statement["candidate"]
        first = dict(candidates[0])
        for keys in _word_keys(first, ("rule", "status", "eligibility_rule")):
            cases += 1
            candidates[0] = {**first, **dict.fromkeys(keys, cs.LATER)}
            if not cs.meets(cs.CONFLICT, statement):
                refused.append((keys, first))
    assert not refused and cases > 300


@pytest.mark.parametrize(
    "path",
    [("candidate", 0, "slot"), ("rule",)],
    ids=["candidate", "rule"],
)
def test_a_licence_slot_named_later_is_accepted_by_its_spelling(path: _Path) -> None:
    for slot, accepted in (
        ("slot_of_later", True),
        ("Declared License", False),
        ("slot-of-later", False),
        ("slot_of_later\n", False),
        ("", False),
    ):
        statement = _conflict()
        if path[0] == "rule":
            statement["rule"] = {slot: cm.RULE_LATEST}
        else:
            statement = _with(statement, path, slot)
        assert cs.meets(cs.CONFLICT, statement) == accepted, slot
        assert not _sound(cs.CONFLICT, statement), slot


def test_a_name_of_a_setting_or_slot_is_whole_in_python_too() -> None:
    """Read with ``re.search`` (see the test of a word above)."""
    run = cs.schema(cs.RUN)["properties"]["setting"]["propertyNames"]
    conflict = cs.schema(cs.CONFLICT)
    slot = conflict["$defs"]["licence_candidate"]["properties"]["slot"]
    rules = [rule.get("then", {}).get("properties", {}) for rule in conflict["allOf"]]
    (names,) = [
        found["rule"]["propertyNames"]
        for found in rules
        if "propertyNames" in found.get("rule", {})
    ]
    for name in (run, slot, names):
        for text, met in (("a_b", True), ("a_b\n", False)):
            assert re.search(name["pattern"], text)
            assert bool(re.search(name["not"]["pattern"], text)) != met


@pytest.mark.parametrize(
    ("slots", "accepted"),
    [
        ((_CONCLUDED, "slot_of_later"), True),
        ((_DECLARED, "slot_of_later"), True),
        ((_DECLARED, _CONCLUDED, "slot_of_later"), True),
        (("slot_of_later", "slot_of_later"), True),
        ((_CONCLUDED, _CONCLUDED, "slot_of_later"), False),
        ((_DECLARED, _DECLARED, "slot_of_later"), False),
    ],
    ids=["concluded", "declared", "three", "twice", "two-concluded", "two-declared"],
)
def test_a_licence_selected_in_a_later_slot_is_not_counted(
    slots: tuple[str, ...], accepted: bool
) -> None:
    statement = _conflict()
    del statement["no_conclusion"]
    statement["rule"] = dict.fromkeys(slots, cm.RULE_LATEST)
    statement["candidate"] = [
        {
            "asserter": cm.ORIGINATOR if slot == _DECLARED else cm.SBOM_AUTHOR,
            "basis": cm.DECLARED,
            "kind": cm.KIND_CONFIG,
            "slot": slot,
            "source": "pyproject.toml",
            "status": cm.SELECTED,
            "value": f"v{index}",
        }
        for index, slot in enumerate(slots)
    ]
    assert cs.meets(cs.CONFLICT, statement) == accepted
    # Beside nothing concluded: a later slot need not be a conclusion.
    statement["no_conclusion"] = cm.NO_CONCLUSION_DIFFERS
    assert cs.meets(cs.CONFLICT, statement) == (accepted and _CONCLUDED not in slots)
