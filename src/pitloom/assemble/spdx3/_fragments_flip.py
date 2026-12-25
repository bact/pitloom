# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One form per element when a merge meets both forms of a provenance
record: a fragment of an earlier release (a ``fields/1`` statement, the
content facts in the legacy strings) and one written in the claim form
(``fields/2``, a ``Metadata provenance/2:`` line), on the same element.

The rule: the claim form is kept wherever it loses nothing.

- Two ``fields`` statements of one Annotation, one of each version: the
  version 2 one is kept when its ``legacy`` entries equal the version 1
  entries of those fields, and every other version 1 entry is kept by its
  claims or stand-in marks: the claims of its field state the same fact
  (:func:`pitloom.core.legacy_entry.states_same_fact`: the same source,
  and a legacy mapping row of the entry's ``Method`` and ``Evidence`` the
  claim agrees with; a claim that does not read whole never does), read
  through the project fields' names, labels and retired fields
  (:mod:`pitloom.assemble.spdx3._fragments_flip_project`). Else neither is
  preferred: they are two statements, and both Annotations stay
  (:mod:`pitloom.assemble.spdx3._fragments_annotations`).
- A merged comment: an entry of a field Pitloom writes no entry for
  (``readme``, ``keywords``, ``requires_python``) goes from either line;
  an entry of the legacy form goes only when the claims
  standing for its field on a ``Metadata provenance/2:`` line keep it,
  by the same reading; an entry given twice is kept once; two different
  claims of one field both stay (nothing is lost); a provenance line left
  empty goes; a source outcome's or claim string's line given twice is kept
  once. A claim or outcome with and without the class of its reason is one,
  kept classed.

See also: :mod:`pitloom.assemble.spdx3._fragments_props` (the callers) and
:mod:`pitloom.assemble.spdx3._provenance_fields_read` (the statements).
"""

from __future__ import annotations

import json
from typing import Any

from pitloom.assemble.spdx3._fragments_classless import classless_line
from pitloom.assemble.spdx3._fragments_flip_project import entry_kept
from pitloom.assemble.spdx3._main_package_provenance import RETIRED_FIELDS
from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    ProvenanceCommentLine,
    read_provenance_comment_line,
    read_source_outcome_line,
)
from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.core.claim import (
    STAND_IN_MAP,
    Claim,
    ParsedClaim,
    parse_claim_record,
    parse_claim_string,
)
from pitloom.core.claim.class_problems import blocking
from pitloom.core.claim.line import is_claim_line
from pitloom.core.internal_error import reraise_internal
from pitloom.core.provenance import (
    joined_notes,
    parse_provenance_value,
    unescape_provenance_comment_part,
)

__all__ = ["newer_fields_statement", "one_comment_form"]


def unescape_comment_part(text: str) -> str:
    """*text*, the source part of a comment entry, with its ``;`` escape
    undone (:func:`pitloom.core.provenance.unescape_provenance_comment_part`,
    which passes an escaped backslash over); any other escape is left for
    the value's parser."""
    return unescape_provenance_comment_part(text)


_Fields = tuple[int, dict[str, Any], dict[str, Any], dict[str, Any]]


def _fields(text: str) -> _Fields | None:
    """The version, the claims, the legacy entries and the stand-in marks of
    a ``fields`` statement *text*; ``None`` for any other text."""
    try:
        statement = json.loads(text)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    found = fields_annotation(statement)
    if found is None:
        return None
    if found.version == 1:
        return 1, {}, _object(statement.get("fields")), {}
    return (
        2,
        _object(statement.get("field")),
        _object(statement.get("legacy")),
        _object(statement.get(STAND_IN_MAP)),
    )


def _object(value: object) -> dict[str, Any]:
    """*value* when it is a JSON object, else an empty one."""
    if isinstance(value, dict):
        return value
    return {}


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
    _, _, old_entries, _ = old
    _, records, legacy, marks = new
    if any(old_entries.get(name) != _as_v1(entry) for name, entry in legacy.items()):
        return None
    claims = {name: _claims(record, name) for name, record in records.items()}
    for name, entry in old_entries.items():
        if name in legacy:
            continue
        if not isinstance(entry, dict) or not entry_kept(
            name, _strings(entry), claims, marks
        ):
            return None
    return new_text


def _as_v1(entry: object) -> object:
    """*entry*, a ``legacy`` entry of a version 2 statement, as version 1
    held it: its ``note`` list (each note exact) joined as the old writer
    joined it (:func:`~pitloom.core.provenance.joined_notes`); any other
    entry as given."""
    if not isinstance(entry, dict) or not isinstance(entry.get("note"), list):
        return entry
    return {**entry, "note": joined_notes(entry["note"])}


def _strings(entry: dict[str, Any]) -> dict[str, str]:
    """The string keys of the legacy *entry*."""
    return {k: v for k, v in entry.items() if isinstance(v, str)}


def _claims(record: object, name: str) -> tuple[Claim, ...]:
    """The claims of *record*, the entry of field *name* (one record, or a
    list for two sources); none when one does not read whole (then it
    states no fact)."""
    items = [record]
    if isinstance(record, list):
        items = record
    parsed = [parse_claim_record(item, field=name) for item in items]
    if any(blocking(found.problems) for found in parsed):
        return ()
    return tuple(found.claim for found in parsed)


def _covered(name: str, text: str, claims: dict[str, list[ParsedClaim]]) -> bool:
    """Whether the claims of the comment's ``/2`` line (*claims* by field)
    keep what *text*, an entry of the legacy form of field *name* as a comment
    writes it, says (:func:`~pitloom.assemble.spdx3._fragments_flip_project.entry_kept`;
    a claim that does not read whole keeps nothing, a stand-in mark is a
    claim with its technique and no source)."""
    entry = parse_provenance_value(unescape_comment_part(text))
    readable = {
        field: tuple(p.claim for p in found if not blocking(p.problems))
        for field, found in claims.items()
    }
    marks = {
        field: claim.technique
        for field, found in readable.items()
        for claim in found
        if claim.source is None and claim.technique is not None
    }
    return entry_kept(name, entry, readable, marks)


def _claimed(lines: list[str]) -> dict[str, list[ParsedClaim]]:
    """The claims of the ``Metadata provenance/2:`` lines of *lines*, by
    field."""
    claimed: dict[str, list[ParsedClaim]] = {}
    for line in lines:
        found = read_provenance_comment_line(line)
        if found is None or found.prefix != CLAIM_COMMENT_PREFIX:
            continue
        for part in found.parts:
            name, _, text = part.partition(": ")
            claimed.setdefault(name, []).append(
                parse_claim_string(unescape_comment_part(text), field=name)
            )
    return claimed


def _spellings(lines: list[str]) -> dict[str, str]:
    """Each claim entry, claim string line and source outcome line of
    *lines* as it is kept, by its spelling with no class: the classed one
    when given (:mod:`pitloom.assemble.spdx3._fragments_classless`)."""
    found: dict[str, str] = {}
    for line in lines:
        read = read_provenance_comment_line(line)
        if read is not None and read.prefix == CLAIM_COMMENT_PREFIX:
            items = [(read.prefix, part) for part in read.parts]
        elif is_claim_line(line) or read_source_outcome_line(line) is not None:
            items = [("", line)]
        else:
            continue
        for prefix, item in items:
            key = prefix + classless_line(item)
            found[key] = max(found.get(key, ""), item, key=len)
    return found


def _kept_parts(
    found: ProvenanceCommentLine,
    claimed: dict[str, list[ParsedClaim]],
    spelled: dict[str, str],
    seen: set[str],
) -> list[str]:
    """The parts of the provenance line *found* that stay: not of a field
    Pitloom writes no entry for (:data:`RETIRED_FIELDS`), not given before
    (*seen*, updated), and, on a line of the legacy form, not kept by a
    claim of *claimed*."""
    claims = found.prefix == CLAIM_COMMENT_PREFIX
    parts = []
    for part in found.parts:
        name, _, text = part.partition(": ")
        key = f"{found.prefix}{classless_line(part) if claims else part}"
        if name in RETIRED_FIELDS or key in seen:
            continue
        if claimed and not claims and _covered(name, text, claimed):
            continue
        seen.add(key)
        parts.append(spelled.get(key, part) if claims else part)
    return parts


def one_comment_form(comment: str) -> str:
    """*comment* with one form per field (see the module): a source
    outcome's line given twice kept once, the other lines that are not
    provenance kept as they are."""
    lines = comment.split("\n")
    claimed = _claimed(lines)
    spelled = _spellings(lines)
    seen: set[str] = set()
    kept: list[str] = []
    for line in lines:
        found = _kept(line, claimed, spelled, seen)
        if found is not None:
            kept.append(found)
    return "\n".join(kept)


def _kept(
    line: str,
    claimed: dict[str, list[ParsedClaim]],
    spelled: dict[str, str],
    seen: set[str],
) -> str | None:
    """*line* as :func:`one_comment_form` keeps it, ``None`` when it goes;
    *seen* holds the entries and outcome lines already kept."""
    found = read_provenance_comment_line(line)
    if found is None:
        if read_source_outcome_line(line) is None and not is_claim_line(line):
            return line
        key = classless_line(line)
        if key in seen:
            return None  # a source outcome or claim given twice is kept once
        seen.add(key)
        return spelled.get(key, line)
    parts = _kept_parts(found, claimed, spelled, seen)
    if not parts:
        return None
    return found.with_parts(parts)
