# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The string and the JSON record of a claim, and the parser of the string.

:func:`claim_string` writes a :class:`~pitloom.core.claim._records.Claim`
as ``Key: value | Key: value``, the keys in the one order of
:data:`KEY_ORDER`, every segment through
:func:`pitloom.core.provenance.sanitize_provenance_text`: a ``|`` in a
value becomes ``/``, so every ``|`` of the string is a separator and a
name cannot forge a segment. :func:`parse_claim_string` is its inverse for
a string it wrote; it reports what it cannot read as
:class:`StringProblem` values and never raises. :func:`claim_record` is
the same claim as a dict with kebab-case keys, sorted, for JSON.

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
- The string is one line: an LF or CR in a value is written as
  ``\\u000a`` or ``\\u000d``, which the parser reads back as those six
  characters, not as the line break (the JSON record keeps it).

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._records` (the records),
:mod:`pitloom.core.claim._check` (the rules a claim must meet) and
:func:`pitloom.core.provenance.parse_provenance_value` (today's strings).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, TypeVar

from pitloom.core.claim._records import ChangeSteps, Claim, SourceRef
from pitloom.core.claim._vocab import (
    ASSERTERS,
    BASES,
    CHANGE_KINDS,
    METHOD_CLASSES,
    SOURCE_KINDS,
)
from pitloom.core.provenance import sanitize_provenance_text

if TYPE_CHECKING:
    from pitloom.core.claim._vocab import ChangeKind

__all__ = [
    "KEY_ORDER",
    "NUMBERED_KEYS",
    "PROBLEM_BAD_SEPARATOR",
    "PROBLEM_BAD_VALUE",
    "PROBLEM_EMPTY",
    "PROBLEM_NO_KEY",
    "PROBLEM_NO_SOURCE",
    "PROBLEM_NUMBERING",
    "PROBLEM_REPEATED_KEY",
    "PROBLEM_UNKNOWN_KEY",
    "ParsedClaim",
    "StringProblem",
    "claim_record",
    "claim_string",
    "parse_claim_string",
]

_T = TypeVar("_T", bound=str)
_K = TypeVar("_K", str, int)

#: Every key of the string, in the order it is written. ``Resolution`` and
#: ``Expansion`` are the stems of the numbered keys (:data:`NUMBERED_KEYS`).
KEY_ORDER: Final[tuple[str, ...]] = (
    "Source",
    "Kind",
    "Location",
    "Container",
    "Package",
    "Asserter",
    "Method",
    "Technique",
    "Tool",
    "Basis",
    "Reason",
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

# LF and CR, which `sanitize_provenance_text` leaves as they are, written
# as `\uXXXX`, the spelling of its display escape, so a claim string is one
# line. Not `escape_provenance_comment_part` (it writes `;` so too, which
# `Superseded` joins with) nor `loggable()` (it masks and quotes: a log
# message's, not a value's).
_LINE_BREAKS: Final[dict[int, str]] = {
    ord(char): f"\\u{ord(char):04x}" for char in "\r\n"
}
_SEPARATOR: Final = " | "
_CHANGE_SEPARATOR: Final = ", "
#: The longest ``n`` of a numbered key the parser reads, in digits.
_MAX_NUMBER_DIGITS: Final = 6
#: Keys that hold a part of :class:`SourceRef` other than its label.
_SOURCE_PARTS: Final[frozenset[str]] = frozenset({"Kind", "Location", "Container"})

#: The string is empty.
PROBLEM_EMPTY: Final = "empty-string"
#: A ``|`` not written as ``" | "``.
PROBLEM_BAD_SEPARATOR: Final = "bad-separator"
#: A segment with no ``Key: `` before its value.
PROBLEM_NO_KEY: Final = "no-key"
#: A key not in :data:`KEY_ORDER` (spelt exactly, case included).
PROBLEM_UNKNOWN_KEY: Final = "unknown-key"
#: A key, or a numbered key's ``n``, given before; the first is kept.
PROBLEM_REPEATED_KEY: Final = "repeated-key"
#: A value outside the closed vocabulary of its key; it is dropped.
PROBLEM_BAD_VALUE: Final = "bad-value"
#: ``Kind``, ``Location`` or ``Container`` with no ``Source``; dropped.
PROBLEM_NO_SOURCE: Final = "no-source"
#: The ``n`` of a numbered key do not run 1, 2, ...; read in order of ``n``.
PROBLEM_NUMBERING: Final = "numbering-gap"


@dataclass(frozen=True)
class StringProblem:
    """What :func:`parse_claim_string` could not read: a *code* (a
    ``PROBLEM_*`` constant) and the *segment* it is in, counted from 1;
    ``0`` for the whole string. Neither holds text of the string."""

    code: str
    segment: int


@dataclass(frozen=True, kw_only=True)
class ParsedClaim:
    """The *claim* :func:`parse_claim_string` read and its *problems*, in
    the order of the segments; no problems for a string
    :func:`claim_string` wrote."""

    claim: Claim
    problems: tuple[StringProblem, ...] = ()


def _tool(claim: Claim) -> str | None:
    """The one ``Tool``: the claim's, else the change's."""
    if claim.tool is not None:
        return claim.tool
    return None if claim.change is None else claim.change.tool


def _values(claim: Claim) -> dict[str, tuple[str, ...]]:
    """Each written key of *claim* with its values, in :data:`KEY_ORDER`:
    one value for a plain key, the kinds for ``Change``, one per ``n`` for
    a numbered key."""
    source = claim.source or SourceRef(label="")
    change = claim.change or ChangeSteps()
    single: dict[str, str | None] = {
        "Source": None if claim.source is None else source.label,
        "Kind": source.kind,
        "Location": source.location,
        "Container": source.container,
        "Package": claim.package,
        "Asserter": claim.asserter,
        "Method": claim.method,
        "Technique": claim.technique,
        "Tool": _tool(claim),
        "Basis": claim.basis,
        "Reason": claim.reason,
        "Budget": claim.budget,
        "Count": claim.count,
        "Written": change.written,
        "Superseded": claim.superseded,
        "Rule": claim.rule,
        "Value": claim.value,
        "Note": claim.note,
    }
    many: dict[str, tuple[str, ...]] = {
        "Change": change.kinds,
        "Resolution": claim.resolutions,
        "Expansion": claim.expansions,
    }
    found: dict[str, tuple[str, ...]] = {}
    for key in KEY_ORDER:
        values = many[key] if key in many else _optional(single[key])
        if values:
            found[key] = values
    return found


def _optional(value: str | None) -> tuple[str, ...]:
    return () if value is None else (value,)


def claim_string(claim: Claim) -> str:
    """*claim* as ``Key: value | Key: value`` on one line, in
    :data:`KEY_ORDER`, each segment through
    :func:`pitloom.core.provenance.sanitize_provenance_text` and with each LF
    and CR escaped; ``""`` for a claim with nothing to write."""
    segments: list[str] = []
    for key, values in _values(claim).items():
        if key in NUMBERED_KEYS:
            segments += [f"{key}-{n}: {v}" for n, v in enumerate(values, start=1)]
        else:
            segments.append(f"{key}: {_CHANGE_SEPARATOR.join(values)}")
    text = " | ".join(sanitize_provenance_text(segment) for segment in segments)
    return text.translate(_LINE_BREAKS)


def claim_record(claim: Claim) -> dict[str, str | list[str]]:
    """*claim* as a dict for JSON: each written key lower-cased (kebab-case),
    sorted; ``change``, ``resolution`` and ``expansion`` as lists in order,
    every other value a string; values through
    :func:`pitloom.core.provenance.sanitize_provenance_text`, as in
    :func:`claim_string`, a line break kept (JSON escapes it)."""
    record: dict[str, str | list[str]] = {}
    for key, values in sorted(_values(claim).items(), key=lambda kv: kv[0].lower()):
        shown = [sanitize_provenance_text(value) for value in values]
        listed = key == "Change" or key in NUMBERED_KEYS
        record[key.lower()] = shown if listed else shown[0]
    return record


def _member(value: str, vocabulary: tuple[_T, ...]) -> _T | None:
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


class _Reader:
    """The segments of one string, sorted by key, with the problems met."""

    def __init__(self) -> None:
        self.plain: dict[str, tuple[int, str]] = {}
        self.numbered: dict[str, dict[int, tuple[int, str]]] = {
            stem: {} for stem in sorted(NUMBERED_KEYS)
        }
        self.problems: list[StringProblem] = []

    def problem(self, code: str, segment: int) -> None:
        self.problems.append(StringProblem(code, segment))

    def read(self, text: str) -> None:
        if not text:
            self.problem(PROBLEM_EMPTY, 0)
            return
        for index, segment in enumerate(text.split(_SEPARATOR), start=1):
            if "|" in segment:
                self.problem(PROBLEM_BAD_SEPARATOR, index)
                continue
            key, colon, rest = segment.partition(":")
            if not colon or not rest.startswith(" "):
                self.problem(PROBLEM_NO_KEY, index)
                continue
            self._key(key, rest[1:], index)

    def _key(self, key: str, value: str, index: int) -> None:
        stem, dash, digits = key.partition("-")
        if dash:
            number = _number(digits)
            if stem not in NUMBERED_KEYS or number is None:
                self.problem(PROBLEM_UNKNOWN_KEY, index)
            else:
                self._keep(self.numbered[stem], number, value, index)
        elif key not in KEY_ORDER or key in NUMBERED_KEYS:
            self.problem(PROBLEM_UNKNOWN_KEY, index)
        else:
            self._keep(self.plain, key, value, index)

    def _keep(
        self,
        into: dict[_K, tuple[int, str]],
        key: _K,
        value: str,
        index: int,
    ) -> None:
        if key in into:
            self.problem(PROBLEM_REPEATED_KEY, index)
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
        member = _member(found[1], vocabulary)
        if member is None:
            self.problem(PROBLEM_BAD_VALUE, found[0])
        return member

    def series(self, stem: str) -> tuple[str, ...]:
        """The values of the numbered key *stem*, in the order of ``n``."""
        by_number = self.numbered[stem]
        numbers = sorted(by_number)
        for expected, number in enumerate(numbers, start=1):
            if number != expected:
                self.problem(PROBLEM_NUMBERING, by_number[number][0])
                break
        return tuple(by_number[number][1] for number in numbers)

    def source(self) -> SourceRef | None:
        label = self.text("Source")
        if label is None:
            for key in sorted(_SOURCE_PARTS & self.plain.keys()):
                self.problem(PROBLEM_NO_SOURCE, self.plain[key][0])
            return None
        return SourceRef(
            label=label,
            kind=self.term("Kind", SOURCE_KINDS),
            location=self.text("Location"),
            container=self.text("Container"),
        )

    def change(self) -> ChangeSteps | None:
        written = self.text("Written")
        found = self.plain.get("Change")
        if written is None and found is None:
            return None
        kinds: list[ChangeKind] = []
        if found is not None:
            for item in found[1].split(","):
                kind = _member(item.strip(), CHANGE_KINDS)
                if kind is None or kind in kinds:
                    self.problem(PROBLEM_BAD_VALUE, found[0])
                else:
                    kinds.append(kind)
        return ChangeSteps(written=written, kinds=tuple(kinds))


def parse_claim_string(
    text: str, *, field: str, element: str | None = None
) -> ParsedClaim:
    """The :class:`~pitloom.core.claim._records.Claim` for *field* of
    *element* that *text*, a claim string, holds, with the problems met.

    The inverse of :func:`claim_string`: a claim with values that the
    sanitiser leaves alone (no ``|``, no display control, no lone
    surrogate), with no LF or CR (each is read back as its escape) and
    with :attr:`Claim.tool` holding the one ``Tool`` comes back equal.
    Keys are read exactly (case included); a value is read as written,
    spaces kept. A segment that cannot be read is left out and reported
    (:class:`StringProblem`); an unknown key is not a note. Linear in the
    length of *text*."""
    reader = _Reader()
    reader.read(text)
    source = reader.source()
    claim = Claim(
        field=field,
        element=element,
        source=source,
        package=reader.text("Package"),
        asserter=reader.term("Asserter", ASSERTERS),
        method=reader.term("Method", METHOD_CLASSES),
        technique=reader.text("Technique"),
        tool=reader.text("Tool"),
        basis=reader.term("Basis", BASES),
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
    problems = sorted(reader.problems, key=lambda problem: problem.segment)
    return ParsedClaim(claim=claim, problems=tuple(problems))
