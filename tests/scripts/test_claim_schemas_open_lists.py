# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""No generated schema holds a closed list a record has to meet.

See also: ``tests/scripts/test_claim_schemas_later_words.py`` (each place of
a word, with one registered later).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.run_settings import APPLIES_TO_WORDS
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path


def _closed(
    schema: object, at: tuple[str, ...] = (), said: bool = True
) -> Iterator[tuple[bool, tuple[str, ...], object]]:
    """Each ``enum``, ``const``, ``pattern`` and ``$ref`` of *schema*:
    whether a record has to meet it (not one under ``if`` or ``not``, nor a
    ``contains`` that may be met by none), its path and its value."""
    if isinstance(schema, list):
        for item in schema:
            yield from _closed(item, at, said)
    if not isinstance(schema, dict):
        return
    for key, value in schema.items():
        if key in ("enum", "const", "pattern", "$ref") and not isinstance(value, dict):
            yield said, (*at, key), value
            continue
        condition = key in ("if", "not")
        condition |= key == "contains" and schema.get("minContains") == 0
        yield from _closed(value, (*at, key), said and not condition)


def _of_a_condition(schema: dict[str, Any]) -> set[str]:
    """The definitions of *schema* that only a condition refers to."""
    refs = [(said, value) for said, path, value in _closed(schema) if "$ref" in path]
    needed = {str(value) for said, value in refs if said}
    return {str(value).rpartition("/")[2] for _, value in refs} - {
        value.rpartition("/")[2] for value in needed
    }


def test_no_schema_holds_a_closed_list_a_record_has_to_meet() -> None:
    registered = {word for words in cm.VOCABULARIES.values() for word in words}
    registered |= {*cm.TECHNIQUES_BY_NAME, *APPLIES_TO_WORDS}
    conditions = 0
    for name in cs.EVERY:
        asked_only = _of_a_condition(cs.schema(name))
        for said, path, value in _closed(cs.schema(name)):
            if path[0] == "$defs" and path[1] in asked_only:
                said = False
            conditions += not said
            if not said or path[-1] == "$ref":
                continue
            assert path[-1] != "enum", (name, path)
            if value is True:  # a flag that is written only when set
                assert path[:-1] == ("properties", "truncated")
            elif path[-1] == "const":
                # Only what identifies the record.
                assert path[:-1] in (("properties", "schema"), ("properties", "kind"))
            elif path[:3] != ("properties", "setting", "properties"):
                # A known setting's value keeps its closed shape, as when read.
                named = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(value)))
                assert not named & registered, (name, path)
    assert conditions > 100
