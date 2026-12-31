# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The model config two older Keras layouts write: a ``Sequential`` of Keras 1,
whose ``config`` is the list of its layers, and one of Keras 2 built after it
was made, whose input shape is ``config.build_input_shape``.

See also: tests/extract/ai_model/test_hdf5_parsing.py (the usual layout) and
tests/extract/ai_model/test_keras_config_members.py (``.keras``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import pytest

from pitloom.extract.ai_model._keras_config_parts import HDF5_LAYOUT, ConfigLayout
from pitloom.extract.ai_model.hdf5_config import (
    ConfigProblem,
    parse_model_config_object,
)
from pitloom.extract.ai_model.keras_config import KERAS_LAYOUT
from tests.extract.ai_model.entry_text import stated

#: The first layer as Keras 1.2.2 writes it (``Layer.get_config``), a second.
_FIRST = {
    "class_name": "Dense",
    "config": {"name": "dense_1", "batch_input_shape": [None, 6], "output_dim": 4},
}
_SECOND = {"class_name": "Dense", "config": {"name": "dense_2", "output_dim": 2}}


@dataclass
class _Read:
    """What a model config gives."""

    hyperparameters: dict[str, Any] = field(default_factory=dict)
    inputs: list[dict[str, Any]] = field(default_factory=list)
    properties: dict[str, str] = field(default_factory=dict)
    provenance: dict[str, str] = field(default_factory=dict)
    type_of_model: str | None = None
    name: str | None = None
    problem: ConfigProblem | None = None


def _read(model_config: dict[str, Any], layout: ConfigLayout = HDF5_LAYOUT) -> _Read:
    read = _Read()
    read.type_of_model, read.name, read.problem = parse_model_config_object(
        json.loads(json.dumps(model_config)),
        "m.h5",
        read.hyperparameters,
        read.inputs,
        read.properties,
        read.provenance,
        layout=layout,
    )
    return read


def _sequential(config: object, **beside: object) -> dict[str, Any]:
    return {"class_name": "Sequential", "config": config, **beside}


@pytest.mark.parametrize(
    ("layers", "shape_at"),
    [([_FIRST, _SECOND], 0), ([_SECOND, _FIRST], 1), ([_SECOND], None), ([], None)],
    ids=["first", "second", "no-shape", "no-layer"],
)
def test_a_list_config_is_the_layers(
    layers: list[dict[str, Any]], shape_at: int | None
) -> None:
    read = _read(_sequential(layers))
    assert read.problem is None
    assert (read.type_of_model, read.name) == ("Sequential", None)
    assert read.properties == {"layer_count": str(len(layers))}
    assert not read.hyperparameters
    assert (
        "Location: /@model_config#/config |"
        in (read.provenance["property.layer_count"])
    )
    if shape_at is None:
        assert not read.inputs and "input" not in read.provenance
        return
    assert read.inputs == [{"shape": [None, 6]}]
    assert read.provenance["input"] == stated(
        "m.h5", f"/@model_config#/config/{shape_at}/config/batch_input_shape"
    )


def test_a_layer_of_a_list_config_that_is_no_object_is_named() -> None:
    read = _read(_sequential([_SECOND, "x"]))
    assert read.problem is not None
    assert read.problem.text == "config[1] is not an object"
    assert read.problem.lost == ("inputs",)
    assert read.properties == {"layer_count": "2"}


def test_a_list_config_is_not_what_a_keras_archive_holds() -> None:
    """``.keras`` came with Keras 2.12: its ``config`` is an object."""
    read = _read(_sequential([_FIRST]), KERAS_LAYOUT)
    assert read.problem is not None
    assert read.problem.text == "config.config is not an object"
    assert not read.properties and not read.inputs


@pytest.mark.parametrize(
    ("config", "beside", "shape", "location"),
    [
        ({}, {}, [1, 6], "config/build_input_shape"),
        ({}, {"build_config": {}}, [1, 6], "config/build_input_shape"),
        (
            {},
            {"build_config": {"input_shape": [None, 9]}},
            [None, 9],
            "build_config/input_shape",
        ),
        (
            {"layers": [_FIRST]},
            {},
            [None, 6],
            "config/layers/0/config/batch_input_shape",
        ),
    ],
    ids=["alone", "empty-build-config", "build-config", "layer"],
)
def test_a_built_input_shape_stands_after_the_others(
    config: dict[str, Any], beside: dict[str, Any], shape: list[Any], location: str
) -> None:
    """Keras 2.2.5 and 2.15.0 write ``build_input_shape`` when no layer
    states a shape; 2.15.0 states ``[1, 6]`` for a model called on such an
    array."""
    config = {"name": "m", "layers": [_SECOND], "build_input_shape": [1, 6], **config}
    read = _read(_sequential(config, **beside))
    assert read.problem is None
    assert read.inputs == [{"shape": shape}]
    assert read.provenance["input"] == stated("m.h5", f"/@model_config#/{location}")
    assert not read.hyperparameters


def test_shapes_of_several_inputs_are_kept_as_written() -> None:
    shapes = {"a": [None, 1], "b": [None, 2]}
    assert _read(_sequential({"build_input_shape": shapes})).inputs == [
        {"shape": shapes}
    ]


@pytest.mark.parametrize("value", [None, 6, "x"], ids=["null", "number", "text"])
def test_a_built_shape_that_is_a_scalar_is_no_shape(value: object) -> None:
    read = _read(_sequential({"build_input_shape": value}))
    assert not read.inputs and "input" not in read.provenance
    assert read.hyperparameters == (
        {} if value is None else {"build_input_shape": value}
    )
