# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcomes of a fragment, as the merge takes them.

A ``fields/2`` statement's list ``source_outcome`` is taken as it is only
when it is a non-empty list of distinct strings, each an outcome string
with no problem of its grammar or its rules
(:func:`pitloom.core.claim.outcome_text_problems`), a word a later Pitloom
added aside (:mod:`pitloom.core.claim.later_words`). Any other value is
dropped from its statement, the rest of the statement kept (the merge
checks no claim entry of ``field``, so nothing else of the statement goes),
with one ``WARNING:`` per fragment (``fragment-invalid/provenance``). No
bound on the list's length is checked.

:func:`warn_unreadable_statements` says which statements of a fragment this
schema cannot read at all.

See also: :mod:`pitloom.assemble.spdx3._run_record_merge` (the caller, at
a fragment's load) and :mod:`pitloom.core.claim._outcome` (the string).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import (
    FIELDS_SCHEMA_V2,
    SOURCE_OUTCOME_KEY,
)
from pitloom.core.claim.class_problems import blocking
from pitloom.core.claim.later_words import later_outcome
from pitloom.core.internal_error import reraise_internal
from pitloom.messages.fragments import (
    warn_source_outcome_dropped,
    warn_statement_key_unknown,
)

__all__ = [
    "drop_malformed_outcomes",
    "outcomes_are_valid",
    "warn_unreadable_statements",
]

log = logging.getLogger(__name__)


def outcomes_are_valid(value: object) -> bool:
    """Whether *value*, a statement's ``source_outcome`` as read, is a
    non-empty list of distinct outcome strings, each with no problem."""
    if not isinstance(value, list) or not value:
        return False
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str) or item in seen:
            return False
        if blocking(later_outcome(item)):
            return False
        seen.add(item)
    return True


def _holding_outcomes(annotation: spdx3.Annotation) -> dict[str, Any] | None:
    """The statement of *annotation* when it is a ``fields/2`` statement
    with a ``source_outcome`` key, else ``None``."""
    try:
        statement = json.loads(annotation.statement or "")
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    if not isinstance(statement, dict) or statement.get("schema") != FIELDS_SCHEMA_V2:
        return None
    if SOURCE_OUTCOME_KEY not in statement:
        return None
    return statement


def drop_malformed_outcomes(objects: Iterable[spdx3.SHACLObject], file: str) -> None:
    """Drop a malformed ``source_outcome`` from each ``fields/2`` statement
    of *objects*, the fragment *file*'s, in Annotation id order; warn once
    for the fragment, naming the first."""
    annotations: list[spdx3.Annotation] = []
    for obj in objects:
        if isinstance(obj, spdx3.Annotation):
            annotations.append(obj)
    dropped: list[str] = []
    for annotation in sorted(annotations, key=lambda a: str(a.spdxId)):
        statement = _holding_outcomes(annotation)
        if statement is None or outcomes_are_valid(statement[SOURCE_OUTCOME_KEY]):
            continue
        del statement[SOURCE_OUTCOME_KEY]
        annotation.statement = canonical_json(statement)
        dropped.append(str(annotation.spdxId))
    if dropped:
        warn_source_outcome_dropped(log, file, dropped[0], len(dropped))


def warn_unreadable_statements(objects: Iterable[spdx3.SHACLObject], file: str) -> None:
    """Warn of each ``fields/2`` statement this schema cannot read (a key it
    has not), by Annotation id, in id order."""
    for obj in sorted(
        (o for o in objects if isinstance(o, spdx3.Annotation)),
        key=lambda a: str(a.spdxId),
    ):
        try:
            statement = json.loads(obj.statement or "")
        except (ValueError, RecursionError) as exc:
            reraise_internal(exc)
            continue
        is_v2 = (
            isinstance(statement, dict) and statement.get("schema") == FIELDS_SCHEMA_V2
        )
        if is_v2 and fields_annotation(statement) is None:
            warn_statement_key_unknown(log, file, str(obj.spdxId))
