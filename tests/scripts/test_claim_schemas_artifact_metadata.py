# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The generated schema of an ``artifact-metadata`` record accepts what
Pitloom writes for a model of each format, names each of its keys, and
refuses the old key names and a scalar that is not text.

See also: ``tests/scripts/test_claim_schemas_records.py`` (the other
records).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._provenance_artifact_metadata import (
    build_source_metadata_annotation,
)
from pitloom.core.ai_metadata import AiModelFormat
from tests._author_routes import CREATED, isolate
from tests._model_fixtures import FORMATS, fixture_path
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_Statement = dict[str, Any]


def _record() -> _Statement:
    """A record with every key: one key dropped for the budget, two left
    out by the reader."""
    annotation = build_source_metadata_annotation(
        "urn:example:m",
        "gguf",
        {"a": "1", "b": ["x", {"y": "z"}], "long": "x" * 900},
        spdx3.CreationInfo(),
        "demo",
        "uuid",
        max_metadata_bytes=500,
        value_types={"a": "integer"},
        left_out=2,
    )
    assert annotation is not None
    statement: _Statement = json.loads(annotation.statement or "")
    return statement


def test_the_writer_s_record_meets_the_schema_that_names_its_keys() -> None:
    schema, record = cs.schema(cs.ARTIFACT_METADATA), _record()
    assert schema["properties"]["schema"]["const"] == record["schema"]
    assert set(schema["properties"]) == set(record)
    assert set(schema["required"]) == {"schema", "kind", "format", "metadata"}
    assert record["truncated_key"] == ["long"]
    assert record["truncated_key_count"] == 3
    assert cs.meets(cs.ARTIFACT_METADATA, record)


@pytest.mark.parametrize("budget", [0, 400])
@pytest.mark.parametrize("fmt", FORMATS)
def test_a_model_of_each_format_has_a_record_that_meets_it(
    fmt: AiModelFormat, budget: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolate(tmp_path, monkeypatch)
    sbom = generate_model_sbom(
        fixture_path(fmt), creation_metadata=CREATED, max_source_metadata_bytes=budget
    )
    found = [
        statement
        for element in json.loads(sbom)["@graph"]
        if element["type"] == "Annotation"
        and (statement := json.loads(element["statement"]))["kind"]
        == "artifact-metadata"
    ]
    assert found or budget
    for statement in found:
        assert cs.meets(cs.ARTIFACT_METADATA, statement), statement


_FAULTS: dict[str, Callable[[_Statement], object]] = {
    "number": lambda s: s["metadata"].update(a=1),
    "number-in-list": lambda s: s["metadata"]["b"].append(1),
    "boolean-in-object": lambda s: s["metadata"]["b"][1].update(y=True),
    "null": lambda s: s["metadata"].update(a=None),
    "no-metadata": lambda s: s.pop("metadata"),
    "no-format": lambda s: s.pop("format"),
    "empty-format": lambda s: s.update(format=""),
    "misspelt-type": lambda s: s["value_type"].update(a="Whole Number"),
    "no-type": lambda s: s["value_type"].clear(),
    "not-truncated": lambda s: s.update(truncated=False),
    "count-alone": lambda s: [s.pop(k) for k in ("truncated", "truncated_key")],
    "keys-alone": lambda s: [s.pop(k) for k in ("truncated", "truncated_key_count")],
    "no-count": lambda s: s.pop("truncated_key_count"),
    "count-of-none": lambda s: s.update(truncated_key_count=0),
    "no-key-named": lambda s: s["truncated_key"].clear(),
    "key-named-twice": lambda s: s["truncated_key"].append("long"),
    "old-key": lambda s: s.update(valueTypes={"a": "integer"}),
    "entry-limit": lambda s: s.update(maxEntries=1000),
    "byte-limit": lambda s: s.update(maxMetadataBytes=500),
    "kind": lambda s: s.update(kind="fields"),
}


@pytest.mark.parametrize("fault", _FAULTS)
def test_a_record_with_one_fault_is_refused(fault: str) -> None:
    record = _record()
    _FAULTS[fault](record)
    assert record != _record()
    assert not cs.meets(cs.ARTIFACT_METADATA, record)


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s["value_type"].update(a="decimal"),
        lambda s: s.pop("truncated_key"),
        lambda s: s["metadata"].clear(),
        lambda s: [s.pop(k) for k in list(s) if k.startswith(("trunc", "value"))],
    ],
    ids=["later-type", "none-named", "all-dropped", "whole"],
)
def test_a_record_the_schema_accepts(change: Callable[[_Statement], object]) -> None:
    record = _record()
    change(record)
    assert record != _record()
    assert cs.meets(cs.ARTIFACT_METADATA, record)
