# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every provenance entry of a finished sweep, compared between its trees.

The sweep (``__main__.py``) keeps a record only for a content fact (a
digest, a size, a count). This reads every entry of every element of the
SBOMs it saved, whatever the key and whether or not the field has a
value in the SBOM: one :class:`Entry` for each (run, element, form, key),
where a form is where the entry is written: a map of the fields
statement (``fields`` of version 1, ``field`` and ``legacy`` of version
2) or a comment line (``comment``, ``comment/2``). The forms are kept
apart, so an entry that leaves one form and stays in the other is a loss.
A key written more than once (on a line, or in two Annotations of one
element) is one entry for each time, by its index; an Annotation whose
subject is no element of the graph keeps its entries, under that subject.

Usage, after a sweep wrote ``OUT``::

    python scripts/content_sweep/_cs_entries.py OUT
    python scripts/content_sweep/_cs_entries.py OUT --expect-diff

Stdout is one ``CHANGE=<class> RUN= ELEMENT= TYPE= FORM= KEY= INDEX=
BASE= HEAD=`` line for each entry that moved (``entry-lost``, ``entry-changed``
or ``entry-added``; the two texts are JSON, last), nothing when none did.
Counts go to stderr as ``INFO:``, by element type and form.

Exit status: 0 when no entry moved (or ``--expect-diff`` was given), 1
when one did, 2 when ``OUT`` holds no saved run of a tree or the base
side has no entry at all (a comparison of nothing proves nothing).

Nothing but the ``sbom.json`` files below ``OUT/base`` and ``OUT/head``
is opened.

See also: ``_cs_facts.py`` (the content facts), ``_cs_run.py`` (what
saves the files), ``working-docs/implementation/content-facts-sweep.md``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, NamedTuple

import _cs_constants as k
from _cs_facts import usable_sbom

LOST = "entry-lost"
CHANGED = "entry-changed"
ADDED = "entry-added"
#: In report order: the worst first.
CLASSES = (LOST, CHANGED, ADDED)
#: The maps of a fields statement that hold entries, each its own form.
STATEMENT_FORMS = (k.FIELDS_MAP, k.CLAIMS_MAP, k.LEGACY_MAP)
COMMENT_FORM = "comment"
#: What a provenance line starts with before its version (``/2``) and ": ".
_LINE_NAME = "Metadata provenance"
#: What parts the entries of a provenance line, and a key from its text.
_ENTRY_SEPARATOR = "; "
_KEY_SEPARATOR = ": "
#: The type shown for a subject that is no element of the graph.
NO_ELEMENT = "-"
SIDES = ("base", "head")
SBOM_NAME = "sbom.json"


class Entry(NamedTuple):
    """One provenance entry: the *run* and *element* (its ``spdxId``) it
    is on, the element's *type*, the *form* it is written in, its *key*,
    its *index* among the entries of that key, form and element (0 unless
    the key is written more than once) and its *text* (an entry of a
    statement as canonical JSON)."""

    run: str
    element: str
    type: str
    form: str
    key: str
    index: int
    text: str

    @property
    def where(self) -> tuple[str, str, str, str, int]:
        """What identifies the entry between two trees."""
        return (self.run, self.element, self.form, self.key, self.index)


class Move(NamedTuple):
    """An entry that moved: its class, the entry (the head's, else the
    base's) and either side's text (``None`` for the side without it)."""

    kind: str
    entry: Entry
    base: str | None
    head: str | None


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _statement(item: dict[str, Any]) -> dict[str, Any]:
    """The fields statement of the Annotation *item*, or ``{}``."""
    try:
        loaded = json.loads(str(item.get("statement")))
    except ValueError:
        return {}
    if not isinstance(loaded, dict) or loaded.get(k.STATEMENT_KIND) != k.FIELDS_KIND:
        return {}
    return loaded


def statement_entries(graph: Iterable[Any]) -> list[tuple[str, str, str, str]]:
    """``(subject, form, key, text)`` for every entry of every fields
    Annotation of *graph*, in the order written: an entry of each
    Annotation of a subject, a repeated key too."""
    found: list[tuple[str, str, str, str]] = []
    for item in graph:
        if not isinstance(item, dict) or item.get("type") != "Annotation":
            continue
        statement = _statement(item)
        for form in STATEMENT_FORMS:
            entries = statement.get(form)
            if isinstance(entries, dict):
                for key, entry in entries.items():
                    subject = str(item.get("subject"))
                    found.append((subject, form, str(key), _canonical(entry)))
    return found


def comment_line_entries(comment: Any) -> list[tuple[str, str, str]]:
    """``(form, key, text)`` for each entry of each provenance line of an
    element's *comment*, in the order written (a repeated key too):
    ``comment`` for the first form of the line, ``comment/2`` for the claim
    line. A line is read as Pitloom writes it: entries apart by ``"; "``,
    the key up to the first ``": "`` (a ``;`` or a ``:`` of a key is
    written as an escape, so any other character of a key is kept); a part
    with no ``": "`` is an entry of that key with no text."""
    found: list[tuple[str, str, str]] = []
    if not isinstance(comment, str):
        return found
    # A line ends at a line feed only, as for Pitloom's own reader: any
    # other line boundary of ``str.splitlines`` may be in an entry's text.
    for line in comment.split("\n"):
        prefix = k.COMMENT_PREFIX.match(line)
        if prefix is None:
            continue
        form = COMMENT_FORM + prefix.group(0)[len(_LINE_NAME) : -2]
        for part in line[prefix.end() :].split(_ENTRY_SEPARATOR):
            key, _, text = part.partition(_KEY_SEPARATOR)
            found.append((form, key, text))
    return found


def entries_of(run: str, sbom: Any) -> list[Entry]:
    """Every provenance entry of the loaded SBOM *sbom*, for run *run*,
    sorted. Anything that is not a JSON-LD graph of objects has none. An
    entry of a fields Annotation whose subject is no element of the graph
    is kept, under that subject and the type :data:`NO_ELEMENT`."""
    if not isinstance(sbom, dict) or not isinstance(sbom.get("@graph"), list):
        return []
    graph: list[Any] = sbom["@graph"]
    types: dict[str, str] = {}
    found: list[tuple[str, str, str, str]] = []
    for element in graph:
        if not isinstance(element, dict) or element.get("type") == "Annotation":
            continue
        if not isinstance(element.get("spdxId"), str):
            continue
        types[element["spdxId"]] = str(element.get("type"))
        for form, key, text in comment_line_entries(element.get("comment")):
            found.append((element["spdxId"], form, key, text))
    found.extend(statement_entries(graph))
    seen: Counter[tuple[str, str, str]] = Counter()
    entries: list[Entry] = []
    for subject, form, key, text in found:
        kind = types.get(subject, NO_ELEMENT)
        index = seen[(subject, form, key)]
        seen[(subject, form, key)] += 1
        entries.append(Entry(run, subject, kind, form, key, index, text))
    return sorted(entries, key=lambda entry: entry.where)


def compare(base: Iterable[Entry], head: Iterable[Entry]) -> list[Move]:
    """Every entry that moved between *base* and *head*, the worst class
    first (:data:`CLASSES`), then by where it is."""
    left = {entry.where: entry for entry in base}
    right = {entry.where: entry for entry in head}
    moves: list[Move] = []
    for where in sorted(set(left) | set(right)):
        old, new = left.get(where), right.get(where)
        if old is None:
            moves.append(Move(ADDED, right[where], None, right[where].text))
        elif new is None:
            moves.append(Move(LOST, old, old.text, None))
        elif old.text != new.text:
            moves.append(Move(CHANGED, new, old.text, new.text))
    return sorted(moves, key=lambda move: CLASSES.index(move.kind))


def move_line(move: Move) -> str:
    """The stdout line of *move*."""
    entry = move.entry
    return " ".join(
        [
            f"CHANGE={move.kind}",
            f"RUN={entry.run}",
            f"ELEMENT={json.dumps(entry.element)}",
            f"TYPE={entry.type}",
            f"FORM={entry.form}",
            f"KEY={json.dumps(entry.key)}",
            f"INDEX={entry.index}",
            f"BASE={json.dumps(move.base)}",
            f"HEAD={json.dumps(move.head)}",
        ]
    )


def saved_entries(side: Path) -> tuple[int, list[Entry]]:
    """The number of saved runs below *side* (``OUT/base`` or
    ``OUT/head``: ``<case>/<config>/sbom.json``) that hold a usable SBOM,
    and their entries."""
    runs = 0
    entries: list[Entry] = []
    for path in sorted(side.glob(f"*/*/{SBOM_NAME}")):
        sbom = usable_sbom(path.read_bytes())
        if sbom is not None:
            runs += 1
            run = f"{path.parent.parent.name}/{path.parent.name}"
            entries.extend(entries_of(run, sbom))
    return runs, entries


def count_lines(side: str, entries: Iterable[Entry]) -> list[str]:
    """One ``INFO:`` line for each (element type, form) of *entries*."""
    counts = Counter((entry.type, entry.form) for entry in entries)
    return [
        f"INFO: entries: {side}: TYPE={kind} FORM={form} COUNT={count}"
        for (kind, form), count in sorted(counts.items())
    ]


def main(argv: Sequence[str] | None = None) -> int:
    """Compare the entries of the two trees of a finished sweep."""
    parser = argparse.ArgumentParser(prog="_cs_entries.py", description=__doc__)
    parser.add_argument("out", type=Path, help="the OUT folder of a sweep")
    parser.add_argument("--expect-diff", action="store_true")
    args = parser.parse_args(argv)
    found: dict[str, list[Entry]] = {}
    for side in SIDES:
        runs, found[side] = saved_entries(args.out / side)
        if runs == 0:
            sys.stderr.write(f"ERROR: entries: {side}: no saved run with an SBOM\n")
            return k.EXIT_FAILED
        sys.stderr.write(f"INFO: entries: {side}: RUNS={runs}\n")
        for line in count_lines(side, found[side]):
            sys.stderr.write(line + "\n")
    if not found["base"]:
        sys.stderr.write("ERROR: entries: base: no entry to compare\n")
        return k.EXIT_FAILED
    moves = compare(found["base"], found["head"])
    for move in moves:
        sys.stdout.write(move_line(move) + "\n")
    by_class = Counter(move.kind for move in moves)
    for kind in CLASSES:
        sys.stderr.write(f"INFO: entries: {kind}: COUNT={by_class[kind]}\n")
    if moves and not args.expect_diff:
        return k.EXIT_DIFFERENT
    return k.EXIT_SAME


if __name__ == "__main__":
    raise SystemExit(main())
