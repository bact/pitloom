# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""File-level records: what one licence file reads as, taken alone.

For each file of the corpus, Pitloom's reading with nothing stated and
with each of :data:`STATED`, and beside it LicenseID's own first rows
(``LicenseDetector().detect()``). ``coverage`` is the input's words over
the licence's words (a size), ``similarity`` the fit, and ``score`` only
ranks. Where a fragment ranks first, the rows are taken once more for
the text without its copyright notice lines (``strip``: rule X of D8a).

The reader is ``read_license_text`` of the private module
``pitloom.extract._license_text_match``, the one private name the
harness imports (``_sweep_worker.py``); the notice lines are those of
the public ``pitloom.extract.copyright_notices.find_copyright_notices``.

Runs in the swept tree's process (``_sweep_worker.py``): the ``pitloom``
imported here is that tree's.

See also: ``_sweep_corpus.py`` (the files), ``_sweep_counters.py`` (what
is counted from these records).
"""

from __future__ import annotations

import re
import warnings
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from _sweep_corpus import CorpusFile
from _sweep_trials import MIN_CHARS, is_fragment

#: The stated values each file is read beside, after "nothing stated"
#: (``""``): the ids the corpus holds most, a bare deprecated id (D1),
#: a twin of each kind, an exception (D4), an expression (D6) and the
#: longer text that holds Apache 2.0 whole (D8a).
STATED: tuple[str, ...] = (
    "Apache-2.0",
    "BSD-3-Clause",
    "FSL-1.1-ALv2",
    "GPL-2.0",
    "GPL-2.0-only",
    "GPL-2.0-only WITH Classpath-exception-2.0",
    "GPL-3.0-or-later",
    "LGPL-2.1-only",
    "MIT",
    "MIT OR Apache-2.0",
    "MPL-2.0",
)
#: How many of LicenseID's rows are kept for each file.
ROWS_KEPT = 5
ROW_KEYS = (
    "expression",
    "method",
    "exact",
    "score",
    "similarity",
    "coverage",
    "same_text",
    "texts",
    "variant_stated",
)
_TAG = re.compile(r"SPDX-License-Identifier:[ \t]*([^\r\n]*)", re.IGNORECASE)


@dataclass(frozen=True)
class Readers:
    """What reads a file in the swept tree's process: *read* is
    Pitloom's ``read_license_text``, *detector* a
    ``licenseid.LicenseDetector``, *notices* Pitloom's
    ``find_copyright_notices``."""

    read: Callable[..., object]
    detector: Any
    notices: Callable[[str], list[str]]


def plain(value: object) -> Any:
    """*value* as JSON can hold it, floats rounded to four places so that
    two machines write the same digits."""
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(plain(v) for v in value)
    return str(value)


def row_facts(row: Mapping[str, object]) -> dict[str, Any]:
    """The facts of one LicenseID *row* the sweep keeps (:data:`ROW_KEYS`)."""
    return {key: plain(row.get(key)) for key in ROW_KEYS}


def reading_facts(reading: object) -> dict[str, Any]:
    """Every field of a reading that is set: a ``NamedTuple`` today
    (``expression``, ``several``, ``notice``, ``rule``); a field a later
    tree adds is kept too."""
    as_dict = getattr(reading, "_asdict", None)
    fields = as_dict() if callable(as_dict) else {"value": reading}
    return {k: plain(v) for k, v in sorted(fields.items()) if v not in (None, (), [])}


def reading_of(read: Callable[..., object], text: str, stated: str) -> dict[str, Any]:
    """One reading of *text*; an exception is recorded, not raised, so a
    tree whose reader takes no ``stated`` still gives every other record."""
    try:
        if stated:
            return reading_facts(read(text, stated=stated))
        return reading_facts(read(text))
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        first = (str(exc).splitlines() or [""])[0]
        return {"error": f"{type(exc).__name__}: {first}"}


def tag_facts(text: str, detect: Callable[[str], list[Any]]) -> dict[str, Any] | None:
    """What stands beside an ``SPDX-License-Identifier`` tag in *text*:
    the tags' values, the characters left when their lines are taken out,
    and LicenseID's first row for what is left when it is long enough to
    be a text; ``None`` for a text with no tag."""
    ids = [match.strip() for match in _TAG.findall(text)]
    if not ids:
        return None
    beside = "\n".join(
        line for line in text.splitlines() if not _TAG.search(line)
    ).strip()
    first = None
    if len(beside) >= MIN_CHARS:
        rows = detect(beside)
        first = row_facts(rows[0]) if rows else None
    return {"ids": ids, "beside_chars": len(beside), "beside_first": first}


_WORDS = re.compile(r"[a-z0-9]+")
#: The words of a licence, by a label: one candidate for the second
#: condition of "matches nothing" (D8b). English only.
LICENCE_WORDS: dict[str, re.Pattern[str]] = {
    "copyright": re.compile(r"copyright"),
    "liable": re.compile(r"liab(?:le|ility)"),
    "licence": re.compile(r"licen[cs]"),
    "permission": re.compile(r"permi(?:ssion|t)"),
    "rights": re.compile(r"\bright(?:s)?\b"),
    "warranty": re.compile(r"warrant"),
}


def licence_words(text: str) -> list[str]:
    """The labels of :data:`LICENCE_WORDS` that stand in *text*."""
    lowered = text.lower()
    return [label for label, word in LICENCE_WORDS.items() if word.search(lowered)]


_VERSION = re.compile(r"\s(?:v|version)?\s?\d")


def names_licence(detector: Any, expression: str, text: str) -> bool:
    """Whether *text* names the licence *expression*: the words of its
    name in the licence list, up to its version (``apache license``,
    ``gnu lesser general public license``), stand in *text* in that
    order. A name of one word, or an id the list does not know, names
    nothing."""
    details = detector.db.get_license_details(expression)
    name = str((details or {}).get("norm_name") or "")
    stem = _VERSION.split(name, maxsplit=1)[0].strip()
    words = " ".join(_WORDS.findall(text.lower()))
    return " " in stem and f" {stem} " in f" {words} "


#: The longest one-line file Pitloom may take as a statement (its
#: test for an expression; for a bare id it is under :data:`MIN_CHARS`).
ONE_LINE_MAX = 200


def one_line(text: str) -> str | None:
    """*text* without its outer white space when that is one line of at
    most :data:`ONE_LINE_MAX` characters, else ``None``: Pitloom takes
    such a file as a statement, an id or an expression, before it reads
    any text (``_sweep_search.states_an_id``)."""
    stripped = text.strip()
    short = stripped and len(stripped) <= ONE_LINE_MAX and "\n" not in stripped
    return stripped if short else None


def strip_facts(text: str, rows: list[Any], readers: Readers) -> dict[str, Any] | None:
    """Rule X of D8a, measured: where a fragment ranks first in *text*
    (*rows*), LicenseID's first rows for the text without the lines
    Pitloom finds to be copyright notices, the notices taken out
    (``removed``, how many lines) and the characters left. Each row
    says whether the text names its licence (``named``,
    :func:`names_licence`): one way to break a tie. ``None`` where no
    fragment ranks first."""
    if not rows or not is_fragment(row_facts(rows[0])):
        return None
    notices = set(readers.notices(text))
    lines = text.splitlines()
    kept = [
        line for line in lines if line.strip().lstrip("\ufeff").strip() not in notices
    ]
    rest = "\n".join(kept) + "\n"
    again = readers.detector.detect(rest) if len(kept) < len(lines) else rows
    return {
        "removed": len(lines) - len(kept),
        "chars": len(rest.strip()),
        "row_count": len(again),
        "rows": [
            {
                **row_facts(row),
                "named": names_licence(readers.detector, row["expression"], rest),
            }
            for row in again[:ROWS_KEPT]
        ],
    }


def file_record(entry: CorpusFile, raw: bytes, readers: Readers) -> dict[str, Any]:
    """The file-level record of *entry* (bytes *raw*), read with
    *readers*."""
    read, detector = readers.read, readers.detector
    text = raw.decode("utf-8", "replace")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        rows = detector.detect(text) if text.strip() else []
        held = detector.texts(text) if text.strip() and not rows else None
        similarities = [
            float(row["similarity"])
            for row in rows
            if isinstance(row.get("similarity"), (int, float))
        ]
        record = {
            "record": "file",
            "id": entry.shown,
            "kind": entry.kind,
            "dist": entry.dist,
            "version": entry.version,
            "sha256": entry.sha256,
            "chars": len(text.strip()),
            "readings": {s: reading_of(read, text, s) for s in ("", *STATED)},
            "rows": [row_facts(row) for row in rows[:ROWS_KEPT]],
            "row_count": len(rows),
            "best_similarity": plain(max(similarities)) if similarities else None,
            "held": plain(held),
            "tag": tag_facts(text, detector.detect),
            "strip": strip_facts(text, rows, readers),
            "words": licence_words(text),
            "listed": entry.listed,
            "line": one_line(text),
        }
        record["warnings"] = sorted({str(w.message) for w in caught})
    return record
