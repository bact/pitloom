# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The search for the next licence file, tried on one tree's file
records: which outcome of a file ends it (open decision 6 of the
asserter page).

Pitloom reads a root's licence files in order and takes the first id; a
file of one line that looks like an id or an expression is taken as
stated, a file of several texts ends the search with none, and every
other file that gives no id is passed over. The trial puts each root's
files in that order, each with what it reads as alone, and lists the
roots where the rule decides: an id found after a file of each kind
(lost, were that kind to end the search), an id behind a file of
several texts (lost today), and the roots whose files give more than
one id.

A root and its order (:func:`roots`):

- an installed distribution: the files its ``License-File`` fields
  name and no other, in the order of the fields; with no field, the files right in
  its ``.dist-info`` that the project route's names pick, in that
  order (Pitloom's ``dist_license_files``);
- the root of an sdist, or a fixture folder: the files the project
  route reads by name, in its order of names.

Not modelled: ``CITATION.cff`` and ``codemeta.json``, which the project
route reads before any licence file. The real search passes the stated
licence to each reading: this trial reads each file with nothing
stated, and ``_sweep_stated.py`` runs the same search with the stated
one (``own``). Tests compare :func:`states_an_id`, the order and the
search with Pitloom's own.

See also: ``_sweep_stated.py`` (the search with the stated licence),
``_sweep_wheels.py`` (D11, each file read alone), ``_sweep_trials.py``
(the trials of D8).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import PurePosixPath
from typing import Any

from _sweep_corpus import PROJECT_STEMS, PROJECT_SUFFIXES, on_project_route
from _sweep_trials import GATE, MIN_CHARS, NEAR_MISS, alone_at_top

Record = dict[str, Any]

#: What a file read alone gives that is no id, as the trial names it.
#: ``several texts`` ends the search today; the others are passed over.
PASSED_OVER = (
    "a notice",
    "a tie",
    "a near miss",
    "under the gate",
    "no row",
    "short",
    "nothing",
)
_NAMES: list[str] = [
    (stem + suffix).casefold() for stem in PROJECT_STEMS for suffix in PROJECT_SUFFIXES
]
# Copies of Pitloom's two tests for a one-line statement
# (``pitloom.extract._license_detect``).
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-+]*$")
_OPERATOR = re.compile(r"\s+(OR|AND|WITH)\s+", re.IGNORECASE)


def states_an_id(line: str | None) -> bool:
    """Whether Pitloom takes the one-line file *line*
    (``_sweep_files.one_line``) as a stated id or expression, with no
    text reading: one word of an id's characters under
    :data:`MIN_CHARS`, or any line with ``OR``, ``AND`` or ``WITH``
    between spaces."""
    if not line:
        return False
    bare = len(line) < MIN_CHARS and _ID.match(line) is not None
    return bare or _OPERATOR.search(line) is not None


def file_reading(record: Record, own: bool = False) -> Record:
    """The reading of *record* with nothing stated; with *own*, the one
    with its distribution's stated licence (``own``), where it has one."""
    if own and record.get("own"):
        return dict(record["own"]["reading"])
    return dict(record["readings"][""])


def outcome(record: Record, own: bool = False) -> str:
    """What the file of *record* gives, read alone with nothing stated
    (with *own*: with its distribution's stated licence, where it has
    one): its id (stated in one line, or read from its text),
    ``several texts`` or one of :data:`PASSED_OVER`."""
    reading = file_reading(record, own)
    if states_an_id(record.get("line")):
        return str(record["line"])
    if reading.get("expression"):
        return str(reading["expression"])
    if reading.get("several"):
        return "several texts"
    if record["chars"] < MIN_CHARS:
        return "short"
    return "a notice" if reading.get("notice") else _no_id(record)


def _no_id(record: Record) -> str:
    """Which of :data:`PASSED_OVER` a file with no reading is, by
    LicenseID's rows."""
    if not record["rows"]:
        return "no row"
    first = record["rows"][0]
    if first["score"] >= GATE:
        return "nothing" if alone_at_top(record) else "a tie"
    similarity = first.get("similarity")
    near = isinstance(similarity, (int, float)) and similarity >= NEAR_MISS
    return "a near miss" if near else "under the gate"


def place(name: str) -> int | None:
    """The place of the file name *name* in the project route's order
    of names; ``None`` for a name it does not read."""
    folded = name.casefold()
    return _NAMES.index(folded) if folded in _NAMES else None


def dist_route(files: list[Record]) -> list[Record]:
    """Of one installed distribution's file records *files*, those the
    dependency route reads, in its order."""
    if any(f.get("listed", -1) != -1 for f in files):
        listed = [f for f in files if f["listed"] >= 0]
        return sorted(listed, key=lambda f: (f["listed"], f["id"]))
    placed = []
    for record in files:
        under = PurePosixPath(str(record["id"]).partition(".dist-info/")[2])
        at = place(under.name) if len(under.parts) == 1 else None
        if at is not None:
            placed.append((at, str(record["id"]), record))
    return [record for _, _, record in sorted(placed, key=lambda item: item[:2])]


def roots(files: Iterable[Record]) -> dict[str, list[Record]]:
    """The file records of *files* by root, each root's in the order
    its search reads them; a file no search reads is left out."""
    dists: dict[str, list[Record]] = {}
    found: dict[str, list[tuple[int, Record]]] = {}
    for record in files:
        shown = str(record["id"])
        if record["kind"] == "dist":
            dists.setdefault(f"{record['dist']} {record['version']}", []).append(record)
        elif record["kind"] != "probe" and on_project_route(shown, record["kind"]):
            path = PurePosixPath(shown.rpartition("!")[2])
            folder = shown.rpartition("!")[0] or str(PurePosixPath(shown).parent)
            found.setdefault(folder, []).append((place(path.name) or 0, record))
    out = {
        root: [record for _, record in sorted(placed, key=lambda item: item[0])]
        for root, placed in found.items()
    }
    out.update({root: dist_route(records) for root, records in dists.items()})
    return {root: out[root] for root in sorted(out) if out[root]}


def file_name(record: Record) -> str:
    """The file of *record* as a line shows it: its path under its
    ``.dist-info`` (and ``licenses/``), else its name."""
    shown = str(record["id"])
    under = shown.partition(".dist-info/")[2].removeprefix("licenses/")
    return under or PurePosixPath(shown.rpartition("!")[2]).name


def today(gives: list[str]) -> tuple[str, list[str]]:
    """What today's search ends with over the outcomes *gives* (the
    first id, ``-`` at a file of several texts or at the end) and the
    outcomes it passed over before."""
    before: list[str] = []
    for given in gives:
        if given == "several texts":
            break
        if given not in PASSED_OVER:
            return given, before
        before.append(given)
    return "-", before


def search_trial(files: Iterable[Record]) -> dict[str, list[str]]:
    """The roots with two licence files or more, by where the rule of
    the search decides. One line a root: each file's name and what it
    gives alone, in order, then the id today's search ends with (``-``
    for none)."""
    out: dict[str, list[str]] = {"two files or more": []}
    out.update({f"an id is found after: {kind}": [] for kind in PASSED_OVER})
    out["an id stands behind a file of several texts"] = []
    out["the files give more than one id"] = []
    for root, records in roots(files).items():
        if len(records) < 2:
            continue
        gives = [outcome(record) for record in records]
        ids = [g for g in gives if g != "several texts" and g not in PASSED_OVER]
        ends, before = today(gives)
        shown = " ".join(
            f"{file_name(r)}={g}" for r, g in zip(records, gives, strict=True)
        )
        line = f"{root}: {shown} -> {ends}"
        out["two files or more"].append(line)
        if ends != "-":
            for kind in dict.fromkeys(before):
                out[f"an id is found after: {kind}"].append(line)
        elif "several texts" in gives and ids:
            out["an id stands behind a file of several texts"].append(line)
        if len({i.casefold() for i in ids}) > 1:
            out["the files give more than one id"].append(line)
    return out
