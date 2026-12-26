# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Say when a fragment states a reason with a missing, wrong or stray
class (``reason_class``, ``Reason-Class``). What holds it is read without
the class and stays as written (:mod:`pitloom.core.claim.class_problems`);
a record the merge writes anew gets the class of its reason.

See also: :mod:`pitloom.assemble.spdx3._run_record_merge` (the checks of a
fragment).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_flip import unescape_comment_part
from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    read_provenance_comment_line,
    read_source_outcome_line,
)
from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core import claim as cm
from pitloom.core.claim.class_problems import class_problems
from pitloom.core.claim.conflict import parse_conflict_statement
from pitloom.core.claim.line import claim_lines
from pitloom.core.internal_error import reraise_internal
from pitloom.logging_config import once_path
from pitloom.messages import emit
from pitloom.messages.claims import CLAIM_INVALID_REASON_CLASS

__all__ = ["comment_strings", "warn_bad_reason_class"]

log = logging.getLogger(__name__)


def _records(value: object) -> Iterator[object]:
    """The claim records of *value*, a map of field to a record or a list
    of them."""
    for entry in value.values() if isinstance(value, dict) else ():
        yield from entry if isinstance(entry, list) else (entry,)


def _statement_problems(statement: dict[str, Any]) -> Iterator[cm.ClaimProblem]:
    """The problems of the claims *statement*, an Annotation's, holds."""
    schema = statement.get("schema")
    if schema == cm.FIELDS_SCHEMA_V2:
        yield from cm.parse_fields_statement_v2(statement).problems
    elif schema == cm.CONFLICT_SCHEMA:
        yield from parse_conflict_statement(statement).problems
    elif schema == ENRICHMENT_SCHEMA_URL:
        for record in _records(statement.get("field")):
            yield from cm.parse_claim_record(record, field="").problems
    elif schema == cm.RUN_SCHEMA:
        for record in _records(statement.get("default")):
            yield from cm.parse_claim_record(record, field="").problems


def comment_strings(comment: str) -> Iterator[tuple[bool, str]]:
    """``(is an outcome, string)`` of each claim or source outcome string of
    *comment*: of its provenance lines and of its bare claim lines."""
    for text in claim_lines(comment):
        yield False, text
    for line in comment.split("\n"):
        outcome = read_source_outcome_line(line)
        if outcome is not None:
            yield True, outcome
            continue
        found = read_provenance_comment_line(line)
        if found is None or found.prefix != CLAIM_COMMENT_PREFIX:
            continue
        for part in found.parts:
            yield False, unescape_comment_part(part.partition(": ")[2])


def _comment_problems(comment: str) -> Iterator[cm.ClaimProblem]:
    """The problems of the strings of *comment* (:func:`comment_strings`)."""
    for is_outcome, text in comment_strings(comment):
        if is_outcome:
            yield from cm.parse_outcome_string(text).problems
        else:
            yield from cm.parse_claim_string(text, field="").problems


def _problems(obj: spdx3.SHACLObject) -> Iterator[cm.ClaimProblem]:
    comment = getattr(obj, "comment", None)
    if comment:
        yield from _comment_problems(str(comment))
    if not isinstance(obj, spdx3.Annotation):
        return
    try:
        statement = json.loads(obj.statement or "")
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return
    if isinstance(statement, dict):
        yield from _statement_problems(statement)


def warn_bad_reason_class(
    objects: Iterable[spdx3.SHACLObject], file: str, project_dir: Path
) -> None:
    """One ``WARNING:`` for the fragment *file* of *project_dir* when a claim,
    source outcome or conflict record of *objects* has a bad reason class."""
    rules = sorted(
        {found.code for obj in objects for found in class_problems(_problems(obj))}
    )
    if rules:
        emit(
            log,
            CLAIM_INVALID_REASON_CLASS,
            logging.WARNING,
            once=f"reason-class|{once_path(project_dir / file)}|{rules}",
            file=file,
            broken_rules=", ".join(rules),
        )
