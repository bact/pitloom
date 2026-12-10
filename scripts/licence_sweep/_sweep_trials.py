# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Thresholds tried on one tree's file records: which files a value of
``similarity`` would move, for the rules of D8 that read it.

Nothing here decides anything: a trial lists, for each value, the files
at or over it, so a value can be proposed with the cases it moves. The
three constants are copies of Pitloom's (a test compares each with its
source in ``src/pitloom/extract/``).

See also: ``_sweep_counters.py`` (the counters these stand beside).
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import PurePosixPath
from typing import Any

from _sweep_corpus import is_licence_name, on_project_route

Record = dict[str, Any]

#: Pitloom's gate on the first row's ``score`` (the default
#: ``threshold`` of its ``read_license_text``).
GATE = 0.85
#: LicenseID's bound: under it the input is a fragment of the text
#: (Pitloom's ``_FRAGMENT_COVERAGE``).
FRAGMENT = 0.8
#: Under this many characters Pitloom reads no licence text (its
#: ``_MIN_LICENSE_TEXT_LENGTH``).
MIN_CHARS = 100
#: Rule X: a notice covers less than this much of its licence's text.
NOTICE_COVERAGE = 0.2
#: D8b as accepted: from here a first row under the gate is a near miss.
NEAR_MISS = 0.8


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


def tied_with(rows: list[dict[str, Any]]) -> list[str]:
    """The ids of another text that share the first row's score, sorted;
    ``[]`` when the first row is alone at the top."""
    if not rows:
        return []
    twins = {rows[0]["expression"], *(rows[0].get("same_text") or [])}
    top = [r for r in rows if r["score"] == rows[0]["score"]]
    return sorted(r["expression"] for r in top[1:] if r["expression"] not in twins)


def alone_at_top(record: Record) -> bool:
    """Whether every row at the top score has the first row's text."""
    return not tied_with(record["rows"])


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


#: The values of ``similarity`` rule X is tried at.
STRIP_VALUES = (0.9, 0.93, 0.95, 0.97, 0.98, 0.99, 1.0)


#: The ways rule X is tried with a tie at the top: no id; the row with
#: the lowest ``coverage``; the row whose licence the text names.
TIE_RULES = ("alone", "lowest coverage", "named in the text")


def pick_at_top(rows: list[dict[str, Any]], tie: str) -> dict[str, Any] | None:
    """The row of *rows* that the tie rule *tie* (:data:`TIE_RULES`)
    takes among the texts sharing the top score (a twin of an earlier
    row is the same text); ``None`` where the rule cannot tell them
    apart. Never by the order of *rows*."""
    texts: list[dict[str, Any]] = []
    for row in top_rows({"rows": rows}):
        if not any(
            row["expression"] in (kept.get("same_text") or []) for kept in texts
        ):
            texts.append(row)
    if len(texts) > 1 and tie == "lowest coverage":
        lowest = min(row["coverage"] for row in texts)
        texts = [row for row in texts if row["coverage"] == lowest]
    elif len(texts) > 1 and tie == "named in the text":
        texts = [row for row in texts if row.get("named")]
    return texts[0] if len(texts) == 1 else None


def strip_trial(files: Iterable[Record], tie: str) -> dict[str, list[str]]:
    """Rule X of D8a tried at each value: the files whose text, without
    its copyright notice lines, is a fragment at the top, at or over
    the gate, with ``coverage`` under :data:`NOTICE_COVERAGE` and a
    ``similarity`` at or over the value; a tie at the top is broken by
    the rule *tie* (:func:`pick_at_top`). One line a distinct file: the
    id taken, the ``similarity`` after and before the strip, the
    ``coverage``, the lines taken out and the ids tied at the top."""
    seen: dict[str, tuple[float, str]] = {}
    for record in files:
        strip = record.get("strip")
        if not strip or not strip["rows"] or record["readings"][""].get("several"):
            continue
        first = pick_at_top(strip["rows"], tie)
        tied = tied_with(strip["rows"])
        if first is None or not is_fragment(first) or first["score"] < GATE:
            continue
        if first["coverage"] >= NOTICE_COVERAGE:
            continue
        line = (
            f"{first['expression']} {first['similarity']}"
            f" before={record['rows'][0]['similarity']}"
            f" coverage={first['coverage']} removed={strip['removed']}"
            f" tied={'+'.join(tied) or '-'} {record['id']}"
        )
        seen.setdefault(record["sha256"], (first["similarity"], line))
    return {
        str(value): sorted(
            line for similarity, line in seen.values() if similarity >= value
        )
        for value in STRIP_VALUES
    }


def matches_nothing(record: Record) -> bool:
    """Whether a file "matches nothing" by D8b as accepted: long enough
    to be a text, not several texts, and no row from LicenseID or a
    first row under the gate whose ``similarity`` is under
    :data:`NEAR_MISS`."""
    if record["chars"] < MIN_CHARS or record["readings"][""].get("several"):
        return False
    if not record["rows"]:
        return True
    first = record["rows"][0]
    similarity = first.get("similarity")
    return first["score"] < GATE and (
        not isinstance(similarity, (int, float)) or similarity < NEAR_MISS
    )


def nothing_by_route(files: Iterable[Record]) -> dict[str, list[str]]:
    """The real files that match nothing (:func:`matches_nothing`), by
    the route Pitloom would read them on: the project route reads a file
    by its name at a root; the dependency route reads every
    ``License-File``. One line a file (not a distinct one): its nearest
    id and ``similarity``, or ``-`` with no row."""
    routes: dict[str, list[str]] = {
        "read on the project route (by its name)": [],
        "read on the dependency route only (a License-File)": [],
    }
    for record in files:
        if record["kind"] == "probe" or not matches_nothing(record):
            continue
        first = (record["rows"] or [{}])[0]
        line = (
            f"{first.get('expression', '-')} {first.get('similarity', '-')}"
            f" {record['sha256'][:12]} {record['id']}"
        )
        project = on_project_route(record["id"], record["kind"])
        routes[list(routes)[0 if project else 1]].append(line)
    return {route: sorted(lines) for route, lines in routes.items()}


#: The second conditions tried for "matches nothing": each a way to say
#: "this is a licence text all the same". The first three read the
#: text, the last two the file's name (a probe has none).
SECOND_CONDITIONS = (
    "LicenseID gives a row",
    "holds a licence word",
    "holds two licence words",
    "named as a licence file, at any depth",
    "read on the project route (by its name)",
)


def _second(record: Record) -> dict[str, bool]:
    """Which of :data:`SECOND_CONDITIONS` *record* meets; a probe is
    left out of the two that read a name."""
    words = record.get("words") or []
    met = {
        SECOND_CONDITIONS[0]: bool(record["rows"]),
        SECOND_CONDITIONS[1]: len(words) >= 1,
        SECOND_CONDITIONS[2]: len(words) >= 2,
    }
    if record["kind"] != "probe":
        name = PurePosixPath(record["id"].rpartition("!")[2]).name
        met[SECOND_CONDITIONS[3]] = is_licence_name(name)
        met[SECOND_CONDITIONS[4]] = on_project_route(record["id"], record["kind"])
    return met


def second_condition(files: Iterable[Record]) -> dict[str, list[str]]:
    """The files that match nothing (:func:`matches_nothing`), probes
    too, under each second condition: those that meet it, and under
    ``not: ...`` those that do not. One line a distinct file under the
    three conditions that read the text, one line a path under the two
    that read the name (the same bytes can stand at a root and deep in
    another tree): how many rows LicenseID gives, the licence words it
    holds (``_sweep_files.LICENCE_WORDS``) and the path, in the order
    of the paths. The last key is the
    other side of the words: the files long enough to be a text that
    LicenseID reads at the gate and that hold no licence word."""
    out: dict[str, dict[str, str]] = {
        key: {} for name in SECOND_CONDITIONS for key in (name, f"not: {name}")
    }
    wordless: dict[str, str] = {}
    for record in files:
        words = record.get("words") or []
        if matches_nothing(record):
            line = (
                f"rows={record['row_count']} words={'+'.join(words) or '-'}"
                f" {record['id']}"
            )
            for name, met in _second(record).items():
                by_path = name in SECOND_CONDITIONS[3:]
                key = record["id"] if by_path else record["sha256"]
                out[name if met else f"not: {name}"].setdefault(key, line)
        elif (
            record["chars"] >= MIN_CHARS
            and record["rows"]
            and record["rows"][0]["score"] >= GATE
            and not words
        ):
            wordless.setdefault(record["sha256"], record["id"])
    lists = {
        key: sorted(lines.values(), key=lambda line: line.rsplit(" ", 1)[1])
        for key, lines in out.items()
    }
    lists["at the gate, with no licence word"] = sorted(wordless.values())
    return lists


def trials(files: Iterable[Record]) -> dict[str, dict[str, list[str]]]:
    """Every trial of *files*, by name."""
    files = list(files)
    return {
        "a whole-file notice, by similarity (D8a as first proposed)": notice_trial(
            files
        ),
        **{f"rule X, a tie: {tie} (D8a)": strip_trial(files, tie) for tie in TIE_RULES},
        "a near miss under the gate, by similarity (D8b)": under_gate_trial(files),
        "matches nothing, by route (D8b)": nothing_by_route(files),
        "matches nothing, a second condition (D8b)": second_condition(files),
    }
