# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A validator of the JSON Schema (draft 2020-12) keywords the claim
schema generator writes, and of no other: a keyword it does not know
raises, so a schema cannot pass by a keyword left unread.

It stands in for a JSON Schema library, which is no declared dependency
of the tests (``working-docs/implementation/claim-schema-generator.md``,
"The validator of the tests").

See also: ``tests/scripts/test_json_schema_subset.py`` (its own tests).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from typing import Any, Final

__all__ = ["ANNOTATIONS", "UnknownKeyword", "keywords", "valid"]

#: Keywords that assert nothing.
ANNOTATIONS: Final = frozenset({"$schema", "$id", "$comment", "$defs", "title"})
#: Keywords read with a neighbour, by its check.
_WITH_NEIGHBOUR: Final = frozenset({"then", "else", "minContains", "maxContains"})

_TYPES: Final[Mapping[str, Callable[[Any], bool]]] = {
    "string": lambda value: isinstance(value, str),
    "object": lambda value: isinstance(value, dict),
    "array": lambda value: isinstance(value, list),
    "integer": lambda value: isinstance(value, int) and not isinstance(value, bool),
}

_Check = Callable[[Any, Any, Mapping[str, Any], Mapping[str, Any]], bool]


class UnknownKeyword(Exception):
    """A schema holds a keyword this validator does not read."""


def _matches(pattern: str, value: str) -> bool:
    """ECMA 262's unanchored search; its ``$`` is the end of the text."""
    if pattern.endswith("$"):
        pattern = pattern[:-1] + r"\Z"
    return re.search(pattern, value) is not None


def _distinct(items: list[Any]) -> bool:
    """No two items are the same JSON value (``1`` is not ``true``)."""
    texts = [json.dumps(item, sort_keys=True) for item in items]
    return len(set(texts)) == len(texts)


def _properties(keyword: Any, value: Any, _schema: Any, root: Any) -> bool:
    return all(
        valid(sub, value[key], root) for key, sub in keyword.items() if key in value
    )


def _additional(keyword: Any, value: Any, schema: Any, root: Any) -> bool:
    extra = [value[key] for key in value if key not in schema.get("properties", {})]
    if keyword is False:
        return not extra
    return all(valid(keyword, item, root) for item in extra)


def _contains(keyword: Any, value: Any, schema: Any, root: Any) -> bool:
    count = sum(valid(keyword, item, root) for item in value)
    least: int = schema.get("minContains", 1)
    most: int = schema.get("maxContains", len(value))
    return least <= count <= most


def _if(keyword: Any, value: Any, schema: Any, root: Any) -> bool:
    branch = "then" if valid(keyword, value, root) else "else"
    return branch not in schema or valid(schema[branch], value, root)


def _dependent(keyword: Any, value: Any, _schema: Any, _root: Any) -> bool:
    return all(
        need in value
        for key, needs in keyword.items()
        if key in value
        for need in needs
    )


def _ref(keyword: Any, value: Any, _schema: Any, root: Any) -> bool:
    prefix = "#/$defs/"
    if not keyword.startswith(prefix):
        raise UnknownKeyword(f"$ref {keyword}")
    return valid(root["$defs"][keyword[len(prefix) :]], value, root)


#: Each keyword with the kind of value it is about (``None``: any) and
#: its check of (the keyword's value, the instance, the schema, the root).
_KEYWORDS: Final[Mapping[str, tuple[str | None, _Check]]] = {
    "type": (None, lambda k, v, s, r: _TYPES[k](v)),
    "const": (None, lambda k, v, s, r: v == k and type(v) is type(k)),
    "enum": (None, lambda k, v, s, r: any(v == e and type(v) is type(e) for e in k)),
    "allOf": (None, lambda k, v, s, r: all(valid(sub, v, r) for sub in k)),
    "anyOf": (None, lambda k, v, s, r: any(valid(sub, v, r) for sub in k)),
    "not": (None, lambda k, v, s, r: not valid(k, v, r)),
    "if": (None, _if),
    "$ref": (None, _ref),
    "pattern": ("string", lambda k, v, s, r: _matches(k, v)),
    "minLength": ("string", lambda k, v, s, r: len(v) >= k),
    "maxLength": ("string", lambda k, v, s, r: len(v) <= k),
    "minimum": ("integer", lambda k, v, s, r: v >= k),
    "required": ("object", lambda k, v, s, r: all(key in v for key in k)),
    "properties": ("object", _properties),
    "additionalProperties": ("object", _additional),
    "propertyNames": ("object", lambda k, v, s, r: all(valid(k, n, r) for n in v)),
    "minProperties": ("object", lambda k, v, s, r: len(v) >= k),
    "dependentRequired": ("object", _dependent),
    "items": ("array", lambda k, v, s, r: all(valid(k, item, r) for item in v)),
    "minItems": ("array", lambda k, v, s, r: len(v) >= k),
    "maxItems": ("array", lambda k, v, s, r: len(v) <= k),
    "uniqueItems": ("array", lambda k, v, s, r: not k or _distinct(v)),
    "contains": ("array", _contains),
}


def keywords() -> frozenset[str]:
    """Every keyword the validator reads."""
    return frozenset(_KEYWORDS) | ANNOTATIONS | _WITH_NEIGHBOUR


def valid(
    schema: Mapping[str, Any], value: object, root: Mapping[str, Any] | None = None
) -> bool:
    """Whether *value* (JSON as Python reads it) meets *schema*; *root*,
    the document a ``$ref`` is looked up in (default: *schema*).

    Raises:
        UnknownKeyword: *schema* holds a keyword that is not read.
    """
    root = schema if root is None else root
    known = keywords()
    for keyword, held in schema.items():
        if keyword not in known:
            raise UnknownKeyword(keyword)
        about, check = _KEYWORDS.get(keyword, (None, None))
        if check is None or (about is not None and not _TYPES[about](value)):
            continue
        if not check(held, value, schema, root):
            return False
    return True
