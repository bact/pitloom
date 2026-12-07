# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""D11 tried on one tree's records: what a wheel's root would gain were
its own licence files read to an id, as a project's are.

Each file is read alone, with nothing stated. The real search passes
the stated licence to the reading, and a stated variant settles a twin
(``stated-twin``): so "its other variant alone" is no conflict under
the real call, and is kept apart from "another".

Two views, neither a reading by Pitloom's wheel route (which reads no
licence file to an id today):

- each built case as a wheel beside the same case as a project, whose
  root the project route does read (:func:`cases_trial`);
- each installed distribution taken as a wheel root: what its Core
  Metadata states beside what each of its licence files reads as alone,
  under four rules for which files speak for it
  (:func:`distributions_trial`).

See also: ``_sweep_trials.py`` (the trials of D8), ``_sweep_counters.py``
(the counters these stand beside).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import PurePosixPath
from typing import Any

from _sweep_corpus import at_dist_top, is_licence_name
from _sweep_counters import from_metadata, pep503, terms, unclaimed

Record = dict[str, Any]

#: Which licence files speak for the root: every file listed in the
#: corpus; those a ``License-File`` field names (what the dependency
#: route reads); those right in ``.dist-info`` or its ``licenses/``
#: (not a bundled part's deeper down); and of those the ones named as a
#: licence file.
FILE_RULES: dict[str, Callable[[Record], bool]] = {
    "every licence file": lambda record: True,
    "the files a License-File field names": lambda record: (
        record.get("listed", -1) >= 0
    ),
    "the files at the top": lambda record: at_dist_top(record["id"]),
    "the files at the top named as a licence": lambda record: (
        at_dist_top(record["id"]) and is_licence_name(PurePosixPath(record["id"]).name)
    ),
}

#: What a distribution's files say beside its metadata, worst first.
OUTCOMES = (
    "states an id, a file reads as another: a conflict",
    "states an id, a file reads as one term of it",
    "states an id, a file reads as its other variant alone",
    "states an id, every id read agrees",
    "states an id, no file gives an id",
    "states no id, the files give one id: gains a licence",
    "states no id, the files give several ids",
    "states no id, no file gives an id",
    "no licence file under this rule",
)


def _state(element: Record) -> str:
    """The licence a root ends with, in one line."""
    parts = [
        f"declared={'+'.join(element['declared']) or '-'}",
        f"concluded={'+'.join(element['concluded']) or '-'}",
        f"conflicts={len(element['conflicts'])}",
    ]
    return " ".join(parts)


def _case_move(wheel: Record, project: Record) -> str:
    if _state(wheel) == _state(project):
        return "the same as the project"
    if not wheel["declared"] and not wheel["concluded"]:
        has = project["declared"] or project["concluded"]
        return "gains a licence" if has else "gains a conflict only"
    if len(project["conflicts"]) > len(wheel["conflicts"]):
        return "gains a conflict"
    if project["concluded"] != wheel["concluded"]:
        return "gains or changes a concluded licence"
    return "differs otherwise"


def cases_trial(records: Iterable[Record]) -> dict[str, list[str]]:
    """Each built case's root as a wheel beside its root as a project
    (``case-wheel:<name>``, ``case-project:<name>``), by what the wheel
    would gain were it read as the project is. One line a case: the
    wheel's state, then the project's. A case built one way only is not
    listed."""
    roots: dict[str, dict[str, Record]] = {}
    for record in records:
        if record["record"] != "element" or not record["root"]:
            continue
        kind, _, name = record["target"].partition(":")
        if kind in ("case-wheel", "case-project"):
            roots.setdefault(name, {})[kind] = record
    out: dict[str, list[str]] = {}
    for name in sorted(roots):
        pair = roots[name]
        if len(pair) == 2:
            wheel, project = pair["case-wheel"], pair["case-project"]
            line = f"{name}: {_state(wheel)} -> {_state(project)}"
            out.setdefault(_case_move(wheel, project), []).append(line)
    return dict(sorted(out.items()))


def _file_outcome(stated: list[str], read: str, twins: list[str]) -> int:
    """The index in :data:`OUTCOMES` of one file's id *read* beside the
    expressions *stated*."""
    if any(read.casefold() == s.casefold() for s in stated):
        return 3
    if any(s in twins for s in stated):
        return 2
    if any(terms(read) <= terms(s) for s in stated):
        return 1
    return 0


def _outcome(stated: list[str], files: list[Record]) -> int:
    """The index in :data:`OUTCOMES` of a distribution that states
    *stated* and has the licence files *files*."""
    if not files:
        return 8
    read = [
        (str(f["readings"][""]["expression"]), f)
        for f in files
        if f["readings"][""].get("expression")
    ]
    if not stated:
        ids = {expression.casefold() for expression, _ in read}
        return 7 if not ids else 5 if len(ids) == 1 else 6
    if not read:
        return 4
    return min(
        _file_outcome(
            stated, expression, [str(t) for t in f["rows"][0].get("same_text") or []]
        )
        for expression, f in read
    )


def _under(shown: str) -> str:
    """The path of a licence file under its ``.dist-info`` (and its
    ``licenses/``), as a line shows it."""
    under = shown.partition(".dist-info/")[2] or shown
    return under.removeprefix("licenses/")


def _reading(record: Record) -> str:
    reading = record["readings"][""]
    for key in ("expression", "notice", "several"):
        if reading.get(key):
            value = reading[key]
            shown = "+".join(value) if isinstance(value, list) else value
            return shown if key == "expression" else f"{key}:{shown}"
    return "none"


def distributions_trial(
    records: Iterable[Record], rule: str, target: str = "env:installed"
) -> dict[str, list[str]]:
    """Each distribution of *target* taken as a wheel root, under the
    file rule *rule* (:data:`FILE_RULES`): what its Core Metadata states
    itself (an SPDX expression; not a text, not read from a file: where
    it states none, the dependency route reads the file today) beside
    what each of its licence files reads as alone, by
    :data:`OUTCOMES`. One line a distribution: what is stated, then each
    file's name and reading."""
    records = list(records)
    keep = FILE_RULES[rule]
    files: dict[tuple[str, str], list[Record]] = {}
    for record in records:
        if record["record"] == "file" and record["kind"] == "dist":
            key = (pep503(record["dist"]), record["version"])
            if keep(record):
                files.setdefault(key, []).append(record)
    out: dict[str, list[str]] = {name: [] for name in OUTCOMES}
    silent = unclaimed(records)
    for element in records:
        if element["record"] != "element" or element["target"] != target:
            continue
        name = element["id"].split(" :: ", 1)[1].split(" ")
        if len(name) != 3 or element["root"]:
            continue
        stated = from_metadata(element, silent)
        own = files.get((pep503(name[1]), name[2]), [])
        shown = " ".join(
            f"{_under(f['id'])}={_reading(f)}"
            for f in sorted(own, key=lambda f: f["id"])
        )
        line = f"{name[1]} {name[2]}: stated={'+'.join(stated) or '-'} {shown}"
        out[OUTCOMES[_outcome(stated, own)]].append(line.rstrip())
    return {name: sorted(lines) for name, lines in out.items()}


def wheel_trials(records: Iterable[Record]) -> dict[str, dict[str, list[str]]]:
    """Every trial of D11 on *records*, by name."""
    records = list(records)
    return {
        "a wheel root read as its project is (D11)": cases_trial(records),
        **{
            f"an installed distribution as a wheel root, {rule} (D11)": (
                distributions_trial(records, rule)
            )
            for rule in FILE_RULES
        },
    }
