# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Licence text detection with LicenseID's detector.

:func:`read_license_text` names the SPDX licence a text is, from the
LicenseID database: built once per process (:func:`_get_detector`), warned
about once when it cannot be used (:func:`_database_unusable`), and read
with the stated licence winning among those ranked first; a text of
several licences is none, said apart (:class:`LicenseTextReading`) so a
search over licence files stops there. Build the database before first use::

    licenseid update --source packaged

Every LicenseID call runs inside
:func:`pitloom.extract._licenseid_relay.relay_licenseid_warnings`.

See also: :mod:`pitloom.extract._license` (licence files and a stated
licence) and :mod:`pitloom.extract.remote.huggingface_fetch` (a Hub
repository's licence files), the callers, and
:mod:`pitloom.extract._license_detect` (which files are read).
"""

from __future__ import annotations

import functools
import hashlib
import logging
import re
from collections.abc import Sequence
from typing import NamedTuple

from licenseid import DatabaseNotReadyError, Detection, LicenseDetector

from pitloom.core.internal_error import reraise_internal
from pitloom.extract._license_classify import classify_license
from pitloom.extract._license_detect import (
    _looks_like_spdx_license_expression,
    _looks_like_spdx_license_id,
)
from pitloom.extract._licenseid_relay import relay_licenseid_warnings
from pitloom.messages.licences import (
    say_license_db_missing,
    say_license_notice,
    warn_license_db_unusable,
)

_logger = logging.getLogger(__name__)

__all__ = [
    "LicenseTextReading",
    "detect_license_from_text",
    "read_license_text",
    "say_notice_not_concluded",
]


@functools.lru_cache(maxsize=1)
def _get_detector() -> LicenseDetector:
    """Return a process-wide shared detector instead of one per lookup --
    each construction opens a sqlite3 connection, wasteful at project scale.
    A failed construction raises and is not cached: :func:`_detector` retries
    it on the next lookup. What LicenseID warns while building it (a
    database built by an older release) is relayed."""
    with relay_licenseid_warnings():
        return LicenseDetector()


#: The memo key of the ``WARNING:`` about the database: one per process,
#: whichever of :func:`_database_unusable`'s warnings comes first.
_DB_WARNED = "licenseid database"
#: The memo key of the ``INFO:`` for a missing database.
_DB_MISSING_INFO = "licenseid database missing"


def _missing_database_path(exc: BaseException) -> str | None:
    """The path LicenseID looked for when *exc* says the database file is
    absent there (condition ``not found``, the path as its detail), so a
    missing database names where Pitloom looked; ``None`` for an empty,
    invalid or unreadable database. ``no home directory`` is a setup problem
    (no path was looked at), not a database to build: ``None`` too."""
    if (
        isinstance(exc, DatabaseNotReadyError)
        and exc.condition == "not found"
        and exc.detail
        and exc.detail != "no home directory"
    ):
        return exc.detail
    return None


def _database_unusable(exc: BaseException, *, declared: bool = False) -> None:
    """Say once per process that the database cannot be used, and drop the
    cached detector, so the next lookup builds (and checks) it again.

    A missing database is ``license-db-missing``: with *declared* (a licence
    is stated, so only the licence-file second opinion needs the database)
    said once at INFO, the stated value recorded as it is; else a
    ``WARNING:``. A declared licence text, which only the database can read,
    is no *declared* lookup. An empty, invalid or unreadable database, or no
    home directory, is ``license-db-unusable``. Either ``WARNING:`` is said
    once per process, whichever comes first. A declared name too short to
    be a licence text never gets here (:data:`_MIN_LICENSE_TEXT_LENGTH`)."""
    _get_detector.cache_clear()
    path = _missing_database_path(exc)
    if path is not None:
        say_license_db_missing(
            _logger,
            declared=declared,
            once=_DB_MISSING_INFO if declared else _DB_WARNED,
            path=path,
        )
        return
    warn_license_db_unusable(_logger, once=_DB_WARNED, failure=exc)


def _detector(*, declared: bool = False) -> LicenseDetector | None:
    """The shared detector, or None when the database cannot be used
    (missing, empty, unreadable). Warned once per process (*declared*:
    :func:`_database_unusable`); retried on every lookup, so a database
    built later in a long-lived process is used."""
    try:
        return _get_detector()
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        _database_unusable(exc, declared=declared)
        return None


_MIN_LICENSE_TEXT_LENGTH = 100
"""Below this length, *text* is a short label (e.g. ``"MIT License
(MIT)"``, seen in real-world ``[project.license].text`` values), not an
actual licence body: a fragment a few List texts share scores 1 for each
of them (one line of the MIT grant names ``Adobe-Glyph``,
``Bitstream-Vera`` and others). Every real SPDX license text is well over
this length (0BSD, the shortest, is ~500 characters), so this only ever
excludes non-license-body input, never a genuine short license."""


#: The ids an expression names; operators are not ids.
_EXPRESSION_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+:-]*")
_EXPRESSION_OPERATORS = frozenset({"and", "or", "with"})


def _stated_ids(stated: str | None) -> frozenset[str]:
    """The licence ids *stated* names, case-folded, as the declared licence
    reads them (:func:`~pitloom.extract._license_classify.classify_license`:
    ``MIT OR GPL-2.0+`` names ``MIT`` and ``GPL-2.0-or-later``, the List
    name ``Apache License 2.0`` names ``Apache-2.0``); an id or expression
    LicenseID reads nothing in as written; none for a licence text or a
    name it does not read."""
    classified = classify_license(stated, warn=False)
    if classified is not None and classified.kind == "expression":
        value = classified.value
    else:
        value = (stated or "").strip()
        if not (
            _looks_like_spdx_license_id(value)
            or _looks_like_spdx_license_expression(value)
        ):
            return frozenset()
    return frozenset(
        token.casefold()
        for token in _EXPRESSION_ID_RE.findall(value)
        if token.casefold() not in _EXPRESSION_OPERATORS
    )


def _first_ranked(results: Sequence[Detection], threshold: float) -> list[Detection]:
    """The matches of *results* ranked first: those with the top score, when
    it meets *threshold*, in LicenseID's order; none otherwise. The score
    ranks (a licence text the input holds whole, and first, scores 1); it
    does not measure how closely each match fits."""
    top = max((float(r["score"]) for r in results), default=-1.0)
    if top < threshold:
        return []
    return [r for r in results if float(r["score"]) == top]


def _same_text(match: Detection) -> frozenset[str]:
    """*match*'s id and the ids LicenseID says have its licence's text
    (``LGPL-2.1-or-later`` for ``LGPL-2.1-only``, ``MPL-2.0`` for
    ``MPL-2.0-no-copyleft-exception``): a text cannot tell them apart."""
    same = match.get("same_text")
    others = {str(i) for i in same} if isinstance(same, list) else set()
    return frozenset({str(match["expression"]), *others})


#: LicenseID's ``coverage`` below which the input is a fragment of the
#: licence's text (:class:`licenseid.Detection`).
_FRAGMENT_COVERAGE = 0.8


def _fragment(match: Detection) -> bool:
    """Whether the input is only a fragment of *match*'s licence text: its
    ``coverage`` under :data:`_FRAGMENT_COVERAGE`, the text not in the
    ``texts`` LicenseID finds whole. A match with no coverage (a tag, a
    field, a name) is no fragment."""
    coverage = match.get("coverage")
    if not isinstance(coverage, (int, float)):
        return False
    held = match.get("texts")
    if isinstance(held, list) and str(match["expression"]) in held:
        return False
    return float(coverage) < _FRAGMENT_COVERAGE


def _stated_of(match: Detection, wanted: frozenset[str]) -> str | None:
    """The id *wanted* (stated) names among *match*'s id and the ids sharing
    its text (:func:`_same_text`), *match*'s own first; ``None`` when it
    names none. When the input states *match*'s variant (``variant_stated``:
    an "or later" notice is ``LGPL-2.1-or-later``), a stated twin of the
    other variant does not win: *match*'s id stands, so the declared and the
    concluded licence differ visibly. A ``variant_stated`` that is not
    ``True`` (absent, not a bool) states nothing."""
    own = str(match["expression"])
    for licence_id in (own, *sorted(_same_text(match) - {own})):
        if licence_id.casefold() in wanted:
            return own if match.get("variant_stated") is True else licence_id
    return None


def _one_text(lead: Detection, wanted: frozenset[str]) -> str | None:
    """The licence of matches ranked first that all have *lead*'s text: the
    id *wanted* (stated) names among them (:func:`_stated_of`), whatever the
    coverage (``MPL-2.0-no-copyleft-exception`` stated on the MPL notice,
    ``LGPL-2.1-only`` on a verbatim LGPL 2.1 text); else *lead*'s id, unless
    the input is only a fragment of its text (:func:`_fragment`): a
    sentence or a notice is that licence only when the package states it."""
    found = _stated_of(lead, wanted)
    if found is not None:
        return found
    return None if _fragment(lead) else str(lead["expression"])


class _Decision(NamedTuple):
    """What the matches ranked first decide (:func:`_decide`): the licence,
    or ``None``; *notice*, the licence a lone fragment ranked first reads
    as when nothing stated agrees with it (so none is concluded)."""

    expression: str | None
    notice: str | None = None


def _decide(
    results: Sequence[Detection],
    threshold: float,
    stated: str | None,
    file_licence: str | None = None,
) -> _Decision:
    """The licence *results* give (:func:`read_license_text`) from the
    matches ranked first (:func:`_first_ranked`). When they all have the
    first's text, :func:`_one_text` decides; a fragment it does not
    conclude is the *notice*. Matches of two texts are a tie: an id
    *stated* among them or their twins (:func:`_stated_of`) wins unless the
    input is only a fragment of its text (a sentence of the MIT grant
    scores 1 for MIT, ICU, JSON and more); else no answer. *file_licence*
    (:func:`read_license_text`) counts as stated."""
    first = _first_ranked(results, threshold)
    if not first:
        return _Decision(None)
    wanted = _stated_ids(stated) | _stated_ids(file_licence)
    lead = first[0]
    same = _same_text(lead)
    if all(str(result["expression"]) in same for result in first[1:]):
        found = _one_text(lead, wanted)
        return _Decision(found, None if found else str(lead["expression"]))
    for result in first:
        found = None if _fragment(result) else _stated_of(result, wanted)
        if found is not None:
            return _Decision(found)
    return _Decision(None)


def _answer(
    results: Sequence[Detection], threshold: float, stated: str | None
) -> str | None:
    """The licence :func:`_decide` gives, or ``None``."""
    return _decide(results, threshold, stated).expression


def _held_texts(
    detector: LicenseDetector, text: str, results: Sequence[Detection]
) -> list[str] | None:
    """The List texts LicenseID finds whole in *text*, in file order: the
    ``texts`` its matches *results* carry (the same list on each), or, with
    no match, :meth:`licenseid.LicenseDetector.texts`, as LicenseID answers
    no match for some texts of several licences (numpy's); ``None`` when it
    finds none. A match that is not a text match (an
    ``SPDX-License-Identifier`` tag, a name) carries none and is not asked
    again: what it names stands."""
    if results:
        held: object = results[0].get("texts")
    else:
        with relay_licenseid_warnings():
            held = detector.texts(text)
    return held if isinstance(held, list) else None


def _holds_several_texts(
    detector: LicenseDetector, text: str, results: Sequence[Detection]
) -> bool:
    """Whether *text* holds two or more List texts (:func:`_held_texts`).
    Such a file has no one licence: its top match is only one of them
    (numpy's ``LICENSE.txt`` holds BSD-3-Clause, BSD-3-Clause-Open-MPI and
    the GPL-3.0 text of a bundled library), and the texts alone cannot say
    whether they combine with ``AND`` or ``OR`` (Highway's are a choice)."""
    held = _held_texts(detector, text, results)
    return held is not None and len(held) > 1


def _notice_beside_another_text(results: Sequence[Detection], threshold: float) -> bool:
    """Whether the input is a fragment of the licence ranked first
    (:func:`_fragment`: a notice) and holds the whole List text of a
    licence outside that licence's text (:func:`_same_text`): two
    licences, as for :func:`_holds_several_texts`. python-dateutil's
    ``LICENSE`` is an Apache 2.0 notice, then the BSD-3-Clause text."""
    first = _first_ranked(results, threshold)
    if not first or not _fragment(first[0]):
        return False
    held = first[0].get("texts")
    family = _same_text(first[0])
    return isinstance(held, list) and any(str(i) not in family for i in held)


class LicenseTextReading(NamedTuple):
    """What :func:`read_license_text` found in a text: the licence it is
    (*expression*), or ``None``; *several_texts* when it holds the texts of
    several licences (:func:`_holds_several_texts`), which is no licence but
    is not "no licence text" either: a search over licence files stops at
    it, where a ``None`` alone moves on to the next file. *notice*: the
    licence a notice or fragment ranked first alone reads as when nothing
    stated agrees with it, so none is concluded
    (:func:`say_notice_not_concluded`)."""

    expression: str | None
    several_texts: bool = False
    notice: str | None = None


_NO_READING = LicenseTextReading(None)
_SEVERAL_TEXTS = LicenseTextReading(None, several_texts=True)


def read_license_text(
    text: str,
    threshold: float = 0.85,
    *,
    stated: str | None = None,
    file_licence: str | None = None,
) -> LicenseTextReading:
    """Read *text* as a licence with the LicenseID library.

    The expression is the top-ranked SPDX License ID when its score meets
    *threshold*, or ``None`` when *text* is too short to be a real licence
    body (decided before the database is looked up, so nothing is said about
    it), the database cannot be used, or no match meets the threshold. A
    licence *stated* (the manifest's declared licence) makes a missing
    database an ``INFO:`` line (:func:`_database_unusable`). A *text* that
    holds the texts of several licences gives no expression, stated or not,
    and ``several_texts`` (:func:`_holds_several_texts`), as does a notice
    ranked first beside the whole text of another licence
    (:func:`_notice_beside_another_text`). Among the matches
    ranked first, and the ids sharing the first's text, an id *stated*
    names wins (of two texts, unless *text* is only a fragment of its
    licence); else the first, ``None`` when another ranked first has
    another text or *text* is only a fragment of its licence: a notice is
    a licence only when stated, and ``notice`` names it when not
    (:func:`_decide`). When *text* states its variant (an "or later"
    notice), a stated twin of the other variant does not win.

    *file_licence*, given only by a caller reading a stated licence text
    beside the same package's own licence files, is the licence those
    files give: it counts as stated, so a notice of it agrees (a ``License``
    header holding the Apache 2.0 notice beside the whole Apache 2.0 text).
    """
    # A text too short to be a licence body is no detection: decided before
    # the database is looked up, so a short label never reports one missing.
    if len(text.strip()) < _MIN_LICENSE_TEXT_LENGTH:
        return _NO_READING
    declared = bool(stated and stated.strip())
    detector = _detector(declared=declared)
    if detector is None:
        return _NO_READING
    try:
        with relay_licenseid_warnings():
            results = detector.detect(text)
        if _holds_several_texts(detector, text, results) or _notice_beside_another_text(
            results, threshold
        ):
            return _SEVERAL_TEXTS
        decision = _decide(results, threshold, stated, file_licence)
        return LicenseTextReading(decision.expression, notice=decision.notice)
    # The database failed after the detector was built (deleted, truncated,
    # corrupted): LicenseID raises this for any failed read.
    except DatabaseNotReadyError as exc:
        _database_unusable(exc, declared=declared)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        _logger.debug("licenseid detection failed: %s", exc)
    return _NO_READING


def detect_license_from_text(
    text: str, threshold: float = 0.85, *, stated: str | None = None
) -> str | None:
    """The SPDX licence *text* is, or ``None``: the expression of
    :func:`read_license_text`, for a caller that reads one text and
    searches no further."""
    return read_license_text(text, threshold, stated=stated).expression


def say_notice_not_concluded(reading: LicenseTextReading, text: str, file: str) -> None:
    """Say that the licence *file*, holding *text*, is only a notice of the
    licence *reading* names in ``notice``, not concluded without a stated
    licence that agrees: one ``INFO:``, ``license-ambiguous/notice``, once
    per file and text per process (a run reads a project more than once).
    Nothing when *reading* has no notice."""
    if reading.notice is None:
        return
    digest = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()
    say_license_notice(
        _logger,
        once=f"licence notice {file}\x00{digest}",
        file=file,
        expression=reading.notice,
    )
