# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Say, once for a fragment, which words of a closed list its provenance
holds that this version does not know
(``fragment-unsupported/word``). Each is kept as written.

Call it on what the merge keeps: a record left out, or a list of source
outcomes dropped, is not kept.

See also: :mod:`pitloom.core.claim.later_words` (which word is one) and
:mod:`pitloom.assemble.spdx3._run_record_merge` (the checks of a
fragment).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_reason_class import comment_strings
from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core import claim as cm
from pitloom.core.claim.later_words import (
    LaterWord,
    claim_record_words,
    claim_string_words,
    conflict_words,
    is_later_word,
    outcome_words,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.messages.fragments import say_words_unknown

__all__ = ["say_later_words"]

log = logging.getLogger(__name__)


def _records(value: object) -> Iterator[object]:
    """The claim records of *value*, a map of field to a record or a list
    of them."""
    for entry in value.values() if isinstance(value, dict) else ():
        yield from entry if isinstance(entry, list) else (entry,)


def _fields_words(statement: dict[str, Any]) -> Iterator[LaterWord]:
    """The words of a ``fields/2`` statement."""
    for record in _records(statement.get("field")):
        yield from claim_record_words(record)
    outcomes = statement.get(cm.SOURCE_OUTCOME_KEY)
    for text in outcomes if isinstance(outcomes, list) else ():
        if isinstance(text, str):
            yield from outcome_words(text)
    marks = statement.get(cm.STAND_IN_MAP)
    for technique in marks.values() if isinstance(marks, dict) else ():
        if isinstance(technique, str) and is_later_word(technique):
            yield LaterWord("", "stand_in", technique)


def _default_words(statement: dict[str, Any]) -> Iterator[LaterWord]:
    """The words of the defaults of a run record."""
    for record in _records(statement.get("default")):
        yield from claim_record_words(record)
        applies = record.get("applies_to") if isinstance(record, dict) else None
        for word in applies if isinstance(applies, list) else ():
            if isinstance(word, str) and is_later_word(word):
                yield LaterWord("", "applies_to", word)


def _statement_words(statement: dict[str, Any]) -> Iterator[LaterWord]:
    """The words of *statement*, an Annotation's."""
    schema = statement.get("schema")
    if schema == cm.FIELDS_SCHEMA_V2:
        yield from _fields_words(statement)
    elif schema == cm.CONFLICT_SCHEMA:
        yield from conflict_words(statement)
    elif schema == ENRICHMENT_SCHEMA_URL:
        for record in _records(statement.get("field")):
            yield from claim_record_words(record)
    elif schema == cm.RUN_SCHEMA:
        yield from _default_words(statement)


def _words(obj: spdx3.SHACLObject) -> Iterator[LaterWord]:
    comment = getattr(obj, "comment", None)
    for is_outcome, text in comment_strings(str(comment)) if comment else ():
        yield from outcome_words(text) if is_outcome else claim_string_words(text)
    if not isinstance(obj, spdx3.Annotation):
        return
    try:
        statement = json.loads(obj.statement or "")
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return
    if isinstance(statement, dict):
        yield from _statement_words(statement)


def say_later_words(
    objects: Iterable[spdx3.SHACLObject], file: str, given: Mapping[int, str]
) -> None:
    """One ``INFO:`` for the fragment *file* when its *objects* hold words
    of a closed list that this version does not know: each word once, as
    ``<key>=<word>``, sorted, and the first element (by id) holding one. An
    element the merge renamed is named by the id in *given* (by object id),
    the fragment's own."""
    found: set[str] = set()
    holders: list[str] = []
    for obj in objects:
        words = {f"{one.key}={one.word}" for one in _words(obj)}
        if words:
            found |= words
            own = given.get(id(obj)) or getattr(obj, "spdxId", None)
            holders.append(str(own or "-"))
    if found:
        say_words_unknown(log, file, min(holders), tuple(sorted(found)))
