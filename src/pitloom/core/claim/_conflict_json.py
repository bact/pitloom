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
  the keys of its claim's record
  (:func:`~pitloom.core.claim._string.claim_record`, which writes them)
  and its own, :data:`CANDIDATE_OWN_KEYS`;
- ``rule``, a map from slot to rule; ``grade``, a list of
  ``{"pair": [i, j], "grade": <word>}``; ``no_conclusion`` and, when it
  is a no-claim reason, its ``reason_class``.

``None`` and an empty tuple are not written: a ``passed-over`` candidate
has no ``slot`` key, a record with no rule no ``rule``. Every string goes
through :func:`pitloom.core.provenance.provenance_json_text`, as a
claim's does (a ``|`` is kept), so a selected candidate reads as
its standing claim. Every object has its keys in the order of RFC 8785.

:func:`parse_conflict_statement` is the inverse. :func:`ordered_conflict`
puts the candidates and grades of a record its builder made in one order.

The records of project metadata are written with this module
(:mod:`pitloom.assemble.spdx3._document_conflicts`).

See also: :mod:`pitloom.core.claim._check_conflict` (the rules of a
record), :mod:`pitloom.core.claim._fields` (the reader of a claim record).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass, replace
from typing import Final, TypeGuard, TypeVar

from pitloom.core.claim._candidate_json import (
    CANDIDATE_OWN_KEYS,
    candidate_record,
    candidate_text,
)
from pitloom.core.claim._check_conflict import conflict_problems
from pitloom.core.claim._fields import parse_claim_record
from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._reasons import reason_class, record_class_problem
from pitloom.core.claim._records import Candidate, ConflictRecord, Grade
from pitloom.core.claim._terms import vocabulary_member
from pitloom.core.claim._vocab import (
    CANDIDATE_STATUSES,
    COEXISTING,
    CONFLICT_KIND,
    CONFLICT_SCHEMA,
    GRADES,
    PASSED_OVER,
    SELECTED,
)
from pitloom.core.claim._vocab_outcome import NO_CONCLUSION_OWN
from pitloom.core.claim.class_problems import blocking
from pitloom.core.provenance import provenance_json_text

__all__ = [
    "CANDIDATE_OWN_KEYS",
    "CONFLICT_STATEMENT_KEYS",
    "ParsedConflict",
    "conflict_statement",
    "ordered_conflict",
    "parse_conflict_statement",
    "record_escaped",
]

_T = TypeVar("_T", bound=str)
_V = TypeVar("_V")

#: Every key a conflict statement may hold.
CONFLICT_STATEMENT_KEYS: Final[frozenset[str]] = frozenset(
    {
        "schema",
        "kind",
        "field",
        "candidate",
        "rule",
        "grade",
        "no_conclusion",
        "reason_class",
    }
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
        "field": provenance_json_text(record.field),
        "candidate": [candidate_record(candidate) for candidate in record.candidates],
    }
    rules: dict[str, str] = {}
    for slot, rule in record.rules:
        rules.setdefault(provenance_json_text(slot), provenance_json_text(rule))
    if rules:
        statement["rule"] = _sorted(rules)
    if record.grades:
        statement["grade"] = [
            {"grade": provenance_json_text(grade.grade), "pair": list(grade.pair)}
            for grade in record.grades
        ]
    if record.no_conclusion is not None:
        statement["no_conclusion"] = provenance_json_text(record.no_conclusion)
        found = reason_class(record.no_conclusion)
        if found is not None:
            statement["reason_class"] = found
    return _sorted(statement)


def _strings(value: object) -> Iterator[str]:
    """Each string *value*, of a dataclass made a dict, holds."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        yield from _strings(tuple(value.values()))
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def record_escaped(record: ConflictRecord) -> bool:
    """Whether :func:`conflict_statement` escapes a character of *record*."""
    return any(provenance_json_text(one) != one for one in _strings(asdict(record)))


@dataclass(frozen=True, kw_only=True)
class ParsedConflict:
    """What :func:`parse_conflict_statement` read: the *record*, ``None``
    when the statement cannot be read whole, and the *problems* met, those
    of the statement's shape or, for a statement read whole, those of
    :func:`~pitloom.core.claim._check_conflict.conflict_problems`.

    A caller takes the record from :attr:`usable_record`, never from
    *record* alone: a record that breaks a rule is in *record* too.
    *record* stays public for a report of what was read and for the
    round-trip tests of records that break a rule."""

    record: ConflictRecord | None = None
    problems: tuple[ClaimProblem, ...] = ()

    @property
    def usable_record(self) -> ConflictRecord | None:
        """The record, when it was read whole and breaks no rule (a bad
        reason class aside); else ``None``."""
        if blocking(self.problems):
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
    entry: object,
    place: str,
    field: str,
    problems: list[ClaimProblem],
    *,
    keep_unread: bool,
) -> Candidate | None:
    if not isinstance(entry, Mapping):
        problems.append(problem("entry-not-object", place))
        return None
    reader = _Reader(entry, place, problems)
    status = reader.term("status", CANDIDATE_STATUSES)
    facets = dict(entry)
    for key in CANDIDATE_OWN_KEYS:
        facets.pop(key, None)
    parsed = parse_claim_record(facets, field=field, keep_unread=keep_unread)
    problems += [problem(item.code, reader.at(item.place)) for item in parsed.problems]
    claim = parsed.claim
    if "value" not in entry:
        problems.append(problem("key-missing", reader.at("value")))
    if status is None:
        return None
    return Candidate(
        claim=claim,
        status=status,
        slot=reader.text("slot"),
        ref=reader.text("ref"),
        value_type=reader.text("value_type"),
        fragment=reader.text("fragment"),
        eligibility_rule=reader.text("eligibility_rule"),
    )


def _rules(
    statement: Mapping[object, object], problems: list[ClaimProblem]
) -> tuple[tuple[str, str], ...]:
    """The ``(slot, rule)`` pairs of the map ``rule``, in the order of
    RFC 8785; absent, none; no object, or empty, none (a problem). A rule
    that is no string is left out and reported at ``rule[<n>]``, *n*
    counting every slot of the map in that order, the unreadable ones
    too (the checks count the pairs of a record, so the two agree only
    for a map read whole, the one case a record is given)."""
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
    statement: object, *, element: str | None = None, keep_unread: bool = False
) -> ParsedConflict:
    """The :class:`~pitloom.core.claim._records.ConflictRecord` of
    *element* that *statement*, a conflict statement as read from JSON,
    holds, with the problems met; never raises.

    The inverse of :func:`conflict_statement`: the statement it wrote of
    a record that breaks no rule, each claim's :attr:`Claim.tool` holding
    the one ``Tool``, comes back equal, with ``schema`` and ``kind`` set,
    the rules in the order of their slots (RFC 8785), and a value the
    sanitiser changed as its sanitised text. The tool of a claim's
    ``change`` comes back as :attr:`Claim.tool`, as from
    :func:`~pitloom.core.claim._fields.parse_claim_record`. What the
    printer does not write does not come back: *element* is the caller's,
    and an empty tuple ``location`` reads as ``None`` (the checks report
    such a location).

    Nothing is guessed and no part is left out: a statement of another
    schema or kind, one that is no object, a key that is not the
    statement's, a candidate's or a grade's, a value of the wrong type or
    outside its closed list, a missing ``field``, ``candidate``,
    ``status``, ``value``, ``pair`` or ``grade``, or an empty list or map
    gives no record (the places of ``grade`` count the candidates, so one
    left out would move them). A bad reason class alone costs nothing
    (:mod:`pitloom.core.claim.class_problems`). A statement read whole gives
    its record, its class problems and the problems of
    :func:`~pitloom.core.claim._check_conflict.conflict_problems`.
    *keep_unread*: an entry of ``agrees`` that cannot be read does not
    stop the record being read
    (:func:`~pitloom.core.claim._agrees.parse_agrees`)."""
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
        candidate = _candidate(
            entry,
            f"candidate[{index}]",
            _text(field),
            problems,
            keep_unread=keep_unread,
        )
        if candidate is not None:
            candidates.append(candidate)
    grades: list[Grade] = []
    for index, entry in enumerate(reader.entries("grade")):
        grade = _grade(entry, f"grade[{index}]", problems)
        if grade is not None:
            grades.append(grade)
    rules = _rules(statement, problems)
    no_conclusion = reader.text("no_conclusion")
    code = record_class_problem(
        no_conclusion,
        statement,
        no_reason=no_conclusion in NO_CONCLUSION_OWN,
    )
    if code is not None:
        problems.append(problem(code, "reason_class"))
    if blocking(problems) or field is None:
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
    return ParsedConflict(
        record=record, problems=(*problems, *conflict_problems(record))
    )


def _text(value: str | None) -> str:
    if value is None:
        return ""
    return value


def _candidate_order(candidate: Candidate) -> tuple[int, str, str, str, str]:
    claim, label = candidate.claim, None
    if claim.source is not None:
        label = claim.source.label
    rank = _STATUS_RANK.get(candidate.status, len(_STATUS_RANK))
    # The whole candidate as written breaks a tie of the four: two that
    # are written differently have one order, whatever order is given
    # (two written alike are a problem of the checks).
    written = candidate_text(candidate)
    return rank, _text(candidate.slot), _text(claim.value), _text(label), written


def ordered_conflict(record: ConflictRecord) -> ConflictRecord:
    """*record* in the one order of its candidates and grades, whatever
    order its builder met them in.

    The candidates: by status (``selected``, ``coexisting``,
    ``passed-over``, any other word last), then slot, value and source
    label, then by everything else a candidate writes (its JSON text);
    only candidates written alike keep the order given, and the checks
    report those (``candidate-repeated``). The grades: each pair names the new places
    of its two candidates, the lower first (a place outside the list
    stays as given), and the grades are sorted by pair, then word. The
    printer writes the order it is given."""
    order = sorted(
        range(len(record.candidates)),
        key=lambda index: _candidate_order(record.candidates[index]),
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
