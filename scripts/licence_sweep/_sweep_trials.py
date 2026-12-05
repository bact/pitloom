# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Thresholds tried on one tree's file records: which files a value of
``similarity`` would move, for the two rules of D8 that read it.

Nothing here decides anything: a trial lists, for each value, the files
at or over it, so a value can be proposed with the cases it moves.

See also: ``_sweep_counters.py`` (the counters these stand beside).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

Record = dict[str, Any]

#: Pitloom's gate on the first row's ``score``.
GATE = 0.85
#: LicenseID's bound: under it the input is a fragment of the text.
FRAGMENT = 0.8


def is_fragment(row: dict[str, Any]) -> bool:
    """Whether the input is only a fragment of *row*'s licence text, as
    Pitloom's rule words it: ``coverage`` under :data:`FRAGMENT`, the
    text not among the ``texts`` LicenseID finds whole."""
    coverage = row.get("coverage")
    if not isinstance(coverage, (int, float)):
        return False
    return row["expression"] not in (row.get("texts") or []) and coverage < FRAGMENT


def top_rows(record: Record) -> list[dict[str, Any]]:
    """The kept rows that share the first row's score."""
    rows = record["rows"]
    return [r for r in rows if r["score"] == rows[0]["score"]] if rows else []


def alone_at_top(record: Record) -> bool:
    """Whether every row at the top score has the first row's text."""
    top = top_rows(record)
    twins = {top[0]["expression"], *(top[0].get("same_text") or [])}
    return all(r["expression"] in twins for r in top[1:])


#: The values of ``similarity`` each trial is run at.
TRIAL_VALUES = (0.5, 0.6, 0.7, 0.75, 0.8, 0.82, 0.84, 0.85, 0.86, 0.88, 0.9, 0.92, 0.94)


def notice_trial(files: Iterable[Record]) -> dict[str, list[str]]:
    """D8a tried at each value: the files where a fragment ranks first
    alone, at or over the gate, in a file of one text, whose
    ``similarity`` is at or over the value (so the file would declare
    the fragment's id). One line a distinct file: its first id, its
    ``similarity`` and one path."""
    seen: dict[str, tuple[float, str]] = {}
    for record in files:
        first = (record["rows"] or [None])[0]
        reading = record["readings"][""]
        if first is None or not is_fragment(first) or reading.get("several"):
            continue
        if first["score"] < GATE or not alone_at_top(record):
            continue
        line = f"{first['expression']} {first['similarity']} {record['id']}"
        seen.setdefault(record["sha256"], (first["similarity"], line))
    return {
        str(value): sorted(
            line for similarity, line in seen.values() if similarity >= value
        )
        for value in TRIAL_VALUES
    }


def under_gate_trial(files: Iterable[Record]) -> dict[str, list[str]]:
    """D8b tried at each value: the files whose first row is under the
    gate and whose ``similarity`` is at or over the value (a near miss
    that would name its nearest id); those under it would match
    nothing. One line a distinct file."""
    seen: dict[str, tuple[float, str]] = {}
    for record in files:
        first = (record["rows"] or [None])[0]
        if (
            first is None
            or first["score"] >= GATE
            or record["readings"][""].get("several")
        ):
            continue
        similarity = first.get("similarity")
        if isinstance(similarity, (int, float)):
            line = f"{first['expression']} {similarity} {record['id']}"
            seen.setdefault(record["sha256"], (similarity, line))
    return {
        str(value): sorted(
            line for similarity, line in seen.values() if similarity >= value
        )
        for value in TRIAL_VALUES
    }


def trials(files: Iterable[Record]) -> dict[str, dict[str, list[str]]]:
    """Both trials of *files*, by name."""
    files = list(files)
    return {
        "a whole-file notice, by similarity (D8a)": notice_trial(files),
        "a near miss under the gate, by similarity (D8b)": under_gate_trial(files),
    }
