# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line proposed for each licence file read (D11), counted on one
tree's records: how many lines a run would write.

The plan proposes one ``INFO:`` line for each licence file read for the
root, and for a dependency the same line only with ``-v``. Nothing is
written here; the trial counts what would be: a line a file for each
root, and for the installed environment's dependencies under three
rules for which files are read.

See also: ``_sweep_search.py`` (the order of a root's files and what
each gives), ``_sweep_wheels.py`` (D11, each file read alone).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from _sweep_counters import from_metadata, pep503
from _sweep_search import PASSED_OVER, file_name, outcome, roots

Record = dict[str, Any]

#: Which licence files of a dependency are read, so a line each: all of
#: them; up to the file that ends today's search (the first id, or a
#: file of several texts); and that only where the metadata states no
#: id itself, which is when the dependency route reads them today.
DEPENDENCY_RULES = (
    "every licence file",
    "up to the end of the search",
    "up to the end of the search, where the metadata states no id",
)


def _kind(given: str) -> str:
    """*given* (``_sweep_search.outcome``) as a kind of line: an id is
    ``an id``."""
    return given if given in (*PASSED_OVER, "several texts") else "an id"


def _searched(gives: list[str]) -> int:
    """How many of the outcomes *gives* today's search reads: up to and
    with the first id or file of several texts."""
    for count, given in enumerate(gives, start=1):
        if _kind(given) in ("an id", "several texts"):
            return count
    return len(gives)


def _silent(records: list[Record], target: str) -> set[tuple[str, str]]:
    """The dependencies of *target* whose metadata states no id itself,
    by PEP 503 name and version."""
    found = set()
    for element in records:
        if element["record"] != "element" or element["target"] != target:
            continue
        name = element["id"].split(" :: ", 1)[1].split(" ")
        if len(name) == 3 and not element["root"] and not from_metadata(element):
            found.add((pep503(name[1]), name[2]))
    return found


def root_lines(records: Iterable[Record]) -> dict[str, list[str]]:
    """The targets but the environment, by how many licence files their
    root has: a line each under the proposal. One line a target, with
    the ``INFO:`` and ``WARNING:`` lines it writes today."""
    out: dict[str, list[str]] = {}
    for record in records:
        if record["record"] != "target" or record["kind"] == "env":
            continue
        today = sum(line.startswith(("INFO:", "WARNING:")) for line in record["stderr"])
        files = len(record["licence_files"])
        out.setdefault(f"a root with {files} licence file(s)", []).append(
            f"{record['id']}: today={today}"
        )
    return {key: sorted(out[key]) for key in sorted(out)}


def dependency_lines(
    records: Iterable[Record], target: str = "env:installed"
) -> dict[str, list[str]]:
    """The lines ``-v`` would add for the dependencies of *target*,
    under each of :data:`DEPENDENCY_RULES`, and under the first rule by
    what the file gives. One line a file: its distribution, its name
    and what it gives alone."""
    records = list(records)
    silent = _silent(records, target)
    out: dict[str, list[str]] = {rule: [] for rule in DEPENDENCY_RULES}
    kinds: dict[str, list[str]] = {}
    dists = (r for r in records if r["record"] == "file" and r["kind"] == "dist")
    for root, files in roots(dists).items():
        gives = [outcome(record) for record in files]
        lines = [
            f"{root}: {file_name(r)}={g}" for r, g in zip(files, gives, strict=True)
        ]
        key = (pep503(files[0]["dist"]), files[0]["version"])
        searched = lines[: _searched(gives)]
        out[DEPENDENCY_RULES[0]].extend(lines)
        out[DEPENDENCY_RULES[1]].extend(searched)
        out[DEPENDENCY_RULES[2]].extend(searched if key in silent else [])
        for line, given in zip(lines, gives, strict=True):
            kinds.setdefault(f"every licence file, gives: {_kind(given)}", []).append(
                line
            )
    return {**out, **{key: kinds[key] for key in sorted(kinds)}}


def line_trials(records: Iterable[Record]) -> dict[str, dict[str, list[str]]]:
    """Both counts of the proposed line, by name."""
    records = list(records)
    return {
        "the line for each licence file read: roots (D11)": root_lines(records),
        "the line for each licence file read: dependencies with -v (D11)": (
            dependency_lines(records)
        ),
    }
