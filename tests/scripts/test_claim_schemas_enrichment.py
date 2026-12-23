# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The generated schema of an ``enrichment`` record accepts what its
writer writes, names each of its keys, and refuses the old shape and a
claim with no value.

See also: ``tests/scripts/test_claim_schemas_records.py`` (the other
records).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.provenance import build_enrichment_annotation
from pitloom.core.legacy_entry import claims_entry
from tests._enrichment import card_field
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_Statement = dict[str, Any]


def _record() -> _Statement:
    bases = [card_field("base_model", name).claim for name in ("o/a", "o/b")]
    annotation = build_enrichment_annotation(
        "urn:example:e",
        {
            "license": claims_entry(card_field("license", "mit").claim),
            "base_model": claims_entry(*bases),
        },
        spdx3.CreationInfo(),
        "urn:example:a",
    )
    statement: _Statement = json.loads(annotation.statement or "")
    return statement


def test_the_writer_s_record_meets_the_schema_that_names_its_keys() -> None:
    schema, record = cs.schema(cs.ENRICHMENT), _record()
    assert schema["properties"]["schema"]["const"] == record["schema"]
    assert set(schema["properties"]) == set(schema["required"]) == set(record)
    assert cs.meets(cs.ENRICHMENT, record)


_FAULTS: dict[str, Callable[[_Statement], object]] = {
    "word": lambda s: s["field"]["license"].update(asserter="No Body"),
    "no-value": lambda s: s["field"]["license"].pop("value"),
    "no-value-in-list": lambda s: s["field"]["base_model"][1].pop("value"),
    "list-of-one": lambda s: s["field"]["base_model"].pop(),
    "old-key": lambda s: s["field"]["license"].update(before=None),
    "old-shape": lambda s: s.update(changes=[]),
    "no-field": lambda s: s.pop("field"),
    "none-added": lambda s: s["field"].clear(),
    "kind": lambda s: s.update(kind="fields"),
}


@pytest.mark.parametrize("fault", _FAULTS)
def test_a_record_with_one_fault_is_refused(fault: str) -> None:
    record = _record()
    _FAULTS[fault](record)
    assert record != _record()
    assert not cs.meets(cs.ENRICHMENT, record)
