# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""LicenseID's matches for the licence-statement tests, as LicenseID 0.10.1
gives them (run 2026-12-05) unless a row says it is made up, and a reader
that answers with them.

See also: test_license_statement.py and test_license_conclude.py (their
users); tests/assemble/_license_rows.py (the rows of the 0.25.2 reading).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast
from unittest.mock import Mock, create_autospec

import pytest
from licenseid import Detection, LicenseDetector
from licenseid.comparetypes import TextRun

from pitloom.extract._license_statement import (
    ID,
    READ,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_thresholds import RULED_THRESHOLDS, ReadingThresholds

#: A text long enough to be matched, of no licence.
TEXT = "the text of a licence file\n" * 8
FILE = StatementSource("LICENSE", "LICENSE")
MANIFEST = StatementSource("project.license")


def row(expression: str, score: float = 1.0, **fields: object) -> Detection:
    """One match: a whole text, close and not exact, unless *fields* say
    otherwise."""
    found: dict[str, object] = {
        "expression": expression,
        "method": "text",
        "exact": False,
        "score": score,
        "similarity": 0.98,
        "coverage": 1.0,
        "variant_stated": None,
        "same_text": None,
        "texts": [expression],
    }
    found.update(fields)
    return cast("Detection", found)


def twins(stem: str, **fields: object) -> list[Detection]:
    """The two matches of a whole text that states no variant."""
    only, later = f"{stem}-only", f"{stem}-or-later"
    found = [
        row(only, variant_stated=False, same_text=[later], texts=[only]),
        row(later, variant_stated=False, same_text=[only], texts=[only]),
    ]
    return [cast("Detection", {**match, **fields}) for match in found]


MIT_TEXT = [row("MIT", similarity=0.9751)]
BSD3_TEXT = [row("BSD-3-Clause")]
GPL2_TEXT = twins("GPL-2.0", similarity=0.9881)
LGPL3_TEXT = twins("LGPL-3.0", similarity=0.996)
#: A GPL 2 "or (at your option) any later version" notice, alone.
GPL2_LATER_NOTICE = [
    row(
        "GPL-2.0-or-later",
        similarity=1.0,
        coverage=0.0275,
        variant_stated=True,
        same_text=["GPL-2.0-only"],
        texts=None,
    ),
    row(
        "GPL-2.0-only",
        similarity=1.0,
        coverage=0.0275,
        variant_stated=False,
        same_text=["GPL-2.0-or-later"],
        texts=None,
    ),
]
#: Made up: a whole text that states its variant. LicenseID 0.10.1 reads
#: the GPL 2 text with an "or later" notice beside it as stating none.
GPL2_LATER_TEXT = [
    row("GPL-2.0-or-later", variant_stated=True, same_text=["GPL-2.0-only"]),
    row("GPL-2.0-only", variant_stated=False, same_text=["GPL-2.0-or-later"]),
]
#: The Apache 2.0 header and nothing else, the tie taken out: a whole
#: notice by rule X.
APACHE_WHOLE = [row("Apache-2.0", similarity=1.0, coverage=0.0539, texts=None)]
#: The same with its tie, as LicenseID 0.10.1 answers (run 2026-12-08).
APACHE_TIED = [
    *APACHE_WHOLE,
    row("FSL-1.1-ALv2", similarity=1.0, coverage=0.149, texts=None),
]
#: The names of the licence list, normalised as LicenseID 0.10.1 gives them.
NAMES = {
    "Apache-2.0": "apache license 2 0",
    "FSL-1.1-ALv2": "functional source license version 1 1 alv2 future license",
    "MIT": "mit license",
    "MIT-0": "mit no attribution",
}
#: The Apache 2.0 header under a copyright line, and with a condition
#: after it: neither is a whole notice.
APACHE_NOTICE = [
    row("Apache-2.0", similarity=0.9247, coverage=0.0564, texts=None),
    row("FSL-1.1-ALv2", 0.9653, similarity=0.9663, coverage=0.1577, texts=None),
]
APACHE_NOTICE_BESIDE = [
    row("Apache-2.0", 0.9187, similarity=0.744, coverage=0.0922, texts=None)
]
MPL_TEXT = [
    row("MPL-2.0", exact=True, same_text=["MPL-2.0-no-copyleft-exception"]),
    row(
        "MPL-2.0-no-copyleft-exception",
        exact=True,
        same_text=["MPL-2.0"],
        texts=["MPL-2.0"],
    ),
]
#: Two whole texts ranked first alike, as LicenseID 0.10.0 ranked a
#: verbatim MIT text.
MIT_JSON_TIE = [row("MIT"), row("JSON", texts=["MIT"])]
#: One sentence of the MIT grant: a fragment of each licence that holds it.
GRANT = [
    row("MIT-0", similarity=1.0, coverage=0.2, texts=None),
    row("MIT", similarity=1.0, coverage=0.1176, texts=None),
]
#: A MIT text with conditions added: under the gate.
NEAR_MIT = [row("MIT", 0.8267, similarity=0.7767, texts=None)]


def stated(expression: str) -> LicenseStatement:
    """A read statement of *expression*, as a manifest states it."""
    found = read_statement(expression, MANIFEST)
    if found is None or found.outcome != ID or found.method != READ:
        raise AssertionError(f"not read as an id: {expression!r}")
    return found


def comparison(
    runs: Sequence[object] | None, status: str = "compared"
) -> dict[str, object]:
    """What ``compare`` gives, in the keys that are read, with no place."""
    return {"status": status, "start": None, "end": None, "runs": runs}


def detector_of(rows: Sequence[Detection], held: object = None) -> LicenseDetector:
    """A detector that answers *rows* for any text, and *held* when asked
    for the texts a text holds."""
    detector = create_autospec(LicenseDetector, instance=True)
    detector.detect.return_value = list(rows)
    detector.texts.return_value = held
    detector.compare.return_value = comparison([])
    detector.db = Mock(spec=["get_license_details"])
    detector.db.get_license_details.side_effect = lambda licence_id: (
        {"norm_name": NAMES[licence_id]} if licence_id in NAMES else None
    )
    return cast("LicenseDetector", detector)


def read_rows(
    monkeypatch: pytest.MonkeyPatch,
    rows: Sequence[Detection],
    *,
    source: StatementSource = FILE,
    thresholds: ReadingThresholds = RULED_THRESHOLDS,
    text: str = TEXT,
) -> LicenseStatement:
    """The statement :func:`read_statement` gives for the licence text
    *text*, which LicenseID answers with *rows*."""
    detector = detector_of(rows)
    monkeypatch.setattr(
        "pitloom.extract._license_text_match._detector",
        lambda **_: detector,
    )
    found = read_statement(text, source, thresholds=thresholds)
    if found is None:
        raise AssertionError("no statement")
    return found


def text_run(licence: str = "", file: str = "", **fields: object) -> TextRun:
    """A difference among the terms, unless *fields* say otherwise."""
    kind = "replaced" if licence and file else "missing" if licence else "added"
    found: dict[str, object] = {
        "kind": kind,
        "place": "inside",
        "start": 0,
        "end": len(file),
        "file_text": file,
        "file_words": file.lower() or None,
        "license_text": licence or None,
        "copyright": False,
        "accepted": None,
        "open": None,
    }
    return cast("TextRun", {**found, **fields})


def filled_run(licence: str, file: str, **fields: object) -> TextRun:
    return text_run(licence, file, kind="filled", place="variable", **fields)
