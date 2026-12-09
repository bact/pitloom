# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Everything that moved between the trees of a finished sweep, value or
entry, each element in a named class of the change "the type of a model,
only when observed" (wiring step 3, PR 3.5) or ``UNEXPLAINED``.

The moves of one element of one run are read together: its property
values (``_cs_type_values.py``) and its provenance entries
(``_cs_entries.py``). An element is in a class only when all of its moves
are what the class says, and nothing else:

- ``type-not-observed``: the ``ai_typeOfModel`` of a model is removed, and
  it was a constant of the format, not a value read: ``neural network`` of
  an ONNX file (no entry on either side), or ``numpy array`` of a NumPy
  file, whose entry of today's form (``Field: format type``) is lost with
  it;
- ``type-from-operator``: an ONNX model gains an ``ai_typeOfModel`` of one
  word of the operator table, and a ``type_of_model`` claim in each claim
  form written: ``sbom-tool``, ``derived``, ``code-lookup``, ``measured``,
  at ``/graph/node/<i>/op_type`` of the model file;
- ``UNEXPLAINED``: anything else. A type removed on another format, a type
  changed and not removed, a type added with no claim, an entry lost with
  its value kept, and any move of another property or key are all here.

A model value with no entry is listed too (``NO_ENTRY=``), each side; one
the head has and the base had not is ``UNEXPLAINED``. The values a ruling
leaves to a default of the run record (``software_packageUrl``,
``verifiedUsing``) are counted, not listed.

Usage, after a sweep wrote ``OUT``::

    python scripts/content_sweep/_cs_type_classes.py OUT

Stdout is one ``CLASS=<class> RUN= ELEMENT= MOVES=`` line for each element
with a move, then the ``NO_ENTRY=<side> RUN= ELEMENT= PROPERTY=`` lines;
counts go to stderr as ``INFO:`` (``COUNT``: elements of runs; ``CASES``:
the corpus cases they are in). Exit status: 0 when every move is in a
named class, 1 when one is ``UNEXPLAINED``, 2 when ``OUT`` holds no saved
run of a tree, or the base side has no ``ai_typeOfModel`` at all (a sweep
proves only what it recorded).

See also: ``_cs_entry_classes.py`` (the classes of PR 3.3) and
``working-docs/design/provenance-taxonomy/wiring-step-3/pull-requests.md``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path, PurePosixPath
from typing import NamedTuple
from urllib.parse import unquote, urlsplit

import _cs_constants as k
from _cs_entries import ADDED as ENTRY_ADDED
from _cs_entries import COMMENT_FORM, SIDES, Entry, Move, compare
from _cs_entries import LOST as ENTRY_LOST
from _cs_entry_classes import facets
from _cs_project_rules import UNEXPLAINED
from _cs_type_values import (
    ADDED,
    MODEL_TYPE,
    PURL_PROPERTY,
    REMOVED,
    RUN_RECORD_DEFAULTS,
    TYPE_PROPERTY,
    Value,
    ValueMove,
    compare_values,
    no_entry,
    saved,
)

NOT_OBSERVED = "type-not-observed"
FROM_OPERATOR = "type-from-operator"
#: In report order.
CLASSES = (NOT_OBSERVED, FROM_OPERATOR, UNEXPLAINED)
TYPE_KEY = "type_of_model"
#: The constant each format wrote as a type, by the suffixes of its files.
CONSTANTS = {"neural network": (".onnx",), "numpy array": (".npy", ".npz")}
#: The constant that had an entry, and the ``Field`` text of that entry.
_ENTRY_OF_CONSTANT = {"numpy array": "format type"}
#: The words of the ONNX-ML operator table (``extract/ai_model/onnx.py``).
OPERATOR_WORDS = frozenset({"linear model", "support vector machine", "tree ensemble"})
_ONNX_SUFFIX = ".onnx"
_NODE_OPERATOR = re.compile(r"/graph/node/(?:0|[1-9][0-9]*)/op_type")
#: Today's forms, and the claim forms.
_OLD_FORMS = frozenset({k.LEGACY_MAP, COMMENT_FORM})
_CLAIM_FORMS = frozenset({k.CLAIMS_MAP, COMMENT_FORM + "/2"})
#: The facets of claim O12, as an entry of either claim form holds them.
_O12 = {
    "kind": "artifact-content",
    "asserter": "sbom-tool",
    "method": "derived",
    "technique": "code-lookup",
    "basis": "measured",
}

Group = tuple[str, str]


class Moves(NamedTuple):
    """What moved on one element of one run: its values and its entries."""

    values: list[ValueMove]
    entries: list[Move]


def file_name(purl: str | None) -> str:
    """The file a model's ``pkg:generic`` PURL names (JSON text), ``""``
    when it is none."""
    if purl is None:
        return ""
    loaded = json.loads(purl)
    if not isinstance(loaded, str) or not loaded.startswith("pkg:generic/"):
        return ""
    return unquote(PurePosixPath(urlsplit(loaded).path).name)


def _single(text: str | None) -> str | None:
    """The one string of a JSON list of one string, else ``None``."""
    loaded = json.loads(text) if text is not None else None
    if isinstance(loaded, list) and len(loaded) == 1 and isinstance(loaded[0], str):
        return loaded[0]
    return None


def _constant_entry(move: Move, name: str, field: str) -> bool:
    """Whether *move* is the loss of the entry of today's form of the
    constant type of the file *name*: ``Field`` *field*, nothing more."""
    if move.kind != ENTRY_LOST or move.entry.form not in _OLD_FORMS:
        return False
    found = facets(move.entry.form, str(move.base))
    where = found.get("location", found.get("field"))
    return found.get("source") == name and where == field and len(found) == 2


def _operator_claim(move: Move, name: str) -> bool:
    """Whether *move* adds claim O12 of the model file *name* in a claim
    form: its facets, a location that is a node's ``op_type``, no other."""
    if move.kind != ENTRY_ADDED or move.entry.form not in _CLAIM_FORMS:
        return False
    found = facets(move.entry.form, str(move.head))
    location = str(found.get("location"))
    expected = {**_O12, "source": name, "location": location}
    return found == expected and _NODE_OPERATOR.fullmatch(location) is not None


def _removed_class(
    value: ValueMove, entries: list[Move], name: str, unfed: bool
) -> str:
    """The class of a type removed from the model of the file *name*."""
    constant = _single(value.base)
    suffix = PurePosixPath(name).suffix
    if constant is None or suffix not in CONSTANTS.get(constant, ()):
        return UNEXPLAINED
    field = _ENTRY_OF_CONSTANT.get(constant)
    if field is None:
        return NOT_OBSERVED if unfed and not entries else UNEXPLAINED
    lost = all(_constant_entry(move, name, field) for move in entries)
    return NOT_OBSERVED if entries and lost else UNEXPLAINED


def _added_class(value: ValueMove, entries: list[Move], name: str) -> str:
    """The class of a type added to the model of the file *name*."""
    if _single(value.head) not in OPERATOR_WORDS:
        return UNEXPLAINED
    if PurePosixPath(name).suffix != _ONNX_SUFFIX:
        return UNEXPLAINED
    claimed = all(_operator_claim(move, name) for move in entries)
    return FROM_OPERATOR if entries and claimed else UNEXPLAINED


def classify(moves: Moves, name: str, unfed: bool) -> str:
    """The class of the *moves* of one model element of one run, whose
    file is *name*; *unfed*: its type had no entry on the base side."""
    if len(moves.values) != 1 or moves.values[0].value.name != TYPE_PROPERTY:
        return UNEXPLAINED
    value = moves.values[0]
    if value.value.type != MODEL_TYPE:
        return UNEXPLAINED
    if any(move.entry.key != TYPE_KEY for move in moves.entries):
        return UNEXPLAINED
    if value.kind == REMOVED:
        return _removed_class(value, moves.entries, name, unfed)
    if value.kind == ADDED:
        return _added_class(value, moves.entries, name)
    return UNEXPLAINED


def grouped(values: Iterable[ValueMove], entries: Iterable[Move]) -> dict[Group, Moves]:
    """The moves by (run, element), sorted."""
    groups: dict[Group, Moves] = {}
    for value in values:
        where = (value.value.run, value.value.element)
        groups.setdefault(where, Moves([], [])).values.append(value)
    for entry in entries:
        where = (entry.entry.run, entry.entry.element)
        groups.setdefault(where, Moves([], [])).entries.append(entry)
    return dict(sorted(groups.items()))


def class_line(name: str, group: Group, moves: Moves) -> str:
    """The stdout line of one element with a move."""
    listed = [f"{m.kind}:{m.value.name}" for m in moves.values]
    listed += [f"{m.kind}:{m.entry.form}:{m.entry.key}" for m in moves.entries]
    return (
        f"CLASS={name} RUN={group[0]} ELEMENT={json.dumps(group[1])}"
        f" MOVES={json.dumps(','.join(listed))}"
    )


def listed_no_entry(values: Iterable[Value]) -> list[Value]:
    """*values* (values with no entry) that no ruling leaves to a default
    of the run record."""
    return [value for value in values if value.name not in RUN_RECORD_DEFAULTS]


def _purls(values: Iterable[Value]) -> dict[Group, str]:
    return {
        (value.run, value.element): value.text
        for value in values
        if value.name == PURL_PROPERTY
    }


def _report(counts: dict[str, list[Group]]) -> None:
    for name in CLASSES:
        groups = counts.get(name, [])
        cases = {run.partition("/")[0] for run, _ in groups}
        sys.stderr.write(
            f"INFO: type classes: {name}: COUNT={len(groups)} CASES={len(cases)}\n"
        )


def sweep_classes(out: Path) -> tuple[int, list[str], dict[str, list[Group]]]:
    """The exit status, the stdout lines and the elements of each class of
    the finished sweep in *out*; the status is ``EXIT_FAILED`` when a side
    has no saved run or the base holds no type of model."""
    values: dict[str, list[Value]] = {}
    entries: dict[str, list[Entry]] = {}
    for side in SIDES:
        runs, values[side], entries[side] = saved(out / side)
        if runs == 0:
            sys.stderr.write(f"ERROR: type classes: {side}: no saved run\n")
            return k.EXIT_FAILED, [], {}
    if not any(value.name == TYPE_PROPERTY for value in values["base"]):
        sys.stderr.write(f"ERROR: type classes: base: no {TYPE_PROPERTY} to compare\n")
        return k.EXIT_FAILED, [], {}
    unfed = {side: no_entry(values[side], entries[side]) for side in SIDES}
    base_unfed = {value.where for value in unfed["base"]}
    purls = {**_purls(values["head"]), **_purls(values["base"])}
    lines: list[str] = []
    counts: dict[str, list[Group]] = {}
    groups = grouped(
        compare_values(values["base"], values["head"]),
        compare(entries["base"], entries["head"]),
    )
    for group, moves in groups.items():
        typeless = (*group, TYPE_PROPERTY) in base_unfed
        name = classify(moves, file_name(purls.get(group)), typeless)
        counts.setdefault(name, []).append(group)
        lines.append(class_line(name, group, moves))
    for side in SIDES:
        shown = listed_no_entry(unfed[side])
        sys.stderr.write(
            f"INFO: type classes: no entry: {side}: LISTED={len(shown)}"
            f" RUN_RECORD_DEFAULT={len(unfed[side]) - len(shown)}\n"
        )
        for value in shown:
            new = side == "head" and value.where not in base_unfed
            if new:
                counts.setdefault(UNEXPLAINED, []).append((value.run, value.element))
            lines.append(
                f"NO_ENTRY={side} RUN={value.run} ELEMENT={json.dumps(value.element)}"
                f" PROPERTY={value.name}" + (f" CLASS={UNEXPLAINED}" if new else "")
            )
    status = k.EXIT_DIFFERENT if counts.get(UNEXPLAINED) else k.EXIT_SAME
    return status, lines, counts


def main(argv: Sequence[str] | None = None) -> int:
    """Class every move of the values and entries of a finished sweep."""
    parser = argparse.ArgumentParser(prog="_cs_type_classes.py", description=__doc__)
    parser.add_argument("out", type=Path, help="the OUT folder of a sweep")
    args = parser.parse_args(argv)
    status, lines, counts = sweep_classes(args.out)
    for line in lines:
        sys.stdout.write(line + "\n")
    if status != k.EXIT_FAILED:
        _report(counts)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
