# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One form per element when a merge meets both forms of a provenance
record: a fragment of an earlier release (a ``fields/1`` statement, the
content facts in today's strings) and one written in the claim form
(``fields/2``, a ``Metadata provenance/2:`` line), on the same element.

The rule: the claim form is kept wherever it loses nothing.

- Two ``fields`` statements of one Annotation, one of each version: the
  version 2 one is kept when it names every field the version 1 one names,
  its ``legacy`` entries equal the version 1 entries of those fields, and
  each of its claims states the same fact as the version 1 entry of its
  field (:func:`pitloom.core.legacy_entry.states_same_fact`: the same
  source, and a legacy mapping row of the entry's ``Method`` and
  ``Evidence`` the claim agrees with; a claim that does not read whole
  never does). Else neither is preferred: the merge's conflict rule keeps
  the first and says so (``[fragment-conflict]``).
- A merged comment: an entry of today's form goes only when a claim of
  its field on a ``Metadata provenance/2:`` line states the same fact; an
  entry given twice is kept once; two different claims of one field both
  stay (nothing is lost); a provenance line left empty goes; a source
  outcome's line given twice is kept once.

See also: :mod:`pitloom.assemble.spdx3._fragments_props` (the callers) and
:mod:`pitloom.assemble.spdx3._provenance_fields_read` (the statements).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    read_provenance_comment_line,
    read_source_outcome_line,
)
from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.core.claim import ParsedClaim, parse_claim_record, parse_claim_string
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import states_same_fact
from pitloom.core.provenance import parse_provenance_value

__all__ = ["newer_fields_statement", "one_comment_form"]


def unescape_comment_part(text: str) -> str:
    """*text*, one part of a comment entry, with its ``;`` escape undone;
    any other escape is left, so an entry that held a line break reads as
    another text and is never taken for the same fact (both kept)."""
    return text.replace("\\u003b", ";")


def _fields(text: str) -> tuple[int, dict[str, Any], dict[str, Any]] | None:
    """The version, the claims and today's entries of a ``fields``
    statement *text*; ``None`` for any other text."""
    try:
        statement = json.loads(text)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    found = fields_annotation(statement)
    if found is None:
        return None
    claims = statement.get("field") if found.version == 2 else {}
    legacy = statement.get("legacy" if found.version == 2 else "fields")
    return (
        found.version,
        claims if isinstance(claims, dict) else {},
        legacy if isinstance(legacy, dict) else {},
    )


def newer_fields_statement(first: str, second: str) -> str | None:
    """Of two ``fields`` statements of one Annotation, the version 2 one
    when the other is version 1 and it loses nothing of it (see the
    module); ``None`` for any other pair."""
    found = [(_fields(first), first), (_fields(second), second)]
    if any(parsed is None for parsed, _ in found):
        return None
    found.sort(key=lambda item: item[0][0] if item[0] else 0)
    (old, _), (new, new_text) = found
    if old is None or new is None or (old[0], new[0]) != (1, 2):
        return None
    _, _, old_entries = old
    _, claims, legacy = new
    if set(old_entries) - set(claims) - set(legacy):
        return None
    if any(old_entries.get(name) != entry for name, entry in legacy.items()):
        return None
    for name, record in claims.items():
        entry = old_entries.get(name)
        if entry is not None and not _same(entry, record, name):
            return None
    return new_text


def _same(entry: object, record: object, name: str) -> bool:
    """Whether a version 1 *entry* and a claim *record* of field *name*
    state one fact (:func:`pitloom.core.legacy_entry.states_same_fact`);
    a record that does not read whole never does."""
    parsed = parse_claim_record(record, field=name)
    if parsed.problems or not isinstance(entry, dict):
        return False
    return states_same_fact(
        {k: v for k, v in entry.items() if isinstance(v, str)}, parsed.claim
    )


def _covered(text: str, claims: Iterable[ParsedClaim]) -> bool:
    """Whether a claim of *claims* states the fact of *text*, an entry of
    today's form as a comment writes it (:func:`_same`)."""
    entry = parse_provenance_value(unescape_comment_part(text))
    return any(
        not found.problems and states_same_fact(entry, found.claim) for found in claims
    )


def one_comment_form(comment: str) -> str:
    """*comment* with one form per field (see the module): a source
    outcome's line given twice kept once, the other lines that are not
    provenance kept as they are."""
    lines = comment.split("\n")
    claimed = _claimed(lines)
    seen: set[str] = set()
    kept: list[str] = []
    for line in lines:
        found = _kept(line, claimed, seen)
        if found is not None:
            kept.append(found)
    return "\n".join(kept)


def _claimed(lines: list[str]) -> dict[str, list[ParsedClaim]]:
    """Each field's claims on the ``Metadata provenance/2:`` lines of
    *lines*, parsed."""
    claimed: dict[str, list[ParsedClaim]] = {}
    for line in lines:
        found = read_provenance_comment_line(line)
        if found is not None and found.prefix == CLAIM_COMMENT_PREFIX:
            for part in found.parts:
                name, _, text = part.partition(": ")
                claimed.setdefault(name, []).append(
                    parse_claim_string(unescape_comment_part(text), field=name)
                )
    return claimed


def _kept(
    line: str, claimed: dict[str, list[ParsedClaim]], seen: set[str]
) -> str | None:
    """*line* as :func:`one_comment_form` keeps it, ``None`` when it goes;
    *seen* holds the entries and outcome lines already kept."""
    found = read_provenance_comment_line(line)
    if found is None:
        if read_source_outcome_line(line) is None:
            return line
        if line in seen:
            return None  # a source outcome given twice is kept once
        seen.add(line)
        return line
    claims = found.prefix == CLAIM_COMMENT_PREFIX
    parts = []
    for part in found.parts:
        name, _, text = part.partition(": ")
        key = f"{found.prefix}{part}"
        if key in seen or (not claims and _covered(text, claimed.get(name, ()))):
            continue
        seen.add(key)
        parts.append(part)
    if not parts:
        return None
    return found.with_parts(parts)
