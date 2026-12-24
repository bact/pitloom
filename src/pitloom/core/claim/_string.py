# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The string and the JSON record of a claim, and the parser of the string.

:func:`claim_string` writes a :class:`~pitloom.core.claim._records.Claim`
as ``Key: value | Key: value``, the keys in the one order of
:data:`KEY_ORDER`, every value through
:func:`pitloom.core.provenance.sanitize_provenance_text`: a ``|`` in a
value is written ``\\u007c``, so every ``|`` of the string is a separator
and a name cannot forge a segment. :func:`parse_claim_string` is its inverse for
a string it wrote; it reports what it cannot read as
:class:`~pitloom.core.claim._problems.ClaimProblem` values and never
raises. :func:`claim_record` is
the same claim as a dict with snake_case keys, sorted, for JSON.

The grammar:

- A segment is ``Key: value``: the key, ``:``, one space, the value as
  written (spaces at either end kept; empty allowed). ``Note`` is a key
  like any other.
- Segments are joined by ``" | "``.
- ``Change`` holds the step kinds in order, joined by ``", "``, each
  once; the parser reads an empty or a repeated kind as a bad value.
- ``Resolution-<n>`` and ``Expansion-<n>`` (``n`` from 1) stand after
  ``Change``, all resolutions first.
- One ``Tool``: :attr:`Claim.tool` if set, else the change's tool; the
  parser fills :attr:`Claim.tool` only.
- ``None`` and an empty tuple are not written; ``field`` and ``element``
  are not part of the string.
- A tuple ``Location`` (several keys of one source) holds the keys joined
  by ``", "``; the parser reads it back as one string (the record keeps
  the list).
- The string is one line and no two values read alike: the sanitiser
  writes a backslash as two backslashes first, then a ``|`` as
  ``\\u007c``, an LF as ``\\u000a``, a CR as ``\\u000d``, a display
  control or a lone surrogate as its ``\\uXXXX``, and white space at
  either end of a value as its ``\\uXXXX``; so every escape follows a
  single backslash. The parser undoes all but the display escape, left to
  right (:func:`pitloom.core.provenance.unescape_provenance_value`); any
  other backslash stays as it is. This escaping is part of the string
  form, not a ``Change`` step (the JSON record needs none: it keeps the
  value as given, a display control escaped).

The readers of a provenance map (the ranking of
:mod:`pitloom.core.evidence`, the fragment merge, the ``minimal`` filter
and the provenance comment) call :func:`parse_claim_string` on a
:class:`~pitloom.core.claim._text.ClaimText`. The content facts are
written in the claim form: :func:`pitloom.core.legacy_entry.claim_entry`
makes the string, the ``fields/2`` encoder the record (:func:`record_key`;
a numbered key's values are one list).

``Reason-Class`` is not a field of a claim: the printers derive it from
the reason, and the readers check it.

See also: :mod:`pitloom.core.claim._records` (the records),
:mod:`pitloom.core.claim._check` (the rules a claim must meet) and
:func:`pitloom.core.provenance.parse_provenance_value` (today's strings).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import TYPE_CHECKING, Final, TypeVar

from pitloom.core.claim import _agrees
from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._reasons import reason_class, reason_class_problem
from pitloom.core.claim._records import ChangeSteps, Claim, SourceRef
from pitloom.core.claim._source_keys import (
    SOURCE_KEYS,
    optional_values,
    source_values,
)
from pitloom.core.claim._vocab import (
    ASSERTERS,
    BASES,
    CHANGE_KINDS,
    METHOD_CLASSES,
    SOURCE_KINDS,
)
from pitloom.core.provenance import (
    provenance_json_text,
    sanitize_provenance_text,
    unescape_provenance_value,
)

if TYPE_CHECKING:
    from pitloom.core.claim._vocab import ChangeKind

__all__ = [
    "KEY_ORDER",
    "NUMBERED_KEYS",
    "ParsedClaim",
    "SegmentReader",
    "claim_record",
    "claim_string",
    "keyed_string",
    "forget_claim_strings",
    "parse_claim_string",
    "record_key",
]

_T = TypeVar("_T", bound=str)
_K = TypeVar("_K", str, int)

#: Every key of the string, in the order it is written. ``Resolution`` and
#: ``Expansion`` are the stems of the numbered keys (:data:`NUMBERED_KEYS`).
KEY_ORDER: Final[tuple[str, ...]] = (
    *SOURCE_KEYS,
    "Package",
    "Asserter",
    "Method",
    "Technique",
    "Tool",
    "Reference",
    "Basis",
    "Agrees",
    "Reason",
    "Reason-Class",
    "Budget",
    "Count",
    "Written",
    "Change",
    "Resolution",
    "Expansion",
    "Superseded",
    "Rule",
    "Value",
    "Note",
)
#: The stems written as ``<stem>-<n>``, one segment per value.
NUMBERED_KEYS: Final[frozenset[str]] = frozenset({"Resolution", "Expansion"})

_SEPARATOR: Final = " | "
#: What :func:`parse_claim_string` remembers: the claims of this many strings,
#: the last read, none longer than this many characters. The writers of an
#: element read each of its strings several times, one element after another.
#: The length bounds memory: a hostile string has a problem for each segment,
#: some 50 bytes held for each character, 15 MB in all.
_REMEMBERED_STRINGS: Final = 256
_REMEMBERED_CHARACTERS: Final = 1024
_CHANGE_SEPARATOR: Final = ", "
#: The longest ``n`` of a numbered key the parser reads, in digits.
_MAX_NUMBER_DIGITS: Final = 6
#: Keys whose record value is always a list.
_LISTED_KEYS: Final[frozenset[str]] = frozenset({"Change", *NUMBERED_KEYS})
#: Keys that hold a part of :class:`SourceRef` other than its label.
_SOURCE_PARTS: Final[frozenset[str]] = frozenset(SOURCE_KEYS) - {"Source"}

# The codes of what the parser cannot read (rule `grammar`, but
# `value-not-in-list`, rule R1):
# - `empty-string`: the string is empty (place "").
# - `bad-separator`: a `|` not written as " | ".
# - `no-key`: a segment with no "Key: " before its value.
# - `unknown-key`: a key not in KEY_ORDER (spelt exactly, case included).
# - `repeated-key`: a key, or a numbered key's n, given before; the first
#   is kept.
# - `value-not-in-list`: a value outside the closed vocabulary of its key
#   (place `segment[<n>].<key>`); it is dropped.
# - `no-source`: Kind, Location, Container or Listed with no Source;
#   dropped.
# - `numbering-gap`: the n of a numbered key do not run 1, 2, ...; read in
#   order of n.


@dataclass(frozen=True, kw_only=True)
class ParsedClaim:
    """The *claim* :func:`parse_claim_string` read and its *problems*, in
    the order of the segments, each at ``segment[<n>]`` (``n`` from 1) or,
    for an empty string, ``""``; no problems for a string
    :func:`claim_string` wrote."""

    claim: Claim
    problems: tuple[ClaimProblem, ...] = ()


def _tool(claim: Claim) -> str | None:
    """The one ``Tool``: the claim's, else the change's."""
    if claim.tool is not None:
        return claim.tool
    return None if claim.change is None else claim.change.tool


def record_key(key: str) -> str:
    """The JSON key of the string key *key*: lower-cased, ``-`` as ``_``."""
    return key.lower().replace("-", "_")


def _values(claim: Claim) -> dict[str, tuple[str, ...]]:
    """Each written key of *claim* with its values, in :data:`KEY_ORDER`:
    one value for a plain key, the kinds for ``Change``, the keys of a
    tuple ``Location``, the labels for ``Agrees``, one per ``n`` for a
    numbered key."""
    change = claim.change or ChangeSteps()
    single: dict[str, str | None] = {
        "Package": claim.package,
        "Asserter": claim.asserter,
        "Method": claim.method,
        "Technique": claim.technique,
        "Tool": _tool(claim),
        "Reference": claim.reference,
        "Basis": claim.basis,
        "Reason": claim.reason,
        "Reason-Class": None if claim.reason is None else reason_class(claim.reason),
        "Budget": claim.budget,
        "Count": claim.count,
        "Written": change.written,
        "Superseded": claim.superseded,
        "Rule": claim.rule,
        "Value": claim.value,
        "Note": claim.note,
    }
    many: dict[str, tuple[str, ...]] = {
        **source_values(claim.source),
        "Agrees": _agrees.agrees_labels(claim.agrees),
        "Change": change.kinds,
        "Resolution": claim.resolutions,
        "Expansion": claim.expansions,
    }
    found: dict[str, tuple[str, ...]] = {}
    for key in KEY_ORDER:
        values = many[key] if key in many else optional_values(single[key])
        if values:
            found[key] = values
    return found


def _listed(key: str, location: str | tuple[str, ...] | None) -> bool:
    """Whether the record writes *key* as a list: always ``Change`` and a
    numbered key, ``Location`` when the claim's *location* is a tuple."""
    if key in _LISTED_KEYS:
        return True
    if key != "Location":
        return False
    return isinstance(location, tuple)


def claim_string(claim: Claim) -> str:
    """*claim* as ``Key: value | Key: value`` on one line, in
    :data:`KEY_ORDER`, each value through
    :func:`pitloom.core.provenance.sanitize_provenance_text`; ``""`` for a
    claim with nothing to write."""
    return keyed_string(_values(claim))


def keyed_string(written: Mapping[str, tuple[str, ...]]) -> str:
    """The string of *written*, each key with its values in the order to
    write (one value for a plain key, the kinds for ``Change`` and the keys
    of a tuple ``Location``, one per ``n`` for a numbered key): the one
    writer of the grammar, for a claim
    (:func:`claim_string`) and a source outcome
    (:func:`pitloom.core.claim._outcome.outcome_string`)."""
    segments: list[str] = []
    for key, values in written.items():
        escaped = [sanitize_provenance_text(value) for value in values]
        if key in NUMBERED_KEYS:
            segments += [f"{key}-{n}: {v}" for n, v in enumerate(escaped, start=1)]
        else:
            segments.append(f"{key}: {_CHANGE_SEPARATOR.join(escaped)}")
    return _SEPARATOR.join(segments)


def claim_record(claim: Claim) -> dict[str, str | list[str] | list[dict[str, str]]]:
    """*claim* as a dict for JSON: each written key as :func:`record_key`,
    sorted; ``change``, ``resolution``, ``expansion`` and a tuple
    ``location`` as lists in order, ``agrees`` as a list of objects
    (:func:`~pitloom.core.claim._agrees.agrees_records`), every other value
    a string; values as given, but for a display control or lone surrogate
    (:func:`pitloom.core.provenance.provenance_json_text`): a ``|`` or a
    line break is kept (JSON escapes what it must)."""
    record: dict[str, str | list[str] | list[dict[str, str]]] = {}
    location = None
    if claim.source is not None:
        location = claim.source.location
    written = _values(claim).items()
    for key, values in sorted(written, key=lambda kv: record_key(kv[0])):
        shown = [provenance_json_text(value) for value in values]
        if key == "Agrees":
            record[_agrees.AGREES_KEY] = _agrees.agrees_records(claim.agrees)
        elif _listed(key, location):
            record[record_key(key)] = shown
        else:
            record[record_key(key)] = shown[0]
    return record


def vocabulary_member(value: str, vocabulary: tuple[_T, ...]) -> _T | None:
    """*value* as the member of *vocabulary* it equals, else ``None``."""
    for member in vocabulary:
        if member == value:
            return member
    return None


def _number(text: str) -> int | None:
    """The ``n`` of a numbered key: ASCII digits, no leading zero, at most
    :data:`_MAX_NUMBER_DIGITS` of them; else ``None``."""
    if (
        not text
        or len(text) > _MAX_NUMBER_DIGITS
        or not (text.isascii() and text.isdigit())
        or text[0] == "0"
    ):
        return None
    return int(text)


class SegmentReader:
    """The segments of one string, sorted by key, with the problems met;
    *keys*, the keys the string may hold (default: a claim's), a stem of
    :data:`NUMBERED_KEYS` among them for its numbered keys."""

    def __init__(self, keys: Iterable[str] = KEY_ORDER) -> None:
        allowed = frozenset(keys)
        self.keys = allowed - NUMBERED_KEYS
        self.plain: dict[str, tuple[int, str]] = {}
        self.numbered: dict[str, dict[int, tuple[int, str]]] = {
            stem: {} for stem in sorted(NUMBERED_KEYS & allowed)
        }
        self.problems: list[tuple[int, ClaimProblem]] = []

    def problem(self, code: str, segment: int, key: str | None = None) -> None:
        """Record *code* at *segment* (from 1; ``0``, the whole string)
        and, when given, its *key*."""
        place = f"segment[{segment}]" if segment else ""
        if key is not None:
            place = f"{place}.{key.lower()}"
        self.problems.append((segment, problem(code, place)))

    def read(self, text: str) -> None:
        if not text:
            self.problem("empty-string", 0)
            return
        for index, segment in enumerate(text.split(_SEPARATOR), start=1):
            if "|" in segment:
                self.problem("bad-separator", index)
                continue
            key, colon, rest = segment.partition(":")
            if not colon or not rest.startswith(" "):
                self.problem("no-key", index)
                continue
            self._key(key, unescape_provenance_value(rest[1:]), index)

    def _key(self, key: str, value: str, index: int) -> None:
        stem, dash, digits = key.partition("-")
        # A plain key may hold a ``-`` (``Reason-Class``): looked for first.
        if key in self.keys:
            self._keep(self.plain, key, value, index)
        elif dash:
            number = _number(digits)
            if stem not in self.numbered or number is None:
                self.problem("unknown-key", index)
            else:
                self._keep(self.numbered[stem], number, value, index)
        else:
            self.problem("unknown-key", index)

    def _keep(
        self,
        into: dict[_K, tuple[int, str]],
        key: _K,
        value: str,
        index: int,
    ) -> None:
        if key in into:
            self.problem("repeated-key", index)
        else:
            into[key] = (index, value)

    def text(self, key: str) -> str | None:
        found = self.plain.get(key)
        return None if found is None else found[1]

    def term(self, key: str, vocabulary: tuple[_T, ...]) -> _T | None:
        """The value of *key* as a member of *vocabulary*; a value outside
        it is a problem and reads as ``None``."""
        found = self.plain.get(key)
        if found is None:
            return None
        member = vocabulary_member(found[1], vocabulary)
        if member is None:
            self.problem("value-not-in-list", found[0], key)
        return member

    def series(self, stem: str) -> tuple[str, ...]:
        """The values of the numbered key *stem*, in the order of ``n``."""
        by_number = self.numbered[stem]
        numbers = sorted(by_number)
        for expected, number in enumerate(numbers, start=1):
            if number != expected:
                self.problem("numbering-gap", by_number[number][0])
                break
        return tuple(by_number[number][1] for number in numbers)

    def check_reason_class(self) -> None:
        """``Reason-Class`` beside ``Reason``
        (:func:`~pitloom.core.claim._reasons.reason_class_problem`)."""
        written = self.plain.get("Reason-Class")
        code = reason_class_problem(self.text("Reason"), self.text("Reason-Class"))
        if code is not None:
            index = (written or self.plain["Reason"])[0]
            self.problem(code, index, "Reason-Class")

    def source(self) -> SourceRef | None:
        label = self.text("Source")
        if label is None:
            for key in sorted(_SOURCE_PARTS & self.plain.keys()):
                self.problem("no-source", self.plain[key][0])
            return None
        return SourceRef(
            label=label,
            kind=self.term("Kind", SOURCE_KINDS),
            location=self.text("Location"),
            container=self.text("Container"),
            listed=self.text("Listed"),
        )

    def change(self) -> ChangeSteps | None:
        written = self.text("Written")
        found = self.plain.get("Change")
        if written is None and found is None:
            return None
        kinds: tuple[ChangeKind, ...] = ()
        if found is not None:
            kinds, bad = change_kinds(item.strip() for item in found[1].split(","))
            for _ in range(bad):
                self.problem("value-not-in-list", found[0], "Change")
        return change_steps(written, kinds)


def change_kinds(items: Iterable[str]) -> tuple[tuple[ChangeKind, ...], int]:
    """The step kinds of *items*, in order, and how many items were bad (not
    a kind, or a kind given before)."""
    kinds: list[ChangeKind] = []
    bad = 0
    for item in items:
        kind = vocabulary_member(item, CHANGE_KINDS)
        if kind is None or kind in kinds:
            bad += 1
        else:
            kinds.append(kind)
    return tuple(kinds), bad


def change_steps(
    written: str | None, kinds: tuple[ChangeKind, ...]
) -> ChangeSteps | None:
    """The change of *written* and *kinds*; ``None`` when there is neither
    (every kind was bad: an empty change is never made)."""
    if written is None and not kinds:
        return None
    return ChangeSteps(written=written, kinds=kinds)


def parse_claim_string(
    text: str, *, field: str, element: str | None = None
) -> ParsedClaim:
    """The :class:`~pitloom.core.claim._records.Claim` for *field* of
    *element* that *text*, a claim string, holds, with the problems met.

    The inverse of :func:`claim_string`: a claim whose values hold no
    display control and no lone surrogate, and with :attr:`Claim.tool`
    holding the one ``Tool``, comes back equal, every ``|``, LF, CR,
    backslash and end space of a value included, but for
    :attr:`Claim.agrees`, of which the string holds the labels alone
    (:func:`~pitloom.core.claim._agrees.agrees_of_text`). A display
    control or a lone surrogate comes back as the six characters of its
    ``\\uXXXX`` escape, never the code point.
    Keys are read exactly (case included); a value is read as written,
    spaces kept. A segment that cannot be read is left out and reported
    (:class:`~pitloom.core.claim._problems.ClaimProblem`); an unknown key
    is not a note. Linear in the
    length of *text*, and quicker for one of the last strings read
    (:data:`_REMEMBERED_STRINGS`): all but *field* and *element* depends on
    *text* alone."""
    read = _parsed if len(text) > _REMEMBERED_CHARACTERS else _remembered
    parsed = read(str.__str__(text))
    if field == "" and element is None:
        return parsed
    return replace(parsed, claim=replace(parsed.claim, field=field, element=element))


def _parsed(text: str) -> ParsedClaim:
    """What *text*, a claim string, holds, of the field ``""`` and of no
    element (:func:`parse_claim_string`)."""
    reader = SegmentReader()
    reader.read(text)
    source = reader.source()
    claim = Claim(
        field="",
        source=source,
        package=reader.text("Package"),
        asserter=reader.term("Asserter", ASSERTERS),
        method=reader.term("Method", METHOD_CLASSES),
        technique=reader.text("Technique"),
        tool=reader.text("Tool"),
        reference=reader.text("Reference"),
        basis=reader.term("Basis", BASES),
        agrees=_agrees.agrees_of_text(reader.text("Agrees")),
        reason=reader.text("Reason"),
        budget=reader.text("Budget"),
        count=reader.text("Count"),
        change=reader.change(),
        superseded=reader.text("Superseded"),
        rule=reader.text("Rule"),
        value=reader.text("Value"),
        note=reader.text("Note"),
        resolutions=reader.series("Resolution"),
        expansions=reader.series("Expansion"),
    )
    reader.check_reason_class()
    found = sorted(reader.problems, key=lambda item: item[0])
    return ParsedClaim(claim=claim, problems=tuple(p for _, p in found))


_remembered = lru_cache(maxsize=_REMEMBERED_STRINGS)(_parsed)
#: Let go of the strings remembered: one may hold a credential.
forget_claim_strings: Final = _remembered.cache_clear
