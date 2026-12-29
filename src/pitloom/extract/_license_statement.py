# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence statement, read alone.

A statement is what one source says of a licence (a manifest's value, a
licence file, a header): :class:`LicenseStatement`.
:func:`read_statement` reads one with LicenseID and no hint from any
other statement, so what it gives is a *declared* licence: an id the
originator wrote (``read``) or a text LicenseID matched (``matched``).
A text that states no variant gives the bare id (``GPL-2.0``), never a
guessed ``-only``. What the statement alone cannot settle is an outcome,
not a guess: a notice, a tie, a near miss, several texts.

See also: :mod:`pitloom.extract._license_relation` (how two statements
relate), :mod:`pitloom.extract._license_conclude` (the licence concluded
from the statements of one element) and
:mod:`pitloom.extract._license_text_match` (the reading of 0.25.2, whose
helpers this one shares), :mod:`pitloom.extract._license_variant` (an
id and its ``-only`` and ``-or-later`` forms) and
:mod:`pitloom.extract._license_notice` (a notice by its words).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Final, Literal, NamedTuple

from licenseid import Detection, LicenseDetector

from pitloom.extract._license_classify import classify_license
from pitloom.extract._license_notice import named_among, without_copyright_lines
from pitloom.extract._license_resolve import DeclaredResolution
from pitloom.extract._license_text_match import (
    _MIN_LICENSE_TEXT_LENGTH,
    _first_ranked,
    _fragment,
    _same_text,
    _several_licences,
    ask_detector,
)
from pitloom.extract._license_variant import (
    bare_id,
    open_name,
    value_variant_stated,
    variant_candidates,
    variant_twins,
)
from pitloom.extract._licenseid_relay import relay_licenseid_warnings

#: How a statement was read.
Method = Literal["read", "matched"]
#: An id, an expression or a tag the originator wrote.
READ: Final = "read"
#: A text LicenseID matched.
MATCHED: Final = "matched"

#: What reading a statement alone gave: a closed set.
Outcome = Literal[
    "id", "notice", "tie", "near-miss", "several-texts", "no-match", "not-read"
]
#: One licence id or expression (:attr:`LicenseStatement.expression`).
ID: Final = "id"
#: Only a notice or fragment of the licence ranked first.
NOTICE: Final = "notice"
#: Several licences ranked first alike, of texts the input cannot tell apart.
TIE: Final = "tie"
#: A match close to the licence it names: one under the gate, or one over it
#: whose text LicenseID does not find whole in the input.
NEAR_MISS: Final = "near-miss"
#: The texts of several licences.
SEVERAL_TEXTS: Final = "several-texts"
#: LicenseID names no licence in it.
NO_MATCH: Final = "no-match"
#: Nothing was read: blank, a placeholder, too short for a licence text, or
#: the database could not be used.
NOT_READ: Final = "not-read"

#: The score a first-ranked match must meet, as 0.25.2 gates it (D10: the
#: gate stays on ``score``).
SCORE_GATE: Final = 0.85
#: Rule X (D8a): a notice is the whole file, and declares its id, when the
#: text without its copyright lines is a fragment ranked first with a
#: ``similarity`` at or over this and a ``coverage`` under
#: :data:`NOTICE_COVERAGE`. It admits the licence's own notice and
#: nothing added: a restriction of three words is under it.
NOTICE_SIMILARITY: Final = 0.99
#: The ``coverage`` a whole notice stays under: a truncated licence text
#: is over it.
NOTICE_COVERAGE: Final = 0.2
#: The ``similarity`` from which a match under the gate is a near miss
#: (D8b), under which it matches nothing. The owner's value, from the sweep.
NEAR_MISS_SIMILARITY: Final = 0.8

#: LicenseID's methods for what the originator wrote as an id.
_WRITTEN_METHODS: Final = frozenset({"tag", "field", "id"})
#: A tag is a statement however short the text around it (D8).
_TAG_RE: Final = re.compile(r"SPDX-License-Identifier\s*:", re.IGNORECASE)


@dataclass(frozen=True)
class ReadingThresholds:
    """The numbers a reading is judged by: *gate*, the score a first-ranked
    match must meet; *notice_similarity* and *notice_coverage*, between
    which a notice is the whole file (rule X); *near_miss_similarity*,
    from which a match under the gate is a near miss."""

    gate: float = SCORE_GATE
    notice_similarity: float = NOTICE_SIMILARITY
    notice_coverage: float = NOTICE_COVERAGE
    near_miss_similarity: float = NEAR_MISS_SIMILARITY


#: The thresholds as ruled, the default of :func:`read_statement`.
RULED_THRESHOLDS: Final = ReadingThresholds()


class StatementSource(NamedTuple):
    """Where a statement comes from: *label*, the name of the source
    (``project.license``, ``LICENSE``, a header), and, for a file, its
    *path* as given."""

    label: str
    path: str | None = None


@dataclass(frozen=True)
# pylint: disable-next=too-many-instance-attributes
class LicenseStatement:
    """One licence statement, read alone.

    *label* and *path*: :class:`StatementSource`. *method*: how it was read
    (:data:`READ`, :data:`MATCHED`). *outcome*: what the reading gave
    (:data:`Outcome`). *expression*: the declared licence, canonical, or
    ``None`` when the statement alone declares none. *written*: a read
    value as written, stripped. *candidates*: the ids an outcome names
    without declaring them (a notice's licence, the ids of a tie, the
    nearest of a near miss, the texts of several), sorted; *fragments*:
    those of a tie the input is only a fragment of. *exact*, *similarity*,
    *coverage*, *variant_stated*, *same_text* and *texts* are LicenseID's
    (:class:`licenseid.Detection`) for the match ranked first: ``None``
    where it measured nothing; *same_text*, the other ids of the text,
    counts both variants beside a bare id and is empty when no other id
    shares the text. For a read value *variant_stated* is derived the same way
    (:func:`~pitloom.extract._license_variant.value_variant_stated`).
    *resolution*: LicenseID's reading that made the expression of a read
    value, with its operands (``None`` for a match, for ``NONE`` and when
    no licence is declared)."""

    label: str
    method: Method
    outcome: Outcome
    path: str | None = None
    expression: str | None = None
    written: str | None = None
    candidates: tuple[str, ...] = ()
    fragments: tuple[str, ...] = ()
    exact: bool | None = None
    similarity: float | None = None
    coverage: float | None = None
    variant_stated: bool | None = None
    same_text: tuple[str, ...] = ()
    texts: tuple[str, ...] | None = None
    resolution: DeclaredResolution | None = None

    @property
    def open_ids(self) -> tuple[str, ...]:
        """The other ids this statement supports as well as its own: the
        ids sharing a matched text whose words pick none of them (the MPL
        2.0 text is ``MPL-2.0-no-copyleft-exception`` too); none for a
        read id and for a text that states its variant."""
        if self.method != MATCHED or self.variant_stated is True:
            return ()
        return self.same_text


def _number(value: object) -> float | None:
    """*value* as a float when it is a number (a bool is none)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _ids(value: object) -> tuple[str, ...] | None:
    """*value* as a tuple of ids when it is a list; else ``None``."""
    return tuple(str(i) for i in value) if isinstance(value, list) else None


def _matched(
    source: StatementSource, row: Detection, outcome: Outcome
) -> LicenseStatement:
    """A statement of *outcome* with what LicenseID measured for *row*."""
    exact = row.get("exact")
    stated = row.get("variant_stated")
    return LicenseStatement(
        source.label,
        READ if row.get("method") in _WRITTEN_METHODS else MATCHED,
        outcome,
        path=source.path,
        exact=exact if isinstance(exact, bool) else None,
        similarity=_number(row.get("similarity")),
        coverage=_number(row.get("coverage")),
        variant_stated=stated if isinstance(stated, bool) else None,
        same_text=tuple(sorted(_same_text(row) - {str(row["expression"])})),
        texts=_ids(row.get("texts")),
    )


def _declared_id(lead: Detection) -> str | None:
    """The id the match *lead* declares: its own, or, when LicenseID guessed
    its variant (``variant_stated`` false), the bare id (:func:`open_name`);
    ``None`` when the variant is a guess and no bare id names the licence
    (the GFDL families)."""
    own = str(lead["expression"])
    if lead.get("variant_stated") is not False:
        return own
    named = open_name(own)
    if named != own:
        return named
    return (
        None
        if variant_twins(own.split(" WITH ", 1)[0]) or len(_same_text(lead)) > 1
        else own
    )


def _tie(source: StatementSource, rows: Sequence[Detection]) -> LicenseStatement:
    """The tie of *rows*, the matches ranked first: every id of theirs, of
    the texts they share and of their other variant, sorted, and those the
    input is only a fragment of."""
    ids: set[str] = set()
    fragments: set[str] = set()
    for row in rows:
        named = _same_text(row) | set(variant_twins(str(row["expression"])))
        ids |= named
        if _fragment(row):
            fragments |= named
    return replace(
        _matched(source, rows[0], TIE),
        candidates=tuple(sorted(ids)),
        fragments=tuple(sorted(fragments)),
    )


def _ranked_first(rows: Sequence[Detection], gate: float) -> list[Detection]:
    """The matches of *rows* ranked first (:func:`_first_ranked`), in an
    order of Pitloom's own, never LicenseID's: a match whose variant the
    text states before one it does not, then by id."""
    return sorted(
        _first_ranked(rows, gate),
        key=lambda row: (row.get("variant_stated") is not True, str(row["expression"])),
    )


def _holds_own_text(match: Detection) -> bool:
    """Whether *match*'s text is the one text LicenseID finds whole in the
    input (``texts``), its rule for a caller: a score hides a changed term."""
    texts = _ids(match.get("texts")) or ()
    return len(texts) == 1 and texts[0] in _same_text(match)


def _near_miss(source: StatementSource, match: Detection) -> LicenseStatement:
    """The near miss of *match*'s licence, named as it would be declared: its
    bare id when LicenseID guessed the variant (:func:`_declared_id`)."""
    named = _declared_id(match) or str(match["expression"])
    return replace(_matched(source, match, NEAR_MISS), candidates=(named,))


def _one_text(source: StatementSource, lead: Detection) -> LicenseStatement:
    """The statement of matches ranked first that all have *lead*'s text:
    its declared id (:func:`_declared_id`); a tie of the ids sharing the
    text when none names them; a notice when the input is only a
    fragment of the text: it names its licence and declares none
    (:func:`_whole_notice` may); or a near miss when LicenseID does not
    find that text whole in the input, however high its score."""
    declared = _declared_id(lead)
    if declared is None:
        return _tie(source, [lead])
    shared = _same_text(lead)
    # a text no other id shares has no other id, whatever is declared
    others = tuple(sorted(shared - {declared})) if len(shared) > 1 else ()
    if not _fragment(lead):
        if lead.get("method") == "text" and not _holds_own_text(lead):
            return _near_miss(source, lead)
        found = _matched(source, lead, ID)
        return replace(found, expression=declared, same_text=others)
    notice = _matched(source, lead, NOTICE)
    return replace(notice, candidates=(declared,), same_text=others)


def _whole_notice(
    detector: LicenseDetector,
    rest: str,
    rows: Sequence[Detection],
    reading: tuple[StatementSource, ReadingThresholds],
) -> LicenseStatement | None:
    """Rule X: the notice that *rest*, a text without its copyright lines,
    is the whole of, declaring its id; ``None`` when it is none. *rows*:
    LicenseID's matches for *rest*. The match ranked first, or of several
    licence texts ranked first alike the one *rest* names
    (:func:`~pitloom.extract._license_notice.named_among`), is a fragment
    within the thresholds of a notice."""
    source, thresholds = reading
    texts: list[Detection] = []
    for row in _ranked_first(rows, thresholds.gate):
        if not any(str(row["expression"]) in _same_text(kept) for kept in texts):
            texts.append(row)
    lead = texts[0] if len(texts) == 1 else named_among(detector, texts, rest)
    if lead is None or not _fragment(lead):
        return None
    similarity = _number(lead.get("similarity"))
    coverage = _number(lead.get("coverage"))
    declared = _declared_id(lead)
    if (
        similarity is None
        or coverage is None
        or declared is None
        or similarity < thresholds.notice_similarity
        or coverage >= thresholds.notice_coverage
    ):
        return None
    shared = _same_text(lead)
    return replace(
        _matched(source, lead, NOTICE),
        candidates=(declared,),
        expression=declared,
        same_text=tuple(sorted(shared - {declared})) if len(shared) > 1 else (),
    )


def _under_gate(
    source: StatementSource,
    results: Sequence[Detection],
    thresholds: ReadingThresholds,
) -> LicenseStatement:
    """The statement when no match of *results* meets the gate: a near miss
    naming the nearest, when its similarity reaches
    ``near_miss_similarity``; else no match."""
    nearest = max(
        results,
        key=lambda row: (float(row["score"]), str(row["expression"])),
        default=None,
    )
    if nearest is not None:
        similarity = _number(nearest.get("similarity"))
        if similarity is not None and similarity >= thresholds.near_miss_similarity:
            return _near_miss(source, nearest)
    return LicenseStatement(source.label, MATCHED, NO_MATCH, path=source.path)


def _from_results(
    source: StatementSource,
    results: Sequence[Detection],
    several: tuple[str, ...],
    thresholds: ReadingThresholds,
) -> LicenseStatement:
    """The statement LicenseID's *results* for one text give; *several*:
    the licences it holds when they are several."""
    if several:
        texts = _ids(results[0].get("texts")) if results else None
        return LicenseStatement(
            source.label,
            MATCHED,
            SEVERAL_TEXTS,
            path=source.path,
            candidates=several,
            texts=texts,
        )
    first = _ranked_first(results, thresholds.gate)
    if not first:
        return _under_gate(source, results, thresholds)
    lead = first[0]
    twins = _same_text(lead)
    if any(str(row["expression"]) not in twins for row in first[1:]):
        return _tie(source, first)
    return _one_text(source, lead)


def _read_text(
    text: str,
    source: StatementSource,
    thresholds: ReadingThresholds,
    declared: bool,
) -> LicenseStatement:
    """The statement of the licence text *text*, matched by LicenseID with
    no hint, the variant it guesses neither taken nor said; not read when
    the database cannot be used. A notice, and a tie of fragments, is read
    again without its copyright lines
    (:func:`_whole_notice`); a text of copyright lines only is not, and a
    second reading that fails leaves the first as it is."""
    first: list[Sequence[Detection]] = []

    def read(detector: LicenseDetector) -> LicenseStatement:
        with relay_licenseid_warnings(guesses=False):
            results = detector.detect(text)
        first.append(results)
        several = _several_licences(detector, text, results, thresholds.gate)
        return _from_results(source, results, several, thresholds)

    def whole(detector: LicenseDetector) -> LicenseStatement | None:
        rest = without_copyright_lines(text)
        if not rest.strip():
            return None
        rows = first[0]
        if rest != text:
            with relay_licenseid_warnings(guesses=False):
                rows = detector.detect(rest)
        return _whole_notice(detector, rest, rows, (source, thresholds))

    found = ask_detector(read, declared=declared)
    if found is None:
        return LicenseStatement(source.label, MATCHED, NOT_READ, path=source.path)
    if found.outcome != NOTICE and not found.fragments:
        return found
    return ask_detector(whole, declared=declared) or found


def read_statement(
    text: str | None,
    source: StatementSource,
    *,
    thresholds: ReadingThresholds = RULED_THRESHOLDS,
    beside_stated: bool = False,
) -> LicenseStatement | None:
    """Read *text*, what *source* says of a licence, alone: no other
    statement steers the reading.

    ``None`` when there is no statement (*text* is ``None``). A blank
    value, a placeholder (``UNKNOWN``, ``NOASSERTION``) and a file's text
    too short for a licence body with no ``SPDX-License-Identifier`` tag
    are not read. A value LicenseID reads as an id or expression is that,
    canonical and as written (``GPLv2`` is ``GPL-2.0``, with no variant);
    ``NONE`` is itself. A short value that names no licence (``BSD
    License``) is a statement with no match, when it is no file's text; so
    is a longer one of one line that matches none.
    Any other text is matched (:func:`_from_results`) under *thresholds*.

    *beside_stated* changes no reading: it says that another statement
    names a licence, so a missing database is an ``INFO:`` line, as for
    0.25.2's second opinion."""
    if text is None:
        return None
    classified = classify_license(text, warn=False)
    stripped = text.strip()
    if classified is None or classified.kind == "noassertion":
        return LicenseStatement(
            source.label, READ, NOT_READ, path=source.path, written=stripped
        )
    if classified.kind in ("expression", "none"):
        return LicenseStatement(
            source.label,
            READ,
            ID,
            path=source.path,
            expression=classified.value,
            written=stripped,
            variant_stated=value_variant_stated(classified.value),
            resolution=classified.resolution,
        )
    if len(stripped) < _MIN_LICENSE_TEXT_LENGTH and not _TAG_RE.search(stripped):
        outcome: Outcome = NO_MATCH if source.path is None else NOT_READ
        return LicenseStatement(
            source.label, READ, outcome, path=source.path, written=stripped
        )
    found = _read_text(text, source, thresholds, beside_stated)
    if source.path is None and found.outcome == NO_MATCH:
        # words of any length, no licence's text: read as a short value is
        return LicenseStatement(source.label, READ, NO_MATCH, written=stripped)
    return found


__all__ = [
    "ID",
    "MATCHED",
    "NEAR_MISS",
    "NOTICE",
    "NOT_READ",
    "NO_MATCH",
    "NEAR_MISS_SIMILARITY",
    "NOTICE_COVERAGE",
    "NOTICE_SIMILARITY",
    "READ",
    "RULED_THRESHOLDS",
    "SCORE_GATE",
    "SEVERAL_TEXTS",
    "TIE",
    "LicenseStatement",
    "Method",
    "Outcome",
    "ReadingThresholds",
    "StatementSource",
    "bare_id",
    "read_statement",
    "variant_candidates",
    "variant_twins",
]
