# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Direct unit tests for the lower-level ``pitloom.extract.ai_model.hdf5`` parsing
helpers: ``extract_input_from_layers``,
``parse_model_config``, and ``parse_training_config``.

See also: test_hdf5_attr_decode.py (``_decode_h5_attr``),
test_hdf5_mocked.py (tests for ``read_hdf5()`` against a mocked ``h5py``
file, exercising these helpers through the full pipeline) and
test_hdf5_integration.py (tests against a real HDF5 fixture file).
"""

# pylint: disable=missing-function-docstring
# pylint: disable=use-implicit-booleaness-not-comparison

from __future__ import annotations

import json as _json
import pickle
from typing import Any

import pytest

from pitloom.core.source_metadata import source_metadata
from pitloom.extract.ai_model import keras_training_config
from pitloom.extract.ai_model._keras_config_parts import (
    ConfigShapeError,
    extract_input_from_layers,
)
from pitloom.extract.ai_model.hdf5_config import parse_model_config
from pitloom.extract.ai_model.keras_training_config import parse_training_config
from tests.extract.ai_model.entry_text import stated

# ---------------------------------------------------------------------------
# extract_input_from_layers -- direct unit tests
# ---------------------------------------------------------------------------


def test_extract_input_from_layers_non_input_layer_build_config() -> None:
    # A non-InputLayer entry with a build_config.input_shape is used as a
    # fallback source for the input shape.
    layers = [{"class_name": "Dense", "build_config": {"input_shape": [None, 32]}}]
    prov: dict[str, str] = {}
    inputs = extract_input_from_layers(layers, "model.h5", prov)
    assert inputs == [{"shape": [None, 32]}]
    assert prov["input"] == stated(
        "model.h5", "/@model_config#/config/layers/0/build_config/input_shape"
    )


def test_extract_input_from_layers_skips_unmatching_then_matches() -> None:
    # First layer (Dense, no build_config) yields nothing; loop continues to
    # the second layer (InputLayer) which does.
    layers = [
        {"class_name": "Dense"},
        {"class_name": "InputLayer", "config": {"batch_shape": [None, 10]}},
    ]
    prov: dict[str, str] = {}
    inputs = extract_input_from_layers(layers, "model.h5", prov)
    assert inputs == [{"shape": [None, 10]}]
    # the index the reader used, not a selection by class
    assert prov["input"] == stated(
        "model.h5", "/@model_config#/config/layers/1/config/batch_shape"
    )


def test_extract_input_from_layers_input_layer_missing_batch_shape_continues() -> None:
    # An InputLayer entry with no config.batch_shape yields nothing from
    # that layer; the loop continues to the next layer instead of stopping.
    layers = [
        {"class_name": "InputLayer", "config": {}},
        {"class_name": "Dense", "build_config": {"input_shape": [None, 16]}},
    ]
    prov: dict[str, str] = {}
    inputs = extract_input_from_layers(layers, "model.h5", prov)
    assert inputs == [{"shape": [None, 16]}]
    assert prov["input"] == stated(
        "model.h5", "/@model_config#/config/layers/1/build_config/input_shape"
    )


@pytest.mark.parametrize(
    ("layer", "shape", "at"),
    [
        (("InputLayer", {"batch_input_shape": [None, 3]}, None), 3, "config"),
        (("Dense", {"batch_input_shape": [None, 3]}, None), 3, "config"),
        # Keras 3 loads the old key over its own, and builds from the config.
        (
            ("InputLayer", {"batch_shape": [None, 9], "batch_input_shape": [None, 3]}),
            *(3, "config"),
        ),
        (("Dense", {"batch_input_shape": [None, 3]}, [None, 9]), 3, "config"),
        # An unknown rank is null: the next place, then the next layer.
        (("InputLayer", {"batch_input_shape": None, "batch_shape": [None, 9]}), 9, ""),
        (("Dense", {"batch_input_shape": None}, [None, 9]), 9, "build_config"),
        (("InputLayer", {"batch_input_shape": None}), None, ""),
        # A Dense's batch_shape is no key of Keras's; a nested Sequential of
        # Keras 1 has a list as config.
        (("Dense", {"batch_shape": [None, 9]}), None, ""),
        (("Sequential", [{"class_name": "Dense"}], [None, 9]), 9, "build_config"),
        (("Sequential", [{"class_name": "Dense"}]), None, ""),
    ],
    ids=[
        *("input-layer", "first-layer", "both-input", "both-built"),
        *("null-then-own", "null-then-built", "null", "not-a-key"),
        *("nested-built", "nested"),
    ],
)
def test_the_input_shape_as_keras_1_and_2_write_it(
    layer: tuple[Any, ...], shape: int | None, at: str
) -> None:
    """``batch_input_shape``: Keras 1.2.2, 2.2.5 and 2.15.0 write it in
    ``Layer.get_config`` and ``InputLayer.get_config``."""
    name, config, *built = layer
    entry = {"class_name": name, "config": config}
    if built and built[0] is not None:
        entry["build_config"] = {"input_shape": built[0]}
    prov: dict[str, str] = {}
    inputs = extract_input_from_layers([{"class_name": "X"}, entry], "model.h5", prov)
    assert inputs == ([] if shape is None else [{"shape": [None, shape]}])
    key = {
        "config": "config/batch_input_shape",
        "build_config": "build_config/input_shape",
        "": "config/batch_shape",
    }[at]
    location = f"/@model_config#/config/layers/1/{key}"
    assert prov == ({} if shape is None else {"input": stated("model.h5", location)})


def test_extract_input_from_layers_no_match_returns_empty() -> None:
    layers = [{"class_name": "Dense"}, {"class_name": "Activation"}]
    prov: dict[str, str] = {}
    inputs = extract_input_from_layers(layers, "model.h5", prov)
    assert inputs == []
    assert not prov


# ---------------------------------------------------------------------------
# parse_model_config -- direct unit tests
# ---------------------------------------------------------------------------


def test_parse_model_config_no_class_name_skips_provenance() -> None:
    hyperparameters: dict[str, Any] = {}
    inputs: list[dict[str, Any]] = []
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}
    raw = _json.dumps({"config": {"name": "my_model"}})

    type_of_model, name, problem = parse_model_config(
        raw, "m.h5", hyperparameters, inputs, properties, provenance
    )

    assert type_of_model is None
    assert name == "my_model"
    assert problem is None
    assert "type_of_model" not in provenance


def test_parse_model_config_no_name_skips_name_provenance() -> None:
    hyperparameters: dict[str, Any] = {}
    inputs: list[dict[str, Any]] = []
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}
    raw = _json.dumps({"class_name": "Sequential", "config": {"trainable": True}})

    type_of_model, name, problem = parse_model_config(
        raw, "m.h5", hyperparameters, inputs, properties, provenance
    )

    assert type_of_model == "Sequential"
    assert name is None
    assert problem is None
    assert "name" not in provenance


@pytest.mark.parametrize(
    ("config", "field"),
    [
        ({"name": "m", "model_name": "other"}, "name"),
        ({"model_name": "m"}, "model_name"),
        ({"name": "", "model_name": "m"}, "model_name"),
    ],
    ids=["name", "model-name", "blank-name"],
)
def test_parse_model_config_name_provenance_cites_its_field(
    config: dict[str, str], field: str
) -> None:
    """A name from ``model_name`` is not cited as ``config.name``."""
    provenance: dict[str, str] = {}
    raw = _json.dumps({"class_name": "Sequential", "config": config})
    _, name, _ = parse_model_config(raw, "m.h5", {}, [], {}, provenance)
    assert name == "m"
    assert provenance["name"] == stated("m.h5", f"/@model_config#/config/{field}")


def test_parse_model_config_config_not_a_dict_is_a_problem() -> None:
    # A malformed model_config where "config" isn't a dict must not raise:
    # what was read before it is kept and the problem is returned.
    hyperparameters: dict[str, Any] = {}
    inputs: list[dict[str, Any]] = []
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}
    raw = _json.dumps({"class_name": "Sequential", "config": "not-a-dict"})

    type_of_model, name, problem = parse_model_config(
        raw, "m.h5", hyperparameters, inputs, properties, provenance
    )

    assert type_of_model == "Sequential"
    assert name is None
    assert problem is not None
    assert problem.text == "model_config.config is not an object"
    assert problem.lost == (
        "name",
        "hyperparameters",
        "inputs",
        "properties.layer_count",
    )
    assert hyperparameters == {}


def test_parse_model_config_top_level_build_config_fallback() -> None:
    # No layers give a shape (there are none), so the top-level
    # build_config.input_shape is used as a fallback.
    hyperparameters: dict[str, Any] = {}
    inputs: list[dict[str, Any]] = []
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}
    raw = _json.dumps(
        {
            "class_name": "Sequential",
            "config": {"name": "m"},
            "build_config": {"input_shape": [None, 4]},
        }
    )

    parse_model_config(raw, "m.h5", hyperparameters, inputs, properties, provenance)

    assert inputs == [{"shape": [None, 4]}]
    assert provenance["input"] == stated(
        "m.h5", "/@model_config#/build_config/input_shape"
    )


def test_parse_model_config_invalid_json_returns_the_problem() -> None:
    hyperparameters: dict[str, Any] = {}
    inputs: list[dict[str, Any]] = []
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}

    type_of_model, name, problem = parse_model_config(
        "not valid json",
        "m.h5",
        hyperparameters,
        inputs,
        properties,
        provenance,
    )

    assert type_of_model is None
    assert name is None
    assert problem is not None and "not valid JSON" in problem.text
    assert provenance == {}


# ---------------------------------------------------------------------------
# parse_training_config -- direct unit tests
# ---------------------------------------------------------------------------


def test_parse_training_config_empty_dict_populates_nothing() -> None:
    # No optimizer/loss/metrics keys at all -- every guard's false branch.
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}

    parse_training_config(_json.dumps({}), "m.h5", properties, provenance)

    assert properties == {}
    assert provenance == {}


@pytest.mark.parametrize(
    ("value", "text", "kind"),
    [
        ({"out": "mse", "a": "x"}, '{"a":"x","out":"mse"}', None),
        (["mse", "mae"], '["mse","mae"]', None),
        (True, "true", "boolean"),
        (1e-7, "1e-7", "float"),
        (2**60, "1152921504606846976", "integer"),
        ("mse", "mse", None),
        (None, None, None),
    ],
    ids=["dict", "list", "bool", "float", "int", "str", "null"],
)
@pytest.mark.parametrize("key", ["loss", "metrics"])
def test_parse_training_config_loss_and_metrics_spelling(
    key: str, value: Any, text: str | None, kind: str | None
) -> None:
    """``properties`` holds the shared scalar text or a collection's JSON
    text; the annotation gets the value typed, or the collection itself."""
    properties: dict[str, str] = {}
    natives: dict[str, Any] = {}
    parse_training_config(_json.dumps({key: value}), "S", properties, {}, natives)
    assert properties.get(key) == text
    raw = source_metadata(properties, natives)
    expected = value if isinstance(value, (list, dict)) else text
    assert raw["raw_metadata"].get(key) == expected
    assert raw["raw_metadata_types"].get(key) == kind


def test_parse_training_config_optimizer_without_class_name() -> None:
    # optimizer is a dict but has no (or an empty) class_name.
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}
    raw = _json.dumps({"optimizer": {}})

    parse_training_config(raw, "m.h5", properties, provenance)

    assert "optimizer" not in properties


# ---------------------------------------------------------------------------
# Emission order -- the provenance comment lists fields in insertion order, so
# a valid model's SBOM stays byte-identical
# ---------------------------------------------------------------------------

_KERAS_MODEL = _json.dumps(
    {
        "class_name": "Sequential",
        "config": {
            "name": "seq",
            "trainable": True,
            "layers": [{"class_name": "InputLayer", "config": {"batch_shape": [1]}}],
        },
    }
)
_KERAS_TRAINING = _json.dumps(
    {
        "loss": "mse",
        "metrics": ["accuracy"],
        "optimizer_config": {"class_name": "Adam"},
    }
)


def test_a_valid_config_records_its_fields_in_the_established_order() -> None:
    hyper: dict[str, Any] = {}
    props: dict[str, str] = {}
    prov: dict[str, str] = {}
    parse_model_config(_KERAS_MODEL, "S", hyper, [], props, prov)
    parse_training_config(_KERAS_TRAINING, "S", props, prov)
    assert list(prov) == [
        "type_of_model",
        "name",
        "property.layer_count",
        "input",
        "hyperparameter.trainable",
        "property.optimizer",
        "property.loss",
        "property.metrics",
    ]
    assert list(props) == ["layer_count", "optimizer", "loss", "metrics"]


def test_a_bad_part_keeps_what_follows_it_in_the_same_order() -> None:
    """The layers, then the optimizer, are read first so the order holds; a
    problem in either must not lose the fields read after it."""
    hyper: dict[str, Any] = {}
    props: dict[str, str] = {}
    prov: dict[str, str] = {}
    *_, problem = parse_model_config(
        '{"class_name": "S", "config": {"units": 2, "layers": [1]}}',
        "S",
        hyper,
        [],
        props,
        prov,
    )
    assert problem is not None and hyper == {"units": 2}
    assert list(prov) == [
        "type_of_model",
        "property.layer_count",
        "hyperparameter.units",
    ]
    problem = parse_training_config(
        '{"loss": "mse", "metrics": ["a"], "optimizer": 5}', "S", props, prov
    )
    assert problem is not None and problem.lost == ("properties.optimizer",)
    assert list(props) == ["layer_count", "loss", "metrics"]


@pytest.mark.parametrize(
    ("optimizer", "lost"),
    [
        ({"class_name": "Adam"}, ("properties.metrics",)),
        (5, ("properties.optimizer", "properties.metrics")),
    ],
    ids=["optimizer-ok", "optimizer-bad"],
)
def test_metrics_too_deep_to_serialise_is_a_problem_not_a_crash(
    optimizer: Any, lost: tuple[str, ...], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A collection the parser held but the serialiser's stack cannot is
    left out, named in the problem with any optimizer problem; the loss
    is kept."""

    def too_deep(value: object) -> str:
        raise RecursionError

    monkeypatch.setattr(keras_training_config, "canonical_json_of_read", too_deep)
    props: dict[str, str] = {}
    prov: dict[str, str] = {}
    raw = _json.dumps({"loss": "mse", "metrics": ["a"], "optimizer": optimizer})
    problem = parse_training_config(raw, "S", props, prov)
    assert problem is not None and problem.lost == lost
    assert problem.text.endswith("training_config.metrics is nested too deeply")
    assert problem.text.count(";") == len(lost) - 1
    assert props["loss"] == "mse" and "metrics" not in props
    assert "property.metrics" not in prov


def test_a_config_shape_error_survives_pickling() -> None:
    """The error keeps its part and reason across a process boundary (a
    worker of a parallel run reports it to its parent)."""
    error = ConfigShapeError("model_config.config", "is not an object")
    copy = pickle.loads(pickle.dumps(error))  # nosec B301: our own object
    assert (copy.part, copy.reason, str(copy)) == (
        "model_config.config",
        "is not an object",
        "model_config.config is not an object",
    )
