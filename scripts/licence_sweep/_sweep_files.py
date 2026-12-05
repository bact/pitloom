# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""File-level records: what one licence file reads as, taken alone.

For each file of the corpus, Pitloom's reading
(``pitloom.extract._license_text_match.read_license_text``) with nothing
stated and with each of :data:`STATED`, and beside it LicenseID's own
first rows (``LicenseDetector().detect()``). ``coverage`` is the input's
words over the licence's words (a size), ``similarity`` the fit, and
``score`` only ranks.

Runs in the swept tree's process (``_sweep_worker.py``): the ``pitloom``
imported here is that tree's.

See also: ``_sweep_corpus.py`` (the files), ``_sweep_counters.py`` (what
is counted from these records).
"""

from __future__ import annotations

import re
import warnings
from collections.abc import Callable, Mapping
from typing import Any

from _sweep_corpus import CorpusFile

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
#: Under this many characters Pitloom reads no licence text (its
#: ``_MIN_LICENSE_TEXT_LENGTH``; copied, not imported).
MIN_CHARS = 100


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


def _read(read: Callable[..., object], text: str, stated: str) -> dict[str, Any]:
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


def file_record(
    entry: CorpusFile,
    raw: bytes,
    read: Callable[..., object],
    detector: Any,
) -> dict[str, Any]:
    """The file-level record of *entry* (bytes *raw*), read with *read*
    (Pitloom's reader) and *detector* (a ``licenseid.LicenseDetector``)."""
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
            "readings": {s: _read(read, text, s) for s in ("", *STATED)},
            "rows": [row_facts(row) for row in rows[:ROWS_KEPT]],
            "row_count": len(rows),
            "best_similarity": plain(max(similarities)) if similarities else None,
            "held": plain(held),
            "tag": tag_facts(text, detector.detect),
        }
        record["warnings"] = sorted({str(w.message) for w in caught})
    return record
