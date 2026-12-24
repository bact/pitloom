# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Core ML input or output as a feature spec: a value the file leaves
out is left out of the spec; and the names of the properties in an SBOM.

See also: :mod:`pitloom.extract.ai_model._coreml_properties` and
``test_coreml.py`` (the adapter on built files).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.extract.ai_model._coreml_properties import feature_spec
from pitloom.extract.ai_model.formats.coreml_features import CoremlFeature
from tests.fixtures.coreml_build import (
    description,
    feature,
    lfield,
    model,
    multi_array,
)

pytestmark = pytest.mark.platform  # runs the command on a file


@pytest.mark.parametrize(
    ("feature", "expected"),
    [
        (CoremlFeature(), {}),
        (CoremlFeature(short_description="d"), {"description": "d"}),
        (
            CoremlFeature(name="x", type_number=99),
            {"name": "x", "feature_type_field": 99},
        ),
        (
            CoremlFeature(type_name="int64Type", type_number=1),
            {"feature_type": "int64Type", "dtype": "int64"},
        ),
    ],
    ids=["nothing", "no-name", "undeclared-member", "declared-member"],
)
def test_a_feature_spec_holds_only_what_the_file_states(
    feature: CoremlFeature, expected: dict[str, object]
) -> None:
    assert feature_spec(feature) == expected


def test_an_sbom_names_each_property_in_the_singular(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In the provenance and in the preserved metadata alike."""
    state = lfield(6, feature("s", lfield(8, b"")))
    training_input = lfield(50, feature("t", multi_array([2])))
    path, out = tmp_path / "m.mlmodel", tmp_path / "o.json"
    path.write_bytes(
        model(
            description(
                lfield(20, lfield(1, "f") + state), lfield(21, "f"), training_input
            ),
            *(lfield(number, b"") for number in (500, 502, 5000)),
        )
    )
    monkeypatch.setattr(sys, "argv", ["loom", "model", str(path), "-o", str(out)])
    assert __main__.main() == 0
    graph = json.loads(out.read_bytes())["@graph"]
    said = [json.loads(e["statement"]) for e in graph if "statement" in e]
    [preserved] = [s["metadata"] for s in said if s["kind"] == "artifact-metadata"]
    [entries] = [s["field"] for s in said if "field" in s]
    names = {"function", "state", "training_input", "type_member", "undeclared_field"}
    assert names <= preserved.keys()
    assert {f"property.{name}" for name in names} <= entries.keys()
