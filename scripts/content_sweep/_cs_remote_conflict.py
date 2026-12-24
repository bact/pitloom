# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the remote-route sweep for the conflict record of a base
model: ``conflict/1`` as ``conflict/2``, its rule on the entry kept, and the
``Note`` of a relation to a base model that is not linked.

The record of the second form says more: which base model a relation is of
and by which rule a candidate was passed over (each in its ``note``), and
who agrees with a candidate (``agrees``). Every statement of the first form
is in it, by its value and its source, and nothing else is.

See also: ``_cs_conflict_form.py`` (the record of a project's field),
``_cs_remote_classify.py`` (the compare).
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from _cs_conflict_form import names_the_rule
from _cs_project_rules import UNEXPLAINED
from _cs_segments import segments

__all__ = [
    "CONFLICT_PART",
    "CONFLICT_RECORD",
    "CONFLICT_RULE",
    "CONFLICT_RULINGS",
    "UNLINKED_NOTE",
    "ruled",
    "same_base_conflict",
]

#: Where the records keep a conflict statement, whole.
CONFLICT_PART = "statement.conflict"
CONFLICT_RECORD = "conflict-record-2"
CONFLICT_RULE = "conflict-rule"
UNLINKED_NOTE = "unlinked-base-note"
_PLAN = "step 8 plan, wiring-step-8/base-model-conflicts-as-built.md"
CONFLICT_RULINGS = {
    CONFLICT_RECORD: f"{_PLAN}: each statement of the first form in the second",
    CONFLICT_RULE: f"{_PLAN}: the entry kept names the rule of its record",
    UNLINKED_NOTE: f"{_PLAN}: the note names a relation to a base not linked",
}
#: The rules a base model can be kept by; ``no-rule`` is on no entry.
_RULES = ("basis-order", "source-order", "strength")
_NO_RULE = "no-rule"
_RELATION = "base_model_relation"
#: An asserter -> each ``role`` the first form had for it.
_ROLES = {
    "originator": ("declared",),
    "other-party": ("declared", "externalReported"),
    "sbom-author": ("declared", "sbomAuthorSupplied"),
    "sbom-tool": ("detected",),
}
#: The facets of a candidate that its claim string in the first form lacks.
_OWN = ("agrees", "note", "rule", "slot", "status", "value", "value_type")
_UNLINKED_RE = re.compile(r"\S.* of the base model .+, which is not linked")
_ENTRY_PARTS = ("statement.field", "comment.v2")


def _claim(source: str) -> dict[str, str]:
    return {key.lower(): value for key, sep, value in segments(source) if sep}


def _is_of(old: Mapping[str, Any], new: Mapping[str, Any], rule: object) -> bool:
    """Whether the candidate *new* of a record by *rule* is the statement
    *old*: its value (no base model is ``[]``), its role, and each facet of
    its source, with what its note said and its rule."""
    said = _claim(str(old.get("source", "")))
    held = {
        key: ", ".join(value) if isinstance(value, list) else value
        for key, value in new.items()
        if key not in _OWN
    }
    note, own = said.pop("note", ""), said.pop("rule", None)
    said.pop("value", None)
    return (
        new.get("value") == (old.get("value") or "[]")
        and old.get("role") in _ROLES.get(str(new.get("asserter")), ())
        and said == held
        and note in str(new.get("note", ""))
        and _named_rule(new, own, rule)
    )


def _stands(field: str, said: Mapping[str, Any]) -> bool:
    """Whether the record *said* names one rule, and gives the slot of
    *field* to the candidates it keeps alone."""
    rule = said.get("rule")
    if not isinstance(rule, dict) or list(rule) != [field]:
        return False
    return rule[field] in (*_RULES, _NO_RULE) and all(
        c.get("slot") == (field if _kept(c) else None) for c in said["candidate"]
    )


def _kept(candidate: Mapping[str, Any]) -> bool:
    return candidate.get("status") != "passed-over"


def _named_rule(candidate: Mapping[str, Any], own: str | None, rule: object) -> bool:
    """Whether *candidate* names the rule it had (*own*), else, when it is
    kept by one, the *rule* of its record."""
    of_record = rule if _kept(candidate) and rule != _NO_RULE else None
    return candidate.get("rule") == (own or of_record)


def same_base_conflict(one: Any, two: Any) -> bool:
    """Whether the ``conflict/2`` statement *two* says what the
    ``conflict/1`` one *one* does: each statement is a candidate or agrees
    with one, and each candidate was a statement, but for the relation a card
    or a caller declares, which the first form left out."""
    if not (isinstance(one, dict) and isinstance(two, dict)):
        return False
    old, new = one.get("candidates"), two.get("candidate")
    if not (isinstance(old, list) and isinstance(new, list)):
        return False
    field = str(one.get("field"))
    if field != two.get("field") or not _stands(field, two):
        return False
    left, rule = list(new), two["rule"][field]
    agreeing = {str(other.get("source")) for c in new for other in c.get("agrees", ())}
    for candidate in old:
        found = next((c for c in left if _is_of(candidate, c, rule)), None)
        source = _claim(str(candidate.get("source", ""))).get("source")
        if found is not None:
            left.remove(found)
        elif source not in agreeing:
            return False
    return all(field == _RELATION and c.get("basis") == "declared" for c in left)


def _without_note(entry: Any) -> Any:
    """*entry*, a claim's record, a list of them or a claim string, with no
    ``Note`` of a relation to a base model that is not linked."""
    if isinstance(entry, list):
        return [_without_note(one) for one in entry]
    if isinstance(entry, dict) and _UNLINKED_RE.fullmatch(str(entry.get("note"))):
        return {key: value for key, value in entry.items() if key != "note"}
    if isinstance(entry, str):
        start, sep, note = entry.rpartition(" | Note: ")
        return start if sep and _UNLINKED_RE.fullmatch(note) else entry
    return entry


def _loaded(text: str | None) -> Any:
    try:
        return json.loads(text or "null")
    except ValueError:
        return text


def ruled(compare: Any, key: tuple[str, str, str]) -> bool:
    """Class the difference at *key* of *compare* (a run's base and head
    records) where it is one of this module's; ``False`` otherwise."""
    one, two = _loaded(compare.base.get(key)), _loaded(compare.head.get(key))
    if key[1] == CONFLICT_PART:
        same = same_base_conflict(one, two)
        compare.add(CONFLICT_RECORD if same else UNEXPLAINED, key, "conflict record")
        return True
    if key[1] in _ENTRY_PARTS and names_the_rule(one, two, _RULES):
        compare.add(CONFLICT_RULE, key, "the rule the value was kept by")
        return True
    of_relation = key[1] in _ENTRY_PARTS and key[2] == _RELATION
    if of_relation and one != two and _without_note(two) == one:
        compare.add(UNLINKED_NOTE, key, "the relation to a base not linked")
        return True
    return False
