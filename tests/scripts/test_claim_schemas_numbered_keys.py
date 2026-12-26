# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``resolution`` and ``expansion`` in every schema that holds a claim: an
object by the number of the operand, refused in each shape the reader of a
claim record reports.

See also: tests/core/claim/test_numbered_keys.py (the reader).
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.core import claim as cm
from tests.scripts import _claim_schemas as cs
from tests.scripts.test_claim_schemas_later_words import (
    _CLAIM,
    _conflict,
    _enrichment,
    _fields,
    _run,
)

pytestmark = pytest.mark.platform  # it loads a script by its path

_GOOD: dict[str, Any] = {
    "one": {"1": "a"},
    "sparse": {"2": "b", "10": "j", "999999": "z"},
}
_BAD: dict[str, Any] = {
    "empty": {},
    "list": ["a"],
    "empty-list": [],
    "string": "a",
    "null": None,
    "zero": {"0": "a"},
    "leading-zero": {"01": "a"},
    "word": {"x": "a"},
    "no-key": {"": "a"},
    "line-feed": {"1\n": "a"},
    "part": {"1a": "a"},
    "seven-digits": {"1234567": "a"},
    "one-good-one-bad": {"1": "a", "0": "b"},
    "number": {"1": 1},
    "null-value": {"1": None},
    "empty-value": {"1": ""},
}


def _statement(name: str, key: str, value: object) -> dict[str, Any]:
    """A sound statement of the schema *name*, *key* of its claim *value*."""
    claim = {**_CLAIM, key: value}
    if name == cs.ENRICHMENT:
        return _enrichment(claim)
    if name == cs.RUN:
        return _run(claim)
    if name == cs.CONFLICT:
        statement = _conflict()
        statement["candidate"][0][key] = value
        return statement
    return {**_fields(), "field": {"a": claim}}


@pytest.mark.parametrize("key", ["resolution", "expansion"])
@pytest.mark.parametrize("name", [cs.FIELDS, cs.CONFLICT, cs.ENRICHMENT, cs.RUN])
def test_the_schema_accepts_what_the_reader_reads_whole(name: str, key: str) -> None:
    for shape, value in {**_GOOD, **_BAD}.items():
        good = shape in _GOOD
        problems = cm.parse_claim_record({key: value}, field="f").problems
        assert (not problems) == good, shape
        assert cs.meets(name, _statement(name, key, value)) == good, shape


def test_every_schema_that_holds_a_claim_is_tried() -> None:
    holds = {
        name
        for name in cs.EVERY
        if '"resolution"' in str(cs.schema(name)).replace("'", '"')
    }
    assert holds == {cs.FIELDS, cs.CONFLICT, cs.ENRICHMENT, cs.RUN}
