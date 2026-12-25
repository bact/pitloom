# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schemas refuse a reason class where there is no reason for it.

See also: ``test_claim_schemas_later_words.py`` (the class of each reason).
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.core import claim as cm
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_CLAIM: dict[str, Any] = {
    "asserter": cm.ORIGINATOR,
    "basis": cm.DECLARED,
    "kind": cm.KIND_MANIFEST,
    "source": "pyproject.toml",
}
_CLASS = {"reason_class": "inconclusive"}


def _record(candidate: dict[str, Any], **more: str) -> dict[str, Any]:
    """A conflict record of two passed-over candidates, the first with the
    keys of *candidate*."""
    first = {**_CLAIM, "status": cm.PASSED_OVER, "value": "a", "reason": "near-miss"}
    first["reason_class"] = "inconclusive"
    second = {**first, "value": "b"}
    return {
        "schema": cm.CONFLICT_SCHEMA,
        "kind": cm.CONFLICT_KIND,
        "field": "name",
        "candidate": [{**first, **candidate}, second],
        **more,
    }


def test_a_claim_with_no_reason_takes_no_class() -> None:
    statement: dict[str, Any] = {
        "schema": cm.FIELDS_SCHEMA_V2,
        "kind": cm.FIELDS_KIND,
        "field": {"a": dict(_CLAIM)},
    }
    assert cs.meets(cs.FIELDS, statement)
    statement["field"]["a"].update(_CLASS)
    assert not cs.meets(cs.FIELDS, statement)


@pytest.mark.parametrize(
    ("good", "bad"),
    [
        (_record({}), _record({}, **_CLASS)),
        (_record({}), _record({"reason": None})),
        (
            _record({}, no_conclusion="statement-blocks"),
            _record({}, no_conclusion="statement-blocks", **_CLASS),
        ),
    ],
    ids=["record", "candidate", "conclusion-value"],
)
def test_a_conflict_record_takes_no_class_without_a_reason(
    good: dict[str, Any], bad: dict[str, Any]
) -> None:
    for candidate in bad["candidate"]:
        if candidate.get("reason", "") is None:
            del candidate["reason"]
    assert cs.meets(cs.CONFLICT, good)
    assert not cs.meets(cs.CONFLICT, bad)
