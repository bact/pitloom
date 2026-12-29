# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Pitloom ``fields`` provenance statement, as the merge reads and edits it.

It holds the claim records under ``field``, the stand-in marks under
``stand_in`` and the source outcomes under ``source_outcome``. It is known
by its ``schema`` alone, never by the keys of an entry; a statement of any
other schema (one an earlier release wrote too) is no provenance here.

See also: :mod:`pitloom.core.claim._fields` (the parser of a statement) and
:mod:`pitloom.assemble.spdx3._provenance_encoders` (the writer).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from pitloom.core.claim import (
    FIELDS_SCHEMA_V2,
    SOURCE_OUTCOME_KEY,
    STAND_IN_MAP,
    V2_STATEMENT_KEYS,
    ParsedClaim,
    parse_claim_record,
)

__all__ = ["FieldsAnnotation", "fields_annotation"]

#: The claim records of a statement (a name is singular).
_CLAIMS: Final = "field"
#: The maps of a statement; one with none left says nothing.
_MAPS: Final[tuple[str, ...]] = (_CLAIMS, STAND_IN_MAP, SOURCE_OUTCOME_KEY)


@dataclass(frozen=True)
class FieldsAnnotation:
    """A ``fields`` statement as read from JSON (*statement*, edited in
    place by :meth:`drop`)."""

    statement: dict[str, Any]

    def _records(self) -> dict[str, Any]:
        """The map of claim records; empty when it is absent or no object."""
        value = self.statement.get(_CLAIMS)
        return value if isinstance(value, dict) else {}

    def entries(self, *, keep_unread: bool = False) -> dict[str, ParsedClaim]:
        """Each field of one claim record with the record parsed
        (:func:`pitloom.core.claim.parse_claim_record`, *keep_unread* as
        there); a field whose entry is anything else, a list of records too,
        is left out (:meth:`claims`)."""
        return {
            name: parse_claim_record(entry, field=name, keep_unread=keep_unread)
            for name, entry in self._records().items()
            if isinstance(entry, dict)
        }

    def claims(self, name: str) -> list[ParsedClaim]:
        """The claims of the field *name*, one or a list of them, parsed."""
        held = self._claims_of(name)
        return [parse_claim_record(r, field=name) for r in held if isinstance(r, dict)]

    def _claims_of(self, name: str) -> list[Any]:
        """The records of the field *name*."""
        if name not in self._records():
            return []
        record = self._records()[name]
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
        return not any(name in self.statement for name in _MAPS)

    def methods(self) -> dict[str, str | None]:
        """How each field got its value: the ``Technique`` of its claim,
        ``None`` for a claim without one."""
        return {name: parsed.claim.technique for name, parsed in self.entries().items()}

    def drop(self, key: str) -> bool:
        """Remove *key* from every map, its stand-in mark too; a map left
        empty goes (an empty map is never written). True when the statement
        holds no entry any more: no map left (``source_outcome`` included)."""
        self._records().pop(key, None)
        marks = self.statement.get(STAND_IN_MAP)
        if isinstance(marks, dict):
            marks.pop(key, None)
        for name in _MAPS:
            if name in self.statement and not self.statement[name]:
                del self.statement[name]
        return self._is_empty()


def fields_annotation(statement: object) -> FieldsAnnotation | None:
    """*statement*, a JSON value as read, as a ``fields`` statement;
    ``None`` for anything else, or one with a key its schema has not (read
    as :func:`pitloom.core.claim.parse_fields_statement_v2` reads it:
    unreadable)."""
    if not isinstance(statement, dict):
        return None
    if statement.get("schema") != FIELDS_SCHEMA_V2:
        return None
    if set(statement) - V2_STATEMENT_KEYS:
        return None
    return FieldsAnnotation(statement)
