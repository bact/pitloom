# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a difference between two trees is, for the outcome cases of the
content sweep: one of the classes row 3.4 is ruled to make, on a case of
the group the ruling names, else ``unexplained``.

Each class cites its ruling (:data:`RULINGS`: a row of
``wiring-step-3/pull-requests.md``, PR 3.4, and the section of
``wiring-step-3/limits.md`` behind it). A class is told from the record
alone (its key, its two texts) and the group of the case, never from the
case's id, so a difference of the right shape on the wrong case is
``unexplained``.

See also: ``_cs_outcome_read.py`` (the records), ``_cs_outcome_main.py``.
"""

from __future__ import annotations

import json
import re
from typing import Any

__all__ = ["CLASSES", "RULINGS", "UNEXPLAINED", "classify"]

UNEXPLAINED = "unexplained"
#: Class -> the ruling it is built on.
RULINGS: dict[str, str] = {
    "setting-added": "row 3.4 item 1: the run record lists reader_field_limit "
    "and reader_model_limit, value fixed",
    "outcome-refused": "row 3.4 item 2 (M1 to M8): Outcome refused, Reason "
    "over-reader-model-limit, Note with the limit",
    "outcome-partial": "row 3.4 item 3 (F1 to F10): Outcome partial, Reason "
    "over-reader-field-limit, one record per model file",
    "outcome-failed": "row 3.4 item 4 (E1 to E11 and every other read "
    "failure): Outcome failed, source-malformed or format-unsupported; "
    "E5 to E9 tool-incompatible, Note names the library",
    "code-variant": "row 3.4 item 5: the message code takes the setting as its variant",
    "change-cut": "row 3.4 item 3: Change cut on a kept value cut short",
    "count-not-measured": "row 3.4 item 3 (F7, F10): the parameter count a "
    "not-measured claim with the same reason",
}
CLASSES = (*RULINGS, UNEXPLAINED)

_NOTE = r" \| Note: [^|]+, [A-Za-z]+ limit [0-9]+(; [^|]+, [A-Za-z]+ limit [0-9]+)*"
_HEAD = r"Source: [^|]+ \| Kind: artifact-content"
#: ``Reason-Class``, which a tree before it does not write.
_CLASS = r"( \| Reason-Class: [a-z]+)?"
_REFUSED = re.compile(
    _HEAD + r" \| Outcome: refused \| Reason: over-reader-model-limit" + _CLASS + _NOTE
)
_PARTIAL = re.compile(
    _HEAD + r" \| Outcome: partial \| Reason: over-reader-field-limit" + _CLASS + _NOTE
)
_FAILED = re.compile(
    _HEAD + r" \| Outcome: failed \| Reason: "
    r"((source-malformed|format-unsupported)"
    + _CLASS
    + r"|tool-incompatible"
    + _CLASS
    + r" \| Note: zipfile)"
)
_OUTCOMES = {
    "M": ("outcome-refused", _REFUSED),
    "F": ("outcome-partial", _PARTIAL),
    "E": ("outcome-failed", _FAILED),
    "other": ("outcome-failed", _FAILED),
}
_VARIANTS = {
    "M": "over-cap/reader-model-limit",
    "F": "over-cap/reader-field-limit",
}
_READER_SETTINGS = ("setting/reader_field_limit", "setting/reader_model_limit")
_CHANGE = re.compile(r" \| Change: ([a-z, -]+)")
_NOT_MEASURED = "Basis: not-measured | Reason: over-reader-field-limit"


def _claim(text: str) -> dict[str, Any] | None:
    """A statement's entry *text* as a record, else ``None`` (a comment's)."""
    try:
        parsed = json.loads(text)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _steps(text: str) -> tuple[list[str], str]:
    """The change steps of an entry *text* of either form, and the entry
    without them."""
    record = _claim(text)
    if record is not None:
        steps = record.pop("change", [])
        return list(steps), json.dumps(record, sort_keys=True)
    found = _CHANGE.search(text)
    steps = found.group(1).split(", ") if found else []
    return steps, _CHANGE.sub("", text)


def _is_cut(base: str, head: str) -> bool:
    """Whether *head* is *base* with ``cut`` added as its last change step
    and nothing else moved."""
    before, rest_before = _steps(base)
    after, rest_after = _steps(head)
    return rest_before == rest_after and after == [*before, "cut"]


def _is_not_measured(head: str) -> bool:
    record = _claim(head)
    if record is None:
        return _NOT_MEASURED in head and "Technique: tensor-element-sum" in head
    return (
        record.get("basis") == "not-measured"
        and record.get("reason") == "over-reader-field-limit"
        and record.get("technique") == "tensor-element-sum"
    )


def _entry_class(group: str, key: str, base: str | None, head: str | None) -> str:
    if group != "F" or head is None:
        return UNEXPLAINED
    field = key.rsplit("/", 1)[1]
    if base is None:
        counted = field == "parameter_count#0" and _is_not_measured(head)
        return "count-not-measured" if counted else UNEXPLAINED
    return "change-cut" if _is_cut(base, head) else UNEXPLAINED


def classify(group: str, key: str, base: str | None, head: str | None) -> str:
    """The class of the record *key* that reads *base* on one tree and
    *head* on the other (``None``: no such record there), for a case of
    *group*."""
    if key in _READER_SETTINGS:
        added = base is None and head == "fixed"
        return "setting-added" if added else UNEXPLAINED
    if key.startswith("outcome/") and group in _OUTCOMES and base is None:
        name, shape = _OUTCOMES[group]
        return name if shape.fullmatch(head or "") else UNEXPLAINED
    if key.startswith("line/WARNING: ") and group in _VARIANTS:
        moved = base == "over-cap" and head == _VARIANTS[group]
        return "code-variant" if moved else UNEXPLAINED
    if key.startswith("entry/"):
        return _entry_class(group, key, base, head)
    return UNEXPLAINED
