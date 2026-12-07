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
from pathlib import PurePosixPath
from typing import Any

from _sweep_counters import from_metadata, pep503, unclaimed
from _sweep_search import PASSED_OVER, file_name, outcome, place, roots

Record = dict[str, Any]

#: Which licence files of a dependency are read, so a line each: all of
#: the corpus's; of those the dependency route reads, up to the file
#: that ends today's search (the first id, or a file of several
#: texts); and that only where the metadata states no id itself, which
#: is when the dependency route reads them today.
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
    without = unclaimed(records)
    for element in records:
        if element["record"] != "element" or element["target"] != target:
            continue
        name = element["id"].split(" :: ", 1)[1].split(" ")
        if len(name) != 3 or element["root"]:
            continue
        if not from_metadata(element, without):
            found.add((pep503(name[1]), name[2]))
    return found


def root_lines(records: Iterable[Record]) -> dict[str, list[str]]:
    """The targets but the environment, by how many of their root's
    licence-named files the project route's names pick (``LICENSE``,
    ``COPYING``...): the most lines a root would write, a line a file
    read. One line a target: its kind (a wheel's files are not read to
    an id today), its licence-named files, and the ``INFO:`` and
    ``WARNING:`` lines it writes today. The environment target is
    last, under a key of its own."""
    out: dict[str, list[str]] = {}
    for record in records:
        if record["record"] != "target":
            continue
        today = sum(line.startswith(("INFO:", "WARNING:")) for line in record["stderr"])
        named = record["licence_files"]
        read = sum(place(PurePosixPath(name).name) is not None for name in named)
        key = f"a root with {read} file(s) the project route's names pick"
        if record["kind"] == "env":
            key = "the environment target"
        out.setdefault(key, []).append(
            f"{record['id']}: kind={record['kind']} named={len(named)} today={today}"
        )
    return {key: sorted(out[key]) for key in sorted(out)}


def dependency_lines(
    records: Iterable[Record], target: str = "env:installed"
) -> dict[str, list[str]]:
    """The lines ``-v`` would add for the dependencies of *target*,
    under each of :data:`DEPENDENCY_RULES`, and under the first rule by
    what the file gives. One line a file: its distribution, its name
    and what it gives alone. The search reads the files the dependency
    route reads, in its order (``_sweep_search.roots``)."""
    records = list(records)
    silent = _silent(records, target)
    out: dict[str, list[str]] = {rule: [] for rule in DEPENDENCY_RULES}
    kinds: dict[str, list[str]] = {}
    dists = [r for r in records if r["record"] == "file" and r["kind"] == "dist"]
    for record in sorted(dists, key=lambda r: r["id"]):
        given = outcome(record)
        line = f"{record['dist']} {record['version']}: {file_name(record)}={given}"
        out[DEPENDENCY_RULES[0]].append(line)
        kinds.setdefault(f"every licence file, gives: {_kind(given)}", []).append(line)
    for root, files in roots(dists).items():
        gives = [outcome(record) for record in files]
        lines = [
            f"{root}: {file_name(r)}={g}" for r, g in zip(files, gives, strict=True)
        ]
        searched = lines[: _searched(gives)]
        key = (pep503(files[0]["dist"]), files[0]["version"])
        out[DEPENDENCY_RULES[1]].extend(searched)
        out[DEPENDENCY_RULES[2]].extend(searched if key in silent else [])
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
