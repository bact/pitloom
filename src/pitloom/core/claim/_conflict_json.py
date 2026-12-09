# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The JSON statement of a conflict record, its reader, and the order of
a record's candidates.

:func:`conflict_statement` writes a
:class:`~pitloom.core.claim._records.ConflictRecord` as the object of a
``conflict`` Annotation (:data:`~pitloom.core.claim._vocab.CONFLICT_SCHEMA`):

- ``schema``, ``kind``, ``field``;
- ``candidate``, a list in the order of the record. A candidate is flat:
  the keys of a claim record
  (:func:`~pitloom.core.claim._string.claim_record`, which writes them:
  ``source``, ``kind``, ``location``, ``container``, ``asserter``,
  ``method``, ``technique``, ``tool``, ``basis``, ``reason``, ``rule``,
  ``value``, ``note``) and its own, :data:`CANDIDATE_OWN_KEYS`;
- ``rule``, a map from slot to rule; ``grade``, a list of
  ``{"pair": [i, j], "grade": <word>}``; ``no_conclusion``.

``None`` and an empty tuple are not written: a ``passed-over`` candidate
has no ``slot`` key, a record with no rule no ``rule``. Every string goes
through :func:`pitloom.core.provenance.sanitize_provenance_text`, as a
claim's does (a ``|`` becomes ``/``), so a selected candidate reads as
its standing claim. Every object has its keys in the order of RFC 8785.

:func:`parse_conflict_statement` is the inverse. :func:`ordered_conflict`
puts the candidates and grades of a record its builder made in one order.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._check_conflict` (the rules of a
record), :mod:`pitloom.core.claim._fields` (the reader of a claim record).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Final, TypeGuard, TypeVar

from pitloom.core.claim._check_conflict import conflict_problems
from pitloom.core.claim._fields import parse_claim_record
from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._records import Candidate, Claim, ConflictRecord, Grade
from pitloom.core.claim._string import KEY_ORDER, claim_record, vocabulary_member
from pitloom.core.claim._vocab import (
    CANDIDATE_STATUSES,
    COEXISTING,
    CONFLICT_KIND,
    CONFLICT_SCHEMA,
    GRADES,
    PASSED_OVER,
    SELECTED,
)
from pitloom.core.provenance import sanitize_provenance_text

__all__ = [
    "CANDIDATE_CLAIM_KEYS",
    "CANDIDATE_OWN_KEYS",
    "CONFLICT_STATEMENT_KEYS",
    "ParsedConflict",
    "conflict_statement",
    "ordered_conflict",
    "parse_conflict_statement",
]

_T = TypeVar("_T", bound=str)
_V = TypeVar("_V")

#: Every key a conflict statement may hold.
CONFLICT_STATEMENT_KEYS: Final[frozenset[str]] = frozenset(
    {"schema", "kind", "field", "candidate", "rule", "grade", "no_conclusion"}
)
#: The keys of a candidate that a claim record has not: ``fragment``, the
#: fragment file a candidate of a merge-made record came from.
CANDIDATE_OWN_KEYS: Final[frozenset[str]] = frozenset(
    {"status", "slot", "ref", "value_type", "fragment"}
)
#: The keys of a claim record that a candidate may hold.
CANDIDATE_CLAIM_KEYS: Final[frozenset[str]] = frozenset(
    {
        "source",
        "kind",
        "location",
        "container",
        "asserter",
        "method",
        "technique",
        "tool",
        "basis",
        "reason",
        "rule",
        "value",
        "note",
    }
)
#: The keys of a claim record that a candidate has no place for.
_NOT_A_CANDIDATE_KEY: Final[tuple[str, ...]] = tuple(
    sorted({key.lower() for key in KEY_ORDER} - CANDIDATE_CLAIM_KEYS)
)
_GRADE_KEYS: Final[frozenset[str]] = frozenset({"pair", "grade"})
#: The place of each status in the order of the candidates.
_STATUS_RANK: Final[Mapping[str, int]] = {SELECTED: 0, COEXISTING: 1, PASSED_OVER: 2}


def _key_order(key: str) -> bytes:
    """The sort key of an object's *key* in RFC 8785: its UTF-16 code
    units."""
    return key.encode("utf-16-be", "surrogatepass")


def _sorted(found: Mapping[str, _V]) -> dict[str, _V]:
    return dict(sorted(found.items(), key=lambda item: _key_order(item[0])))


def _candidate_record(field: str, candidate: Candidate) -> dict[str, str | list[str]]:
    """*candidate* as an object: its facets as the claim record of the
    claim it is, then its own keys."""
    claim = Claim(
        field=field,
        source=candidate.source,
        asserter=candidate.asserter,
        method=candidate.method,
        technique=candidate.technique,
        tool=candidate.tool,
        basis=candidate.basis,
        reason=candidate.reason,
        rule=candidate.rule,
        value=candidate.value,
        note=candidate.note,
    )
    found = claim_record(claim)
    own = {
        "status": candidate.status,
        "slot": candidate.slot,
        "ref": candidate.ref,
        "value_type": candidate.value_type,
        "fragment": candidate.fragment,
    }
    for key, value in own.items():
        if value is not None:
            found[key] = sanitize_provenance_text(value)
    return _sorted(found)


def conflict_statement(record: ConflictRecord) -> dict[str, object]:
    """*record* as the object of its Annotation, for JSON (the module's
    docstring has the keys): the candidates and the grades in the order
    given, the rules sorted by slot. ``schema`` and ``kind`` are the
    constants, whatever the record holds; its *element* is the
    Annotation's subject and is not written. Of a slot given two rules
    the first is written.

    The record is written as it is:
    :func:`~pitloom.core.claim._check_conflict.conflict_problems` says
    whether it may be written."""
    statement: dict[str, object] = {
        "schema": CONFLICT_SCHEMA,
        "kind": CONFLICT_KIND,
        "field": sanitize_provenance_text(record.field),
        "candidate": [
            _candidate_record(record.field, candidate)
            for candidate in record.candidates
        ],
    }
    rules: dict[str, str] = {}
    for slot, rule in record.rules:
        rules.setdefault(sanitize_provenance_text(slot), sanitize_provenance_text(rule))
    if rules:
        statement["rule"] = _sorted(rules)
    if record.grades:
        statement["grade"] = [
            {"grade": sanitize_provenance_text(grade.grade), "pair": list(grade.pair)}
            for grade in record.grades
        ]
    if record.no_conclusion is not None:
        statement["no_conclusion"] = sanitize_provenance_text(record.no_conclusion)
    return _sorted(statement)


@dataclass(frozen=True, kw_only=True)
class ParsedConflict:
    """What :func:`parse_conflict_statement` read: the *record*, ``None``
    when the statement cannot be read whole, and the *problems* met, those
    of the statement's shape or, for a statement read whole, those of
    :func:`~pitloom.core.claim._check_conflict.conflict_problems`. A
    reader takes the record from :attr:`usable_record`, never from
    *record* alone: *record* is for a report of what was read."""

    record: ConflictRecord | None = None
    problems: tuple[ClaimProblem, ...] = ()

    @property
    def usable_record(self) -> ConflictRecord | None:
        """The record, when it was read whole and breaks no rule; else
        ``None``."""
        if self.problems:
            return None
        return self.record


class _Reader:
    """The values of one object at *place* (``""``: the statement), the
    problems met added to *problems*."""

    def __init__(
        self, values: Mapping[object, object], place: str, problems: list[ClaimProblem]
    ) -> None:
        self.values = values
        self.place = place
        self.problems = problems

    def at(self, key: str) -> str:
        """The place of *key*."""
        if self.place:
            return f"{self.place}.{key}"
        return key

    def text(self, key: str) -> str | None:
        """The string value of *key*, ``None`` when absent; another type
        (``null`` too) is a problem."""
        if key not in self.values:
            return None
        value = self.values[key]
        if isinstance(value, str):
            return value
        self.problems.append(problem("value-not-string", self.at(key)))
        return None

    def required(self, key: str) -> str | None:
        """As :meth:`text`; an absent *key* is a problem too."""
        if key not in self.values:
            self.problems.append(problem("key-missing", self.at(key)))
        return self.text(key)

    def term(self, key: str, vocabulary: tuple[_T, ...]) -> _T | None:
        """As :meth:`required`, the value a member of *vocabulary*; one
        outside it is a problem."""
        found = self.required(key)
        if found is None:
            return None
        member = vocabulary_member(found, vocabulary)
        if member is None:
            self.problems.append(problem("value-not-in-list", self.at(key)))
        return member

    def entries(self, key: str) -> list[object]:
        """The list value of *key*, none when absent; no list, or an empty
        one, is a problem."""
        if key not in self.values:
            return []
        value = self.values[key]
        if not isinstance(value, list):
            self.problems.append(problem("list-not-array", self.at(key)))
            return []
        if not value:
            self.problems.append(problem("list-empty", self.at(key)))
        return value

    def unknown(self, allowed: frozenset[str]) -> bool:
        """Whether a key is outside *allowed* (a problem, at the place)."""
        if set(self.values) <= allowed:
            return False
        self.problems.append(problem("unknown-key", self.place))
        return True


def _candidate(
    entry: object, place: str, field: str, problems: list[ClaimProblem]
) -> Candidate | None:
    if not isinstance(entry, Mapping):
        problems.append(problem("entry-not-object", place))
        return None
    reader = _Reader(entry, place, problems)
    status = reader.term("status", CANDIDATE_STATUSES)
    facets = dict(entry)
    for key in CANDIDATE_OWN_KEYS:
        facets.pop(key, None)
    for key in _NOT_A_CANDIDATE_KEY:
        if key in facets:
            problems.append(problem("unknown-key", reader.at(key)))
    parsed = parse_claim_record(facets, field=field)
    problems += [problem(item.code, reader.at(item.place)) for item in parsed.problems]
    claim = parsed.claim
    if "value" not in entry:
        problems.append(problem("key-missing", reader.at("value")))
    if status is None or claim.value is None:
        return None
    return Candidate(
        value=claim.value,
        status=status,
        slot=reader.text("slot"),
        asserter=claim.asserter,
        basis=claim.basis,
        method=claim.method,
        technique=claim.technique,
        tool=claim.tool,
        source=claim.source,
        ref=reader.text("ref"),
        value_type=reader.text("value_type"),
        note=claim.note,
        rule=claim.rule,
        reason=claim.reason,
        fragment=reader.text("fragment"),
    )


def _rules(
    statement: Mapping[object, object], problems: list[ClaimProblem]
) -> tuple[tuple[str, str], ...]:
    """The ``(slot, rule)`` pairs of the map ``rule``, in the order of
    RFC 8785; absent, none; no object, or empty, none (a problem). A rule
    that is no string is at ``rule[<n>]``, *n* counting the slots in that
    order, as the checks count them."""
    if "rule" not in statement:
        return ()
    value = statement["rule"]
    if not isinstance(value, Mapping):
        problems.append(problem("map-not-object", "rule"))
        return ()
    if not value:
        problems.append(problem("map-empty", "rule"))
    slots: dict[str, object] = {}
    for slot, rule in value.items():
        if isinstance(slot, str):
            slots[slot] = rule
        else:
            problems.append(problem("key-not-string", "rule"))
    found: list[tuple[str, str]] = []
    for index, (slot, rule) in enumerate(_sorted(slots).items()):
        if isinstance(rule, str):
            found.append((slot, rule))
        else:
            problems.append(problem("value-not-string", f"rule[{index}]"))
    return tuple(found)


def _is_place(value: object) -> TypeGuard[int]:
    """Whether *value* is an integer; a JSON ``true`` is none (``bool`` is
    an ``int`` in Python)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _places(value: object) -> tuple[int, int] | None:
    """*value* as a pair of places: a list of two integers, else ``None``."""
    if not isinstance(value, list) or len(value) != 2:
        return None
    first, second = value
    if not _is_place(first) or not _is_place(second):
        return None
    return first, second


def _grade(entry: object, place: str, problems: list[ClaimProblem]) -> Grade | None:
    if not isinstance(entry, Mapping):
        problems.append(problem("entry-not-object", place))
        return None
    reader = _Reader(entry, place, problems)
    if reader.unknown(_GRADE_KEYS):
        return None
    grade = reader.term("grade", GRADES)
    pair = _places(entry.get("pair"))
    if pair is None:
        problems.append(problem("pair-not-places", reader.at("pair")))
        return None
    if grade is None:
        return None
    return Grade(pair, grade)


def parse_conflict_statement(
    statement: object, *, element: str | None = None
) -> ParsedConflict:
    """The :class:`~pitloom.core.claim._records.ConflictRecord` of
    *element* that *statement*, a conflict statement as read from JSON,
    holds, with the problems met; never raises.

    The inverse of :func:`conflict_statement`: the statement it wrote of
    a record that breaks no rule comes back equal, with ``schema`` and
    ``kind`` set, the rules in the order of their slots (RFC 8785), and a
    value the sanitiser changed as its sanitised text. What the printer
    does not write does not come back: an empty tuple ``location`` reads
    as ``None`` (the checks report such a location).

    Nothing is guessed and no part is left out: a statement of another
    schema or kind, one that is no object, a key that is not the
    statement's, a candidate's or a grade's, a value of the wrong type or
    outside its closed list, a missing ``field``, ``candidate``,
    ``status``, ``value``, ``pair`` or ``grade``, or an empty list or map
    gives no record (the places of ``grade`` count the candidates, so one
    left out would move them). A statement read whole gives its record,
    and the problems of
    :func:`~pitloom.core.claim._check_conflict.conflict_problems`."""
    if not isinstance(statement, Mapping) or statement.get("schema") != CONFLICT_SCHEMA:
        return ParsedConflict(problems=(problem("statement-schema-wrong"),))
    if set(statement) - CONFLICT_STATEMENT_KEYS:
        return ParsedConflict(problems=(problem("statement-key-unknown"),))
    problems: list[ClaimProblem] = []
    if statement.get("kind") != CONFLICT_KIND:
        problems.append(problem("statement-kind-wrong", "kind"))
    reader = _Reader(statement, "", problems)
    field = reader.required("field")
    if "candidate" not in statement:
        problems.append(problem("key-missing", "candidate"))
    candidates: list[Candidate] = []
    for index, entry in enumerate(reader.entries("candidate")):
        candidate = _candidate(entry, f"candidate[{index}]", _text(field), problems)
        if candidate is not None:
            candidates.append(candidate)
    grades: list[Grade] = []
    for index, entry in enumerate(reader.entries("grade")):
        grade = _grade(entry, f"grade[{index}]", problems)
        if grade is not None:
            grades.append(grade)
    rules = _rules(statement, problems)
    no_conclusion = reader.text("no_conclusion")
    if problems or field is None:
        return ParsedConflict(problems=tuple(problems))
    record = ConflictRecord(
        field=field,
        candidates=tuple(candidates),
        element=element,
        grades=tuple(grades),
        rules=rules,
        no_conclusion=no_conclusion,
        schema=CONFLICT_SCHEMA,
        kind=CONFLICT_KIND,
    )
    return ParsedConflict(record=record, problems=conflict_problems(record))


def _text(value: str | None) -> str:
    if value is None:
        return ""
    return value


def _candidate_order(
    field: str, candidate: Candidate
) -> tuple[int, str, str, str, str]:
    label = None
    if candidate.source is not None:
        label = candidate.source.label
    rank = _STATUS_RANK.get(candidate.status, len(_STATUS_RANK))
    # The whole candidate as written breaks a tie of the four: two that
    # differ in any key written have one order, whatever order is given.
    written = json.dumps(_candidate_record(field, candidate))
    return rank, _text(candidate.slot), candidate.value, _text(label), written


def ordered_conflict(record: ConflictRecord) -> ConflictRecord:
    """*record* in the one order of its candidates and grades, whatever
    order its builder met them in.

    The candidates: by status (``selected``, ``coexisting``,
    ``passed-over``, any other word last), then slot, value and source
    label, then by everything else a candidate writes (its JSON text);
    only candidates written alike keep the order given (the checks
    report equal candidates). The grades: each pair names the new places
    of its two candidates, the lower first (a place outside the list
    stays as given), and the grades are sorted by pair, then word. The
    printer writes the order it is given."""
    order = sorted(
        range(len(record.candidates)),
        key=lambda index: _candidate_order(record.field, record.candidates[index]),
    )
    moved = {old: new for new, old in enumerate(order)}
    grades: list[Grade] = []
    for grade in record.grades:
        first, second = (moved.get(place, place) for place in grade.pair)
        grades.append(Grade((min(first, second), max(first, second)), grade.grade))
    grades.sort(key=lambda grade: (grade.pair, grade.grade))
    return replace(
        record,
        candidates=tuple(record.candidates[index] for index in order),
        grades=tuple(grades),
    )
