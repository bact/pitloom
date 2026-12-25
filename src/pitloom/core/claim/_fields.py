# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The versions of a ``fields`` provenance statement, the reader of the
JSON record of a claim, and the reader of a version 2 statement.

A ``fields`` statement is the JSON of one provenance Annotation of an
element. Its ``schema`` is the marker a reader picks the parser by, never
the keys of an entry:

- version 1 (:data:`FIELDS_SCHEMA_V1`): ``{"schema": ..., "kind":
  "fields", "fields": {<field>: <today's parsed entry>}}``;
- version 2 (:data:`FIELDS_SCHEMA_V2`): ``{"schema": ..., "kind":
  "fields", "field": {<field>: <claim record>}, "legacy": {<field>:
  <today's parsed entry>}, "stand_in": {<field>: <stand-in technique>},
  "source_outcome": [<outcome string>]}``. ``field`` holds the entries in
  the claim form (:func:`~pitloom.core.claim._string.claim_record`; a list
  of records for a field two sources state), ``legacy`` those of the areas
  not yet written in it, as version 1 writes them, ``stand_in`` the fields
  whose value is a stand-in (no claim), and ``source_outcome`` the
  element's source outcomes
  (:func:`~pitloom.core.claim._outcome.outcome_string`), in the order the
  sources were tried. A field is in one map only, and an empty map or
  list is left out.

The merge reads a statement through
:class:`pitloom.assemble.spdx3._provenance_fields_read.FieldsAnnotation`;
a drift test holds the two readers equal
(``tests/assemble/test_provenance_fields_read.py``).

See also: :mod:`pitloom.core.claim._string` (the record and the string)
and :mod:`pitloom.core.claim._text` (the marker of a claim string).
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Mapping
from typing import Final, Literal, TypeVar

from pitloom.core.claim._agrees import parse_agrees
from pitloom.core.claim._outcome import (
    SOURCE_OUTCOME_KEY,
    ParsedOutcome,
    parse_outcome_string,
)
from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._reasons import record_class_problem
from pitloom.core.claim._records import Claim, SourceRef
from pitloom.core.claim._string import (
    KEY_ORDER,
    ParsedClaim,
    record_key,
)
from pitloom.core.claim._terms import change_kinds, change_steps, vocabulary_member
from pitloom.core.claim._vocab import (
    ASSERTERS,
    BASES,
    METHOD_CLASSES,
    SCHEMA_BASE,
    SOURCE_KINDS,
    STAND_IN_TECHNIQUES,
    StandInTechnique,
)
from pitloom.core.claim.numbered_keys import NumberedValues, parse_numbered
from pitloom.core.provenance import PROVENANCE_SEGMENT_KEYS

__all__ = [
    "FIELDS_KIND",
    "FIELDS_SCHEMA_V1",
    "FIELDS_SCHEMA_V2",
    "STAND_IN_MAP",
    "V2_STATEMENT_KEYS",
    "FieldsStatement",
    "fields_statement_version",
    "parse_claim_record",
    "parse_fields_statement_v2",
]

#: The ``schema`` of a version 1 ``fields`` statement, as written today.
FIELDS_SCHEMA_V1: Final = SCHEMA_BASE + "fields/1"
#: The ``schema`` of a version 2 ``fields`` statement.
FIELDS_SCHEMA_V2: Final = SCHEMA_BASE + "fields/2"
#: The ``kind`` of a ``fields`` statement, either version.
FIELDS_KIND: Final = "fields"

#: The map of claim records of a version 2 statement (a name is singular).
_CLAIMS_MAP: Final = "field"
_LEGACY_MAP: Final = "legacy"
#: The map of the stand-in marks of a version 2 statement.
STAND_IN_MAP: Final = "stand_in"
#: Every key a version 2 statement may hold (``source_outcome``, the list
#: of source outcomes: its name ruled by the owner, 2026-12-09).
V2_STATEMENT_KEYS: Final[frozenset[str]] = frozenset(
    {"schema", "kind", _CLAIMS_MAP, _LEGACY_MAP, STAND_IN_MAP, SOURCE_OUTCOME_KEY}
)
#: Every key of a claim record (:func:`~._string.record_key` of the string's).
_RECORD_KEYS: Final[frozenset[str]] = frozenset(record_key(key) for key in KEY_ORDER)
#: The keys of a version 1 entry that a record does not have
#: (``evidence``, ``role``, ``normalized-from``, ...), and its numbered
#: keys (``resolution-1``).
_V1_KEYS: Final[frozenset[str]] = (
    frozenset(key.lower() for key in PROVENANCE_SEGMENT_KEYS | {"Evidence"})
    - _RECORD_KEYS
)
_V1_NUMBERED: Final = re.compile(r"(?:resolution|expansion)-[0-9]+")
_SOURCE_PARTS: Final[tuple[str, ...]] = (
    "container",
    "kind",
    "listed",
    "location",
)

_T = TypeVar("_T", bound=str)


def fields_statement_version(statement: object) -> Literal[1, 2] | None:
    """The version of the ``fields`` statement *statement* (a JSON object
    as read), by its ``schema`` alone; ``None`` for anything else."""
    if not isinstance(statement, Mapping):
        return None
    schema = statement.get("schema")
    if schema == FIELDS_SCHEMA_V1:
        return 1
    if schema == FIELDS_SCHEMA_V2:
        return 2
    return None


class _RecordReader:
    """The values of one claim record, with the problems met."""

    def __init__(self, record: Mapping[str, object]) -> None:
        self.values: dict[str, object] = {}
        self.problems: list[ClaimProblem] = []
        ordered = sorted(record.items(), key=lambda item: str(item[0]))
        for index, (key, value) in enumerate(ordered):
            if key in _RECORD_KEYS:
                self.values[key] = value
            elif key in _V1_KEYS or _V1_NUMBERED.fullmatch(str(key)):
                self.problems.append(problem("legacy-key", f"key[{index}]"))
            else:
                self.problems.append(problem("unknown-key", f"key[{index}]"))

    def text(self, key: str) -> str | None:
        """The string value of *key*; another type (``null`` too) is a
        problem and reads as ``None``."""
        if key not in self.values:
            return None
        value = self.values[key]
        if isinstance(value, str):
            return value
        self.problems.append(problem("value-not-string", key))
        return None

    def term(self, key: str, vocabulary: tuple[_T, ...]) -> _T | None:
        """The value of *key* when it is a member of *vocabulary*; a value
        outside it is a problem and reads as ``None``."""
        found = self.text(key)
        if found is None:
            return None
        member = vocabulary_member(found, vocabulary)
        if member is None:
            self.problems.append(problem("value-not-in-list", key))
        return member

    def items(self, key: str) -> tuple[str, ...]:
        """The list value of *key*, each item a string; anything else is a
        problem and reads as no items."""
        if key not in self.values:
            return ()
        value = self.values[key]
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            return tuple(value)
        self.problems.append(problem("value-not-string", key))
        return ()

    def numbered(self, key: str) -> NumberedValues:
        """The object of the numbered key *key*
        (:func:`~pitloom.core.claim.numbered_keys.parse_numbered`); none
        when absent."""
        if key not in self.values:
            return ()
        return parse_numbered(self.values[key], key, self.problems)

    def source(self) -> SourceRef | None:
        label = self.text("source")
        if label is None:
            for key in _SOURCE_PARTS:
                if key in self.values:
                    self.problems.append(problem("no-source", key))
            return None
        return SourceRef(
            label=label,
            kind=self.term("kind", SOURCE_KINDS),
            location=self.location(),
            container=self.text("container"),
            listed=self.text("listed"),
        )

    def location(self) -> str | tuple[str, ...] | None:
        """``location``: a string, or a list of strings (several keys of
        one source) as a tuple; anything else, an empty list too, is a
        problem and reads as ``None``."""
        if not isinstance(self.values.get("location"), list):
            return self.text("location")
        keys = self.items("location")
        if self.values["location"] == []:
            self.problems.append(problem("value-not-in-list", "location"))
        if not keys:
            return None
        return keys

    def change(self) -> tuple[str | None, tuple[str, ...]]:
        """``Written`` and the list of ``Change``, as given."""
        listed = self.items("change")
        if self.values.get("change") == []:
            self.problems.append(problem("value-not-in-list", "change"))
        return self.text("written"), listed


def parse_claim_record(
    record: object,
    *,
    field: str,
    element: str | None = None,
    keep_unread: bool = False,
) -> ParsedClaim:
    """The :class:`~pitloom.core.claim._records.Claim` for *field* of
    *element* that *record*, a claim record as read from JSON, holds, with
    the problems met; never raises.

    The inverse of :func:`~pitloom.core.claim._string.claim_record`: the
    record it wrote of a claim with :attr:`Claim.tool` holding the one
    ``Tool`` comes back equal. A key that is not one of the record's is
    left out and reported (``legacy-key`` for a key of a version 1 entry,
    ``unknown-key`` else); a value of the wrong type, or outside its
    closed vocabulary, too. A record that is no object gives the bare claim
    and ``entry-not-object``. Nothing is guessed.

    Round trip, as for
    :func:`~pitloom.core.claim._string.parse_claim_string`: a value the
    sanitiser changes (a ``|``, a display control) does not come back
    equal; the sanitised text does.

    *keep_unread*: as :func:`~pitloom.core.claim._agrees.parse_agrees`, for
    a record Pitloom did not write."""
    if not isinstance(record, Mapping):
        return ParsedClaim(
            claim=Claim(field=field, element=element),
            problems=(problem("entry-not-object"),),
        )
    reader = _RecordReader(record)
    source = reader.source()
    written, listed = reader.change()
    kinds, bad = change_kinds(listed)
    reader.problems += [problem("value-not-in-list", "change")] * bad
    claim = Claim(
        field=field,
        element=element,
        source=source,
        package=reader.text("package"),
        asserter=reader.term("asserter", ASSERTERS),
        method=reader.term("method", METHOD_CLASSES),
        technique=reader.text("technique"),
        tool=reader.text("tool"),
        reference=reader.text("reference"),
        basis=reader.term("basis", BASES),
        agrees=parse_agrees(reader.values, reader.problems, keep_unread=keep_unread),
        reason=reader.text("reason"),
        budget=reader.text("budget"),
        count=reader.text("count"),
        change=change_steps(written, kinds),
        superseded=reader.text("superseded"),
        rule=reader.text("rule"),
        value=reader.text("value"),
        note=reader.text("note"),
        resolutions=reader.numbered("resolution"),
        expansions=reader.numbered("expansion"),
    )
    code = record_class_problem(claim.reason, reader.values)
    if code is not None:
        reader.problems.append(problem(code, "reason_class"))
    return ParsedClaim(claim=claim, problems=tuple(reader.problems))


@dataclasses.dataclass(frozen=True, kw_only=True)
class FieldsStatement:
    """What :func:`parse_fields_statement_v2` read: *claims*, each field of
    the ``field`` map with its parsed record; *claim_lists*, each field of
    it whose entry is a list of two or more records (two sources), each
    parsed; *legacy*, each field of the ``legacy`` map with its version 1
    entry as given; *stand_ins*, each field of the ``stand_in`` map with
    its technique; *outcomes*, each string of ``source_outcome`` parsed, in
    order; *problems*, every problem met, those of a record at
    ``field[<n>].<place>`` (``field[<n>][<i>].<place>`` in a list), those
    of an outcome at ``source_outcome[<n>]`` (``.<place>`` added for a
    segment). A field in two maps, or whose entry is neither an object nor
    such a list, is in none; an item of ``source_outcome`` that is no
    string is left out."""

    claims: Mapping[str, ParsedClaim] = dataclasses.field(default_factory=dict)
    claim_lists: Mapping[str, tuple[ParsedClaim, ...]] = dataclasses.field(
        default_factory=dict
    )
    legacy: Mapping[str, Mapping[str, object]] = dataclasses.field(default_factory=dict)
    stand_ins: Mapping[str, StandInTechnique] = dataclasses.field(default_factory=dict)
    outcomes: tuple[ParsedOutcome, ...] = ()
    problems: tuple[ClaimProblem, ...] = ()


def _map(
    statement: Mapping[str, object], key: str, problems: list[ClaimProblem]
) -> dict[str, object]:
    """The map *key* of *statement*, sorted, string keys only; absent, no
    object, or empty, an empty map (the last two a problem)."""
    value = statement.get(key)
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        problems.append(problem("map-not-object", key))
        return {}
    if not value:
        problems.append(problem("map-empty", key))
    found: dict[str, object] = {}
    for name in sorted(value, key=str):
        if isinstance(name, str):
            found[name] = value[name]
        else:
            problems.append(problem("key-not-string", key))
    return found


def _parsed(
    entry: Mapping[str, object], name: str, place: str, problems: list[ClaimProblem]
) -> ParsedClaim:
    parsed = parse_claim_record(entry, field=name)
    problems += [
        problem(item.code, f"{place}.{item.place}") for item in parsed.problems
    ]
    return parsed


def _claims(
    entries: dict[str, object], skip: set[str], problems: list[ClaimProblem]
) -> tuple[dict[str, ParsedClaim], dict[str, tuple[ParsedClaim, ...]]]:
    claims: dict[str, ParsedClaim] = {}
    lists: dict[str, tuple[ParsedClaim, ...]] = {}
    for index, (name, entry) in enumerate(entries.items()):
        place = f"{_CLAIMS_MAP}[{index}]"
        if name in skip:
            problems.append(problem("key-in-both-maps", place))
        elif isinstance(entry, Mapping):
            claims[name] = _parsed(entry, name, place, problems)
        elif (
            isinstance(entry, list)
            and len(entry) >= 2
            and all(isinstance(item, Mapping) for item in entry)
        ):
            lists[name] = tuple(
                _parsed(item, name, f"{place}[{i}]", problems)
                for i, item in enumerate(entry)
            )
        else:
            problems.append(problem("entry-not-object", place))
    return claims, lists


def _stand_ins(
    entries: dict[str, object], skip: set[str], problems: list[ClaimProblem]
) -> dict[str, StandInTechnique]:
    found: dict[str, StandInTechnique] = {}
    for index, (name, technique) in enumerate(entries.items()):
        place = f"{STAND_IN_MAP}[{index}]"
        member = None
        if isinstance(technique, str):
            member = vocabulary_member(technique, STAND_IN_TECHNIQUES)
        if name in skip:
            problems.append(problem("key-in-both-maps", place))
        elif member is None:
            problems.append(problem("value-not-in-list", place))
        else:
            found[name] = member
    return found


def _legacy(
    entries: dict[str, object], skip: set[str], problems: list[ClaimProblem]
) -> dict[str, Mapping[str, object]]:
    legacy: dict[str, Mapping[str, object]] = {}
    for index, (name, entry) in enumerate(entries.items()):
        if name in skip:
            continue  # reported once, at its claim
        if isinstance(entry, Mapping):
            legacy[name] = entry
        else:
            problems.append(problem("entry-not-object", f"{_LEGACY_MAP}[{index}]"))
    return legacy


def _outcomes(
    statement: Mapping[str, object], problems: list[ClaimProblem]
) -> tuple[ParsedOutcome, ...]:
    """The parsed strings of the list ``source_outcome`` of *statement*;
    absent, none; no list, or empty, none (a problem)."""
    value = statement.get(SOURCE_OUTCOME_KEY)
    if value is None:
        return ()
    if not isinstance(value, list):
        problems.append(problem("list-not-array", SOURCE_OUTCOME_KEY))
        return ()
    if not value:
        problems.append(problem("list-empty", SOURCE_OUTCOME_KEY))
    found: list[ParsedOutcome] = []
    for index, item in enumerate(value):
        place = f"{SOURCE_OUTCOME_KEY}[{index}]"
        if not isinstance(item, str):
            problems.append(problem("value-not-string", place))
            continue
        parsed = parse_outcome_string(item)
        found.append(parsed)
        for item_problem in parsed.problems:
            at = place
            if item_problem.place:
                at = f"{place}.{item_problem.place}"
            problems.append(problem(item_problem.code, at))
    return tuple(found)


def parse_fields_statement_v2(statement: object) -> FieldsStatement:
    """The claims, the version 1 entries and the problems of *statement*,
    a version 2 ``fields`` statement as read from JSON; never raises.

    A statement of another version, or no statement, is a problem and
    gives no entries, and so does one with a key its schema has not
    (``statement-key-unknown``: an old plural ``fields`` is one; the
    schema is unreleased, so no alias). Problems: a ``kind`` other than
    ``fields``; a map
    that is no object, or empty; a field in two maps (in none then); an
    entry that is neither an object nor a list of two or more objects
    (left out); a stand-in mark that is no stand-in technique (left out);
    the problems of each record
    (:func:`parse_claim_record`: a version 1 key such as ``evidence`` in a
    record of ``fields`` is one); a ``source_outcome`` that is no list, or
    empty; an item of it that is no string (left out); and the problems
    of each outcome string
    (:func:`~pitloom.core.claim._outcome.parse_outcome_string`)."""
    if not isinstance(statement, Mapping) or fields_statement_version(statement) != 2:
        return FieldsStatement(problems=(problem("statement-schema-wrong"),))
    if set(statement) - V2_STATEMENT_KEYS:
        return FieldsStatement(problems=(problem("statement-key-unknown"),))
    problems: list[ClaimProblem] = []
    if statement.get("kind") != FIELDS_KIND:
        problems.append(problem("statement-kind-wrong", "kind"))
    claims = _map(statement, _CLAIMS_MAP, problems)
    legacy = _map(statement, _LEGACY_MAP, problems)
    stand_ins = _map(statement, STAND_IN_MAP, problems)
    both = set(claims) & set(legacy)
    marked = (set(claims) | set(legacy)) & set(stand_ins)
    records, lists = _claims(claims, both | marked, problems)
    return FieldsStatement(
        claims=records,
        claim_lists=lists,
        legacy=_legacy(legacy, both | marked, problems),
        stand_ins=_stand_ins(stand_ins, marked, problems),
        outcomes=_outcomes(statement, problems),
        problems=tuple(problems),
    )
