# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Core ML adapter's parameter count beyond plain ML Programs: an ML
Program with compressed weights, the model types that store no weights,
the ``Type`` member beside undeclared fields, the bound on the numbers kept,
the bound on the functions kept, and the state features and training inputs
as properties.

See also: ``test_coreml.py`` (the adapter's other rules) and
``formats/test_coreml_program_weights.py`` (the walk).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from pitloom.extract.ai_model import coreml
from pitloom.extract.ai_model._coreml_fields import WEIGHTLESS_MODEL_TYPES
from pitloom.extract.ai_model.coreml import read_coreml
from pitloom.extract.ai_model.formats import Limits, coreml_tables
from pitloom.logging_config import CODE_ATTR
from tests.extract.ai_model.formats.protobuf_builders import (
    COREML_FIXTURES,
    const,
    function,
    lfield,
    model,
    program,
    tensor_type,
)
from tests.warning_helpers import logged_warnings

pytestmark = pytest.mark.platform  # files, a memory map

_NOT_READ = "Evidence: not_measured | Reason: weight-reader-missing"
_NUMBERS = {name: number for number, name in coreml_tables.MODEL_TYPES.items()}


def _write(tmp_path: Path, data: bytes, name: str = "m.mlmodel") -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _infos(caplog: pytest.LogCaptureFixture) -> list[tuple[str | None, str]]:
    return [
        (getattr(r, CODE_ATTR, None), r.getMessage())
        for r in caplog.records
        if r.levelno == logging.INFO
    ]


def _fixture(name: str) -> Path:
    path = COREML_FIXTURES / name
    if not path.is_file():
        pytest.skip(f"{name} is not on disk")
    return path


def test_a_plain_ml_program_counts_its_constants(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        meta = read_coreml(_fixture("linear-ml-program.mlmodel"))
    assert meta.parameter_count == 128 * 64 + 128
    assert meta.provenance["parameter_count"] == (
        "Source: linear-ml-program.mlmodel | Field: mlProgram const operations "
        "(val), shapes stated in the model file, weight file not read | "
        "Method: tensor_element_sum"
    )
    assert not _infos(caplog)


@pytest.mark.parametrize(
    "name",
    [
        "linear-ml-program-palettised.mlmodel",
        "linear-ml-program-quantised-ios18.mlmodel",
    ],
)
def test_an_ml_program_with_compressed_weights_has_no_count(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The ``const`` left (the bias, 128) is no count; the line says why,
    once, and names the compressed weights, not the model type."""
    path = _fixture(name)
    with caplog.at_level(logging.INFO):
        meta = read_coreml(path)
    assert meta.parameter_count is None
    assert meta.provenance["parameter_count"] == f"Source: {name} | {_NOT_READ}"
    assert meta.type_of_model == "neural network"
    assert _infos(caplog) == [
        (
            "weight-reader-missing",
            f"FORMAT=coreml FILE={path}: no reader for the compressed weights "
            "of this ML Program; parameter count not measured",
        )
    ]


@pytest.mark.parametrize("name", sorted(WEIGHTLESS_MODEL_TYPES))
def test_a_model_type_that_stores_no_weights_says_nothing(
    name: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = _write(tmp_path, model(lfield(_NUMBERS[name], b"")))
    with caplog.at_level(logging.INFO):
        meta = read_coreml(path)
    assert meta.properties["model_type"] == name  # not vacuous: read as that type
    assert meta.parameter_count is None
    assert "parameter_count" not in meta.provenance
    assert not _infos(caplog)


@pytest.mark.parametrize(
    "name",
    ["scaler", "imputer", "oneHotEncoder", "customModel", "linkedModel", "pipeline"],
)
def test_a_model_type_that_may_store_weights_says_they_are_not_read(
    name: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    assert name not in WEIGHTLESS_MODEL_TYPES
    with caplog.at_level(logging.INFO):
        meta = read_coreml(_write(tmp_path, model(lfield(_NUMBERS[name], b""))))
    assert meta.provenance["parameter_count"] == f"Source: m.mlmodel | {_NOT_READ}"
    assert [code for code, _text in _infos(caplog)] == ["weight-reader-missing"]


def test_the_weightless_types_are_members_of_the_schema() -> None:
    assert WEIGHTLESS_MODEL_TYPES < set(coreml_tables.MODEL_TYPES.values())
    assert "mlProgram" not in WEIGHTLESS_MODEL_TYPES


def test_an_undeclared_field_after_identity_is_listed_not_its_type(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = _write(tmp_path, model(lfield(900, b""), lfield(5000, b"\x08\x01")))
    with caplog.at_level(logging.INFO):
        meta = read_coreml(path)
    assert (meta.type_of_model, meta.properties["model_type"]) == (
        "identity",
        "identity",
    )
    assert json.loads(meta.properties["undeclared_fields"]) == [5000]
    assert "model_type_field" not in meta.properties
    assert meta.provenance["properties.undeclared_fields"] == (
        "Source: m.mlmodel | Field: Model"
    )
    assert not _infos(caplog)


def test_a_file_of_undeclared_fields_only_says_its_weights_are_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """It may be a model type of a later schema (choice B21)."""
    with caplog.at_level(logging.INFO):
        meta = read_coreml(_write(tmp_path, model(lfield(4242, b""))))
    assert meta.properties["model_type_field"] == "4242"
    assert [code for code, _text in _infos(caplog)] == ["weight-reader-missing"]


def test_too_many_type_members_are_cut_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = _write(tmp_path, model(lfield(400, b"") * 1000))
    meta = read_coreml(path)
    assert len(json.loads(meta.properties["type_members"])) == 16
    assert logged_warnings(caplog) == [
        f"FORMAT=coreml FILE={path}: larger than the 16-entry Core-ML-Type-member "
        "cap; later field numbers not listed"
    ]


def test_more_functions_than_the_walk_keeps_leave_the_count_out(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    monkeypatch.setattr(coreml, "COREML_LIMITS", Limits(max_coreml_functions=1))
    block = {"CoreML5": const(tensor_type(4))}
    path = _write(
        tmp_path, model(program({"a": function(block), "b": function(block)}))
    )
    meta = read_coreml(path)
    assert meta.parameter_count is None
    assert meta.provenance["parameter_count"] == (
        "Source: m.mlmodel | Evidence: not_measured | Reason: over-cap"
    )
    assert logged_warnings(caplog) == [
        f"FORMAT=coreml FILE={path}: larger than the 1-item ML-Program-function cap; "
        "parameter count not recorded"
    ]


def test_states_are_properties_with_their_field(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        meta = read_coreml(_fixture("stateful-ml-program.mlmodel"))
    assert json.loads(meta.properties["states"]) == [
        {
            "dtype": "float16",
            "feature_type": "stateType",
            "name": "acc",
            "shape": [1, 4],
        }
    ]
    assert meta.provenance["properties.states"] == (
        "Source: stateful-ml-program.mlmodel | Field: description.state"
    )
    assert "states" not in json.dumps(meta.inputs)


def test_training_inputs_are_properties_with_their_field() -> None:
    meta = read_coreml(_fixture("updatable-nn.mlmodel"))
    assert meta.properties["is_updatable"] == "true"
    assert [f["name"] for f in json.loads(meta.properties["training_inputs"])] == [
        "x",
        "y_true",
    ]
    assert meta.provenance["properties.training_inputs"] == (
        "Source: updatable-nn.mlmodel | Field: description.trainingInput"
    )
