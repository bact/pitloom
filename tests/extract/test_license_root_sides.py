# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The sources that agree with one licence of a record, each listed once.

See also: tests/test_work_growth.py (many sources of one licence).
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from pitloom.core import claim as cm
from pitloom.core.field_conflict import agreeing_of
from pitloom.extract._model_licence_conflict import declared_licences_record


def _claim(value: str, source: str) -> cm.Claim:
    text = (
        f"Source: {source} | Kind: package-file | Asserter: originator"
        f" | Basis: declared | Value: {value}"
    )
    return cm.parse_claim_string(text, field=cm.LICENSE_FIELD).claim


@pytest.mark.parametrize(
    ("listed", "sources", "expected"),
    [
        ((), ["a"], []),
        ((), ["a", "b"], ["b"]),
        ((), ["b", "b"], ["b"]),
        (("b",), ["b"], ["b"]),
        (("b",), ["b", "c"], ["b", "c"]),
    ],
    ids=["same-file", "another", "twice", "listed-before", "one-more"],
)
def test_a_source_that_agrees_is_listed_once(
    listed: tuple[str, ...], sources: list[str], expected: list[str]
) -> None:
    agrees = tuple(one for name in listed for one in agreeing_of(_claim("MIT", name)))
    first = replace(_claim("MIT", "a"), agrees=agrees)
    later = [("MIT", _claim("MIT", name)) for name in sources]
    record = declared_licences_record(
        [("MIT", first), *later, ("ISC", _claim("ISC", "z"))]
    )
    assert record is not None
    (mit,) = [one for one in record.candidates if one.claim.value == "MIT"]
    assert [one.source for one in mit.claim.agrees] == expected
