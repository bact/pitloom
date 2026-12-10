# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The property values of the elements of a finished sweep, and the values
of a model element that have no provenance entry.

``_cs_facts.py`` keeps a record for a content fact only and
``_cs_entries.py`` reads the provenance entries. This reads what neither
does: every property of every element as a value, one :class:`Value` for
each (run, element, property), so that a value removed with no entry
moving (the type of a model) is seen. Three values are read without the
part another reader holds:

- an element's ``comment`` without its provenance lines (``Metadata
  provenance``, ``Source outcome``), which are entries;
- a fields statement without its maps of entries;
- any other statement as it is.

And, for each ``ai_AIPackage``, the properties that have a value and no
entry of a field that feeds them (:func:`no_entry`): the map from property
to field is :data:`FEEDS`, read in
``src/pitloom/assemble/spdx3/_ai_package.py``.

See also: ``_cs_type_classes.py`` (the classes of what moved),
``_cs_entries.py``.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any, NamedTuple

import _cs_constants as k
from _cs_entries import SBOM_NAME, STATEMENT_FORMS, Entry, entries_of
from _cs_facts import usable_sbom

REMOVED = "value-removed"
CHANGED = "value-changed"
ADDED = "value-added"
#: In report order: the worst first.
KINDS = (REMOVED, CHANGED, ADDED)
MODEL_TYPE = "ai_AIPackage"
TYPE_PROPERTY = "ai_typeOfModel"
PURL_PROPERTY = "software_packageUrl"
#: Keys of an element that are no value of it.
_NOT_VALUES = ("spdxId", "type")
#: Model properties whose value has no entry by a ruling: a default of the
#: run record says how each was made (wiring step 3,
#: ``fields-without-entry.md``).
RUN_RECORD_DEFAULTS = (PURL_PROPERTY, k.DIGEST_PROPERTY)
#: Model property -> the fields whose entry is about its value, each in
#: both spellings a tree may write (singular since wiring step 3).
FEEDS: dict[str, tuple[str, ...]] = {
    "name": ("name",),
    "description": ("description",),
    "software_packageVersion": ("version",),
    "releaseTime": ("release_time",),
    TYPE_PROPERTY: ("type_of_model", "architecture"),
    "ai_domain": ("domain",),
    "ai_informationAboutApplication": ("input", "output", "inputs", "outputs"),
    "originatedBy": ("originator", "originators"),
    "suppliedBy": ("supplier",),
}
#: The entries of ``ai_hyperparameter`` that are not ``hyperparameter.<key>``.
_HYPERPARAMETER_FIELDS = {k.PARAMETER_ENTRY: k.PARAMETER_FIELD}
_HYPERPARAMETER_PREFIXES = ("hyperparameter.", "hyperparameters.")


class Value(NamedTuple):
    """One property of one element: the *run* and *element* (its
    ``spdxId``), the element's *type*, the *name* of the property and its
    value as canonical JSON *text*."""

    run: str
    element: str
    type: str
    name: str
    text: str

    @property
    def where(self) -> tuple[str, str, str]:
        """What identifies the value between two trees."""
        return (self.run, self.element, self.name)


class ValueMove(NamedTuple):
    """A value that moved: its kind, the value (the head's, else the
    base's) and either side's text (``None`` for the side without it)."""

    kind: str
    value: Value
    base: str | None
    head: str | None


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _own_comment(comment: Any) -> Any:
    """*comment* without its provenance lines; ``None`` when nothing else
    is in it."""
    if not isinstance(comment, str):
        return comment
    kept = [
        line
        for line in comment.split("\n")
        if not k.COMMENT_PREFIX.match(line)
        and not line.startswith(k.OUTCOME_LINE_PREFIX)
    ]
    return "\n".join(kept) if kept else None


def _own_statement(statement: Any) -> Any:
    """*statement* as data, a fields statement without its maps of
    entries; a text that is no JSON object as it is."""
    try:
        loaded = json.loads(str(statement))
    except ValueError:
        return statement
    if not isinstance(loaded, dict):
        return statement
    if loaded.get(k.STATEMENT_KIND) == k.FIELDS_KIND:
        return {key: v for key, v in loaded.items() if key not in STATEMENT_FORMS}
    return loaded


def _own_value(name: str, value: Any) -> Any:
    if name == "comment":
        return _own_comment(value)
    if name == "statement":
        return _own_statement(value)
    return value


def values_of(run: str, sbom: Any) -> list[Value]:
    """Every property value of every element of the loaded SBOM *sbom*
    that has an ``spdxId``, for run *run*, sorted. Anything that is not a
    JSON-LD graph of objects has none."""
    if not isinstance(sbom, dict) or not isinstance(sbom.get("@graph"), list):
        return []
    found: list[Value] = []
    for element in sbom["@graph"]:
        if not isinstance(element, dict) or not isinstance(element.get("spdxId"), str):
            continue
        kind = str(element.get("type"))
        for name, raw in element.items():
            value = _own_value(name, raw)
            if name in _NOT_VALUES or value is None:
                continue
            found.append(Value(run, element["spdxId"], kind, name, _canonical(value)))
    return sorted(found, key=lambda value: value.where)


def compare_values(base: Iterable[Value], head: Iterable[Value]) -> list[ValueMove]:
    """Every value that moved between *base* and *head*, the worst kind
    first (:data:`KINDS`), then by where it is."""
    left = {value.where: value for value in base}
    right = {value.where: value for value in head}
    moves: list[ValueMove] = []
    for where in sorted(set(left) | set(right)):
        old, new = left.get(where), right.get(where)
        if old is None:
            moves.append(ValueMove(ADDED, right[where], None, right[where].text))
        elif new is None:
            moves.append(ValueMove(REMOVED, old, old.text, None))
        elif old.text != new.text:
            moves.append(ValueMove(CHANGED, new, old.text, new.text))
    return sorted(moves, key=lambda move: KINDS.index(move.kind))


def _hyperparameter_keys(text: str) -> list[str]:
    """The keys of an ``ai_hyperparameter`` value."""
    return [
        str(entry.get("key"))
        for entry in json.loads(text)
        if isinstance(entry, dict) and "key" in entry
    ]


def _unfed(value: Value, keys: set[str]) -> bool:
    """Whether the model property *value* has no entry among the entry
    *keys* of its element. A list holds one value for each field that
    feeds it (the type, then the architecture), so it needs as many
    entries as it has values."""
    if value.name == k.HYPERPARAMETER_PROPERTY:
        return any(
            not ({_HYPERPARAMETER_FIELDS.get(key, key), key} & keys)
            and not any(prefix + key in keys for prefix in _HYPERPARAMETER_PREFIXES)
            for key in _hyperparameter_keys(value.text)
        )
    feeds = FEEDS.get(value.name)
    if feeds is None:
        return True
    fed = sum(1 for field in feeds if field in keys)
    if value.name == TYPE_PROPERTY:
        return fed < len(json.loads(value.text))
    return fed == 0


def no_entry(values: Iterable[Value], entries: Iterable[Entry]) -> list[Value]:
    """The values of the ``ai_AIPackage`` elements among *values* that no
    entry among *entries* is about (:data:`FEEDS`), in the order given.
    The ``comment`` and ``creationInfo`` are not a model's fields."""
    keys: dict[tuple[str, str], set[str]] = {}
    for entry in entries:
        keys.setdefault((entry.run, entry.element), set()).add(entry.key)
    return [
        value
        for value in values
        if value.type == MODEL_TYPE
        and value.name not in ("comment", "creationInfo")
        and _unfed(value, keys.get((value.run, value.element), set()))
    ]


def saved(side: Path) -> tuple[int, list[Value], list[Entry]]:
    """The number of saved runs below *side* (``OUT/base`` or
    ``OUT/head``) that hold a usable SBOM, their values and their
    entries."""
    runs = 0
    values: list[Value] = []
    entries: list[Entry] = []
    for path in sorted(side.glob(f"*/*/{SBOM_NAME}")):
        sbom = usable_sbom(path.read_bytes())
        if sbom is not None:
            runs += 1
            run = f"{path.parent.parent.name}/{path.parent.name}"
            values.extend(values_of(run, sbom))
            entries.extend(entries_of(run, sbom))
    return runs, values, entries
