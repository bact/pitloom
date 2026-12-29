# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One fact written with and without the class of its reason: an earlier
release wrote a reason alone. A merge takes the two as one and keeps the
classed spelling. Only the right class is looked past; another one is
another spelling.

See also: :mod:`pitloom.assemble.spdx3._fragments_comment` (comments),
:mod:`pitloom.assemble.spdx3._fragments_props` and
:mod:`pitloom.assemble.spdx3._fragments_annotations` (statements).
"""

from __future__ import annotations

import json
from typing import Any

from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.internal_error import reraise_internal
from pitloom.core.untrusted_text import escape_display_controls_in_json

__all__ = ["classed_statement", "classless_line", "classless_statement"]

_SEPARATOR = " | "
_SCHEMAS = frozenset(
    {cm.FIELDS_SCHEMA_V2, cm.CONFLICT_SCHEMA, cm.RUN_SCHEMA, ENRICHMENT_SCHEMA_URL}
)


def classless_line(text: str) -> str:
    """*text*, a claim or source outcome string (a field name or a line's
    prefix before it too), less the ``Reason-Class`` of its reason."""
    segments = text.split(_SEPARATOR)
    for segment in segments:
        key, _, reason = segment.partition(": ")
        if key == "Reason":
            own = f"Reason-Class: {cm.reason_class(reason)}"
            return _SEPARATOR.join(part for part in segments if part != own)
    return text


def _classless(value: object, key: str = "") -> object:
    """*value*, of the key *key* of a statement, less each right class."""
    if isinstance(value, list):
        return [_classless(item, key) for item in value]
    if isinstance(value, str):
        return classless_line(value) if key == cm.SOURCE_OUTCOME_KEY else value
    if not isinstance(value, dict):
        return value
    found = {name: _classless(item, name) for name, item in value.items()}
    for beside in ("reason", "no_conclusion"):
        reason = value.get(beside)
        if isinstance(reason, str):
            own = cm.reason_class(reason)
            if own is not None and value.get("reason_class") == own:
                del found["reason_class"]
    return found


def _union(first: Any, second: Any) -> Any:
    """Two values alike but for their classes, with the classes of both."""
    if isinstance(first, dict):
        both = {**second, **first}
        return {
            key: _union(first.get(key, both[key]), second.get(key, both[key]))
            for key in both
        }
    if isinstance(first, list):
        return [_union(one, other) for one, other in zip(first, second, strict=True)]
    if isinstance(first, str):
        return max(first, second, key=len)
    return first


def _statement(text: str) -> dict[str, Any] | None:
    """The statement *text* when it is one of Pitloom's that holds claims."""
    try:
        statement = json.loads(text)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    if not isinstance(statement, dict):
        return None
    schema = statement.get("schema")
    return statement if isinstance(schema, str) and schema in _SCHEMAS else None


def classless_statement(text: str) -> str:
    """*text* as it is compared: a statement that holds claims less each
    right class; any other text as it is."""
    statement = _statement(text)
    if statement is None:
        return text
    return canonical_json(_classless(statement))


def classed_statement(first: str, second: str) -> str | None:
    """The one statement of *first* and *second* when they differ only in
    classes one of them lacks, with the classes of both; else ``None``."""
    one, other = _statement(first), _statement(second)
    if one is None or other is None:
        return None
    if canonical_json(_classless(one)) != canonical_json(_classless(other)):
        return None
    both = _union(one, other)
    for text, statement in ((first, one), (second, other)):
        if canonical_json(both) == canonical_json(statement):
            return text
    return escape_display_controls_in_json(canonical_json(both))
