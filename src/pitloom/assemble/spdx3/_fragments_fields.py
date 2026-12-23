# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two version 2 ``fields`` statements about one element as one.

They are united as two provenance comments of one element are: an entry
(a claim, a legacy entry or a stand-in mark) one lacks is taken from the
other, and so is a source outcome. Of two different entries of one field
the first is kept; the caller says so.

See also: :mod:`pitloom.assemble.spdx3._fragments_props` and
:mod:`pitloom.assemble.spdx3._fragments_annotations` (the callers),
:mod:`pitloom.assemble.spdx3._fragments_flip` (statements of two versions).
"""

from __future__ import annotations

import json
from typing import Any, Final, NamedTuple

from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import SOURCE_OUTCOME_KEY, STAND_IN_MAP
from pitloom.core.internal_error import reraise_internal

__all__ = ["UnitedFields", "united_fields"]

#: The maps of a version 2 statement; a field is in one of them.
_ENTRY_MAPS: Final[tuple[str, ...]] = ("field", "legacy", STAND_IN_MAP)


class UnitedFields(NamedTuple):
    """Two ``fields`` statements as one.

    Attributes:
        statement: The JSON text of the one.
        conflicts: Each field with two entries: ``(field, kept, dropped)``,
            the entries as JSON text, by field.
    """

    statement: str
    conflicts: list[tuple[str, str, str]]


def _version_2(text: object) -> dict[str, Any] | None:
    """The version 2 ``fields`` statement *text* holds, its maps and its
    list each of the right type; ``None`` for anything else."""
    if not isinstance(text, str):
        return None
    try:
        statement = json.loads(text)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    found = fields_annotation(statement)
    if found is None or found.version != 2:
        return None
    if not all(isinstance(found.statement.get(m, {}), dict) for m in _ENTRY_MAPS):
        return None
    if not isinstance(found.statement.get(SOURCE_OUTCOME_KEY, []), list):
        return None
    return found.statement


def _entries(statement: dict[str, Any]) -> dict[str, tuple[str, Any]]:
    """Each field of *statement* with ``(map, entry)``; of a field in two
    maps, the first map's."""
    found: dict[str, tuple[str, Any]] = {}
    for map_name in _ENTRY_MAPS:
        for name, entry in statement.get(map_name, {}).items():
            found.setdefault(name, (map_name, entry))
    return found


def united_fields(first: object, second: object) -> UnitedFields | None:
    """The version 2 ``fields`` statements *first* and *second*, about one
    element, as one (see the module); ``None`` for any other pair, and for
    one no JSON text can hold (a lone surrogate)."""
    united, other = _version_2(first), _version_2(second)
    if united is None or other is None:
        return None
    try:
        return _united(united, other)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None


def _united(united: dict[str, Any], other: dict[str, Any]) -> UnitedFields:
    """*other* united into *united*, edited in place."""
    kept = _entries(united)
    conflicts = []
    for name, (map_name, entry) in sorted(_entries(other).items()):
        if name not in kept:
            united.setdefault(map_name, {})[name] = entry
        elif kept[name] != (map_name, entry):
            texts = (canonical_json(kept[name][1]), canonical_json(entry))
            conflicts.append((name, *texts))
    outcomes = united.get(SOURCE_OUTCOME_KEY, [])
    more = [o for o in other.get(SOURCE_OUTCOME_KEY, []) if o not in outcomes]
    if more:
        united[SOURCE_OUTCOME_KEY] = [*outcomes, *more]
    return UnitedFields(canonical_json(united), conflicts)
