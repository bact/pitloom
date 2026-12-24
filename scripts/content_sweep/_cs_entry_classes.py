# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entries that moved between the trees of a finished sweep, each in a
named class of the output change of the AI model readers (wiring step 3)
or ``UNEXPLAINED``. The class names shared with the project-metadata
sweep are its own (``_cs_project_rules.py``): one vocabulary of classes.

``_cs_entries.py`` lists each entry that moved, form by form. This puts
the moves of one key of one element of one run together, the head's key
in its older spelling (``property.*`` read as ``properties.*``, counted as
``renamed-singular``), and names what they are:

- ``claim-form``: the entry left today's form (``legacy``, the
  ``Metadata provenance:`` line) for the claim form (``field``, the ``/2``
  line), its source the same file;
- ``claim-form-contained``: the same, the claim naming the file by its
  path inside what holds it and that as its ``Container`` (a wheel's file,
  a repository's), today's entry by the file's own name;
- ``claim-form-stem-name``: the name made from the file's name, today
  ``Source: Pitloom generator``, now a ``file-name-stem`` claim of the file;
- ``archive-container-canonical``: a claim already written as one whose
  source is now named by its path inside what holds it, with that as its
  ``Container``, nothing else changed;
- ``dropped-by-ruling``: an entry of a field the SBOM does not hold
  (``format_version``, ``framework``, ``framework_version``), gone with no
  claim (owner's ruling, question Q3 of wiring step 3);
- ``UNEXPLAINED``: anything else, a loss above all.

Each value of an element that changed without being an entry is classed
too (``_cs_value_classes.py``: ``io-keys-singular``,
``metadata-keys-singular``, ``metadata-record-3``), one stdout line each.

What a class proves: no loss the rulings do not name, and the same source
(or the same file inside its container). It reads no other facet: the
asserter, method, technique and location of each claim are held by the
literal per-format tests (``tests/extract/ai_model/test_model_reader_claims*.py``).

Usage, after a sweep wrote ``OUT``::

    python scripts/content_sweep/_cs_entry_classes.py OUT

Stdout is one ``CLASS=<class> RUN= ELEMENT= KEY= FORMS=`` line for each key
that moved; counts go to stderr as ``INFO:``. Exit status: 0 when every
move is in a named class, 1 when one is ``UNEXPLAINED``, 2 as
``_cs_entries.py``.

See also: ``_cs_entries.py`` (the moves) and
``working-docs/design/provenance-taxonomy/wiring-step-3/output-change.md``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path, PurePosixPath
from typing import Any

import _cs_constants as k
from _cs_entries import (
    ADDED,
    CHANGED,
    COMMENT_FORM,
    LOST,
    SIDES,
    Entry,
    Move,
    compare,
    saved_entries,
)
from _cs_project_rules import CLAIM_FORM, CONTAINER, DROPPED, UNEXPLAINED
from _cs_segments import segments
from _cs_value_classes import CLASSES as VALUE_CLASSES
from _cs_value_classes import value_classes

CLAIM_FORM_CONTAINED = "claim-form-contained"
CLAIM_FORM_STEM_NAME = "claim-form-stem-name"
CONTAINER_NAMED = CONTAINER
DROPPED_RULED = DROPPED
#: Not a class of a move: a key written in its singular spelling, counted
#: apart (each such key's moves are classed under its older spelling).
RENAMED_SINGULAR = "renamed-singular"
#: The keys renamed singular, and their older spelling.
OLDER_KEYS = {
    "author": "originators",
    "input": "inputs",
    "output": "outputs",
    "dataset": "datasets",
    "file_contributor": "file_contributors",
}
#: The prefixes renamed singular, and their older spelling.
OLDER_PREFIXES = {"property.": "properties.", "hyperparameter.": "hyperparameters."}
#: Pitloom's own property names renamed (owner, 2026-12-09 and 2026-12-24),
#: the sub-key after ``property.``, and their older spelling.
OLDER_PROPERTIES = {
    "label": "labels",
    "archive_content": "archive_contents",
    "attribute_count": "num_attributes",
    "feature_count": "num_features",
    "function": "functions",
    "loss_name": "lossName",
    "state": "states",
    "training_input": "training_inputs",
    "type_member": "type_members",
    "undeclared_field": "undeclared_fields",
}
#: In report order.
CLASSES = (
    CLAIM_FORM,
    CLAIM_FORM_CONTAINED,
    CLAIM_FORM_STEM_NAME,
    CONTAINER_NAMED,
    DROPPED_RULED,
    UNEXPLAINED,
)
#: The fields whose entries go with no claim (question Q3, ruled).
DROPPED_FIELDS = frozenset({"format_version", "framework", "framework_version"})
#: Today's forms and, for each, the claim form that takes its entries.
CLAIM_FORM_OF = {k.LEGACY_MAP: k.CLAIMS_MAP, COMMENT_FORM: COMMENT_FORM + "/2"}
#: The source today's form names a name made from the file's name by.
_GENERATOR = "Pitloom generator"
_STEM_TECHNIQUE = "file-name-stem"
_SOURCE_KEYS = ("source", "container")

Group = tuple[str, str, str]


def facets(form: str, text: str) -> dict[str, Any]:
    """The keys of an entry *text* written in *form*, lower-case: a
    statement's record as it is, a line's segments ``Key: value`` apart by
    ``" | "``, each value read back (a segment with no ``": "`` is kept
    whole under ``""``)."""
    if not form.startswith(COMMENT_FORM):
        loaded = json.loads(text)
        return loaded if isinstance(loaded, dict) else {"": loaded}
    found: dict[str, Any] = {}
    for key, sep, value in segments(text):
        found[key.lower() if sep else ""] = value if sep else key
    return found


def _named(before: dict[str, Any], after: dict[str, Any]) -> bool:
    """Whether *after* names the source of *before* by its path inside what
    holds it, with that as its ``Container``, and differs in nothing else."""
    rest = [
        {k: v for k, v in f.items() if k not in _SOURCE_KEYS} for f in (before, after)
    ]
    if rest[0] != rest[1] or "container" not in after:
        return False
    return PurePosixPath(str(after.get("source"))).name == before.get("source")


def _moved_class(lost: Move, added: Move) -> str:
    """The class of today's entry *lost* that the claim *added* takes the
    place of."""
    before = facets(lost.entry.form, str(lost.base))
    after = facets(added.entry.form, str(added.head))
    if before.get("source") == after.get("source") and "container" not in after:
        return CLAIM_FORM
    if before.get("source") == _GENERATOR:
        stem = after.get("technique") == _STEM_TECHNIQUE
        return CLAIM_FORM_STEM_NAME if stem else UNEXPLAINED
    if (
        "container" in after
        and before.get("source") == PurePosixPath(str(after.get("source"))).name
    ):
        return CLAIM_FORM_CONTAINED
    return UNEXPLAINED


def classify(key: str, moves: Sequence[Move]) -> str:
    """The class of the *moves* of the key *key* of one element of one run:
    every move must fit it, else ``unexplained``."""
    by_form = {(move.kind, move.entry.form): move for move in moves}
    if len(by_form) != len(moves):
        return UNEXPLAINED
    if all(move.kind == LOST for move in moves) and key in DROPPED_FIELDS:
        return DROPPED_RULED
    if all(move.kind == CHANGED for move in moves):
        fits = all(
            _named(facets(m.entry.form, str(m.base)), facets(m.entry.form, str(m.head)))
            for m in moves
        )
        return CONTAINER_NAMED if fits else UNEXPLAINED
    found: set[str] = set()
    for move in moves:
        if move.kind == LOST and move.entry.form in CLAIM_FORM_OF:
            added = by_form.get((ADDED, CLAIM_FORM_OF[move.entry.form]))
            found.add(UNEXPLAINED if added is None else _moved_class(move, added))
        elif move.kind != ADDED or move.entry.form not in CLAIM_FORM_OF.values():
            found.add(UNEXPLAINED)
    if len(found) != 1:
        return UNEXPLAINED
    return found.pop()


def older_key(key: str) -> str:
    """*key* in the spelling it had before the singular keys."""
    for prefix, older in OLDER_PREFIXES.items():
        if key.startswith(prefix):
            rest = key[len(prefix) :]
            if prefix == "property.":
                rest = OLDER_PROPERTIES.get(rest, rest)
            return older + rest
    return OLDER_KEYS.get(key, key)


def in_older_keys(entries: Iterable[Entry]) -> tuple[list[Entry], int]:
    """*entries* (the head's) with each key in its older spelling, and how
    many distinct (run, element, key) were renamed."""
    renamed: set[Group] = set()
    found: list[Entry] = []
    for entry in entries:
        older = older_key(entry.key)
        if older != entry.key:
            renamed.add((entry.run, entry.element, entry.key))
        found.append(entry._replace(key=older))
    return found, len(renamed)


def grouped(moves: Iterable[Move]) -> dict[Group, list[Move]]:
    """The *moves* by (run, element, key), in the order given."""
    groups: dict[Group, list[Move]] = {}
    for move in moves:
        entry = move.entry
        groups.setdefault((entry.run, entry.element, entry.key), []).append(move)
    return groups


def class_line(name: str, group: Group, moves: Sequence[Move]) -> str:
    """The stdout line of one key that moved."""
    run, element, key = group
    forms = ",".join(f"{m.kind}:{m.entry.form}" for m in moves)
    return (
        f"CLASS={name} RUN={run} ELEMENT={json.dumps(element)}"
        f" KEY={json.dumps(key)} FORMS={forms}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Class every move of the entries of a finished sweep."""
    parser = argparse.ArgumentParser(prog="_cs_entry_classes.py", description=__doc__)
    parser.add_argument("out", type=Path, help="the OUT folder of a sweep")
    args = parser.parse_args(argv)
    found = {}
    for side in SIDES:
        runs, found[side] = saved_entries(args.out / side)
        if runs == 0:
            sys.stderr.write(f"ERROR: entry classes: {side}: no saved run\n")
            return k.EXIT_FAILED
    head, renamed = in_older_keys(found["head"])
    counts: Counter[str] = Counter()
    for group, moves in grouped(compare(found["base"], head)).items():
        name = classify(group[2], moves)
        counts[name] += 1
        sys.stdout.write(class_line(name, group, moves) + "\n")
    for name, run, element in value_classes(args.out):
        counts[name] += 1
        sys.stdout.write(f"CLASS={name} RUN={run} ELEMENT={json.dumps(element)}\n")
    for name in (*CLASSES, *VALUE_CLASSES):
        sys.stderr.write(f"INFO: entry classes: {name}: COUNT={counts[name]}\n")
    sys.stderr.write(f"INFO: entry classes: {RENAMED_SINGULAR}: COUNT={renamed}\n")
    return k.EXIT_DIFFERENT if counts[UNEXPLAINED] else k.EXIT_SAME


if __name__ == "__main__":
    raise SystemExit(main())
