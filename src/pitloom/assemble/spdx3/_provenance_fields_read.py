# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Pitloom ``fields`` provenance statement of either version, as the
merge reads and edits it.

Version 1 holds every entry under ``fields``; version 2 holds the claim
records under ``field``, today's entries under ``legacy`` and the
source outcomes under ``source_outcome`` (the name ruled by the owner, 2026-12-09).
The version is read from the marker alone
(:func:`pitloom.core.claim.fields_statement_version`), never from the keys
of an entry.

See also: :mod:`pitloom.core.claim._fields` (the parser of a version 2
statement) and :mod:`pitloom.assemble.spdx3._provenance_encoders` (the
writer).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final, Literal

from pitloom.core.claim import (
    SOURCE_OUTCOME_KEY,
    STAND_IN_MAP,
    V2_STATEMENT_KEYS,
    ParsedClaim,
    fields_statement_version,
    parse_claim_record,
)

__all__ = ["FieldsAnnotation", "fields_annotation"]

#: The one map of a version 1 statement.
_V1_MAP: Final = "fields"
#: The claim records of a version 2 statement (a name is singular).
_CLAIMS: Final = "field"
_LEGACY: Final = "legacy"
#: The maps of a version 2 statement; a statement with none left says
#: nothing.
_V2_MAPS: Final[tuple[str, ...]] = (_CLAIMS, _LEGACY, STAND_IN_MAP, SOURCE_OUTCOME_KEY)


@dataclass(frozen=True)
class FieldsAnnotation:
    """A ``fields`` statement as read from JSON (*statement*, edited in
    place by :meth:`drop`) and its *version*."""

    statement: dict[str, Any]
    version: Literal[1, 2]

    def _maps(self) -> list[tuple[bool, dict[str, Any]]]:
        """``(holds claims, map)`` of each map of entries, an object only."""
        names = (_V1_MAP,) if self.version == 1 else (_CLAIMS, _LEGACY)
        found = []
        for name in names:
            value = self.statement.get(name)
            if isinstance(value, dict):
                found.append((self.version == 2 and name == _CLAIMS, value))
        return found

    def entries(
        self, *, keep_unread: bool = False
    ) -> dict[str, dict[str, Any] | ParsedClaim]:
        """Each field with its entry: an entry of today's form as given (an
        object only), a claim record parsed
        (:func:`pitloom.core.claim.parse_claim_record`). A field in both
        maps of a version 2 statement is in neither, as
        :func:`pitloom.core.claim.parse_fields_statement_v2` reads it
        (``key-in-both-maps``): two forms of one field say nothing sure.
        *keep_unread*: as :func:`~pitloom.core.claim.parse_claim_record`."""
        maps = self._maps()
        both = set.intersection(*(set(m) for _, m in maps)) if len(maps) == 2 else set()
        found: dict[str, dict[str, Any] | ParsedClaim] = {}
        for claims, entries in maps:
            for name, entry in entries.items():
                if not isinstance(entry, dict) or name in both:
                    continue  # anything else says nothing
                found[name] = (
                    parse_claim_record(entry, field=name, keep_unread=keep_unread)
                    if claims
                    else entry
                )
        return found

    def claims(self, name: str) -> list[ParsedClaim]:
        """The claims of the field *name*, one or a list of them, parsed;
        none of an entry of today's form, nor of a field in both maps
        (:meth:`entries`)."""
        held = self._claims_of(name)
        return [parse_claim_record(r, field=name) for r in held if isinstance(r, dict)]

    def _claims_of(self, name: str) -> list[Any]:
        """The records of the field *name* in the claim form."""
        maps = [entries for claims, entries in self._maps() if name in entries]
        records = self.statement.get(_CLAIMS)
        if self.version == 1 or len(maps) != 1 or maps[0] is not records:
            return []
        record = maps[0][name]
        return record if isinstance(record, list) else [record]

    def drop_claims(self, name: str, gone: Callable[[ParsedClaim], bool]) -> bool:
        """Remove each claim of the field *name* that *gone* holds for, and
        *name* with the last one; whether the statement is then empty, as
        :meth:`drop` says it."""
        held = self._claims_of(name)
        kept = [
            record
            for record in held
            if not isinstance(record, dict)
            or not gone(parse_claim_record(record, field=name))
        ]
        if held and not kept:
            return self.drop(name)
        if len(kept) < len(held):
            self.statement[_CLAIMS][name] = kept if len(kept) > 1 else kept[0]
        return self._is_empty()

    def _is_empty(self) -> bool:
        """Whether the statement holds no entry, as :meth:`drop` says it."""
        if self.version == 1:
            return not self.statement.get(_V1_MAP)
        return not any(name in self.statement for name in _V2_MAPS)

    def methods(self) -> dict[str, str | None]:
        """How each field got its value: the ``Technique`` of its claim;
        ``None`` for a claim without one and for an entry of today's form,
        whose ``Method`` word is another vocabulary."""
        found: dict[str, str | None] = {}
        for name, entry in self.entries().items():
            found[name] = None
            if isinstance(entry, ParsedClaim):
                found[name] = entry.claim.technique
        return found

    def drop(self, key: str) -> bool:
        """Remove *key* from every map, its stand-in mark too; a version 2
        map left empty goes (an empty map is never written). True when the
        statement holds no entry any more: version 1, its ``fields`` empty;
        version 2, no map left (``source_outcome`` included)."""
        for _claims, entries in self._maps():
            entries.pop(key, None)
        if self.version == 1:
            return self._is_empty()
        marks = self.statement.get(STAND_IN_MAP)
        if isinstance(marks, dict):
            marks.pop(key, None)
        for name in _V2_MAPS:
            if name in self.statement and not self.statement[name]:
                del self.statement[name]
        return self._is_empty()


def fields_annotation(statement: object) -> FieldsAnnotation | None:
    """*statement*, a JSON value as read, as a ``fields`` statement of
    either version; ``None`` for anything else, a version 1 statement
    whose ``fields`` is no object, or a version 2 one with a key its
    schema has not (read as :func:`pitloom.core.claim.parse_fields_statement_v2`
    reads it: unreadable)."""
    version = fields_statement_version(statement)
    if version is None or not isinstance(statement, dict):
        return None
    if version == 1 and not isinstance(statement.get(_V1_MAP), dict):
        return None
    if version == 2 and set(statement) - V2_STATEMENT_KEYS:
        return None  # a key its schema has not: unreadable
    return FieldsAnnotation(statement, version)
