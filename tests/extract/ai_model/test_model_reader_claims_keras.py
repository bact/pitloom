# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of the HDF5 and Keras readers (wiring step 3): each
site carries the facets of ``claims.md`` while its entry stays today's
string.

The ``*_entries`` tests pin today's strings and read no claim, so they
pass on the tree before the conversion as well; the ``*_facets`` tests
read the claims through a spy (:mod:`tests.extract.ai_model.claim_spy`),
so a wiring slip that keeps the string (a technique or a location
dropped) fails them.

See also: tests/extract/ai_model/test_model_reader_claims_formats.py (the
other formats), test_model_reader_claims.py (GGUF).
"""

from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.ai_model.hdf5 import read_hdf5
from pitloom.extract.ai_model.hdf5_config import ConfigShapeError
from tests.extract.ai_model._keras_helpers import ADAM, META, read
from tests.extract.ai_model.claim_spy import COUNTED, row, spy_claims, written

pytestmark = pytest.mark.platform  # model files written and read

_H, _K = "m.h5", "m.keras"

#: A model config reaching K1 (an ``InputLayer`` that is not the first
#: layer), K3a to K3c and K4 (one key needing the pointer's escapes).
_MODEL: dict[str, Any] = {
    "class_name": "Sequential",
    "config": {
        "name": "m",
        "a/b~c": 1,
        "layers": [
            {"class_name": "Dense"},
            {"class_name": "InputLayer", "config": {"batch_shape": [None, 3]}},
        ],
    },
}
#: K2: the shape of a layer that is no ``InputLayer``; the name under
#: ``model_name``.
_BUILT: dict[str, Any] = {
    "config": {
        "model_name": "mm",
        "layers": [
            {"class_name": "InputLayer", "config": {}},
            {"class_name": "Dense", "build_config": {"input_shape": [None, 4]}},
        ],
    },
}
#: K3d: no layer states a shape; the model's own ``build_config`` does.
_TOP: dict[str, Any] = {
    "class_name": "Functional",
    "config": {},
    "build_config": {"input_shape": [None, 5]},
}
_TRAINING = {"optimizer_config": {"class_name": "Adam"}, "loss": "mse", "metrics": [1]}
_OPTIMIZER = {"optimizer": {"class_name": "SGD"}}


def _hdf5(tmp_path: Path, **attrs: Any) -> AiModelMetadata:
    h5py = pytest.importorskip("h5py")
    path = tmp_path / _H
    with h5py.File(path, "w") as hf:
        for name, value in attrs.items():
            text = value if isinstance(value, str) else json.dumps(value)
            hf.attrs[name] = text
    return read_hdf5(path)


def _entry(label: str, text: str) -> str:
    return f"Source: {label} | Field: {text}"


#: Per case: the root attributes, today's ``Field`` text per field, and the
#: location of each field's claim.
_HDF5_CASES: dict[str, tuple[dict[str, Any], dict[str, tuple[str, str]]]] = {
    "model": (
        {"model_config": _MODEL, "backend": "tensorflow", "keras_version": "2.1"},
        {
            "type_of_model": ("model_config.class_name", "/@model_config#/class_name"),
            "name": ("model_config.config.name", "/@model_config#/config/name"),
            "hyperparameters.a/b~c": (
                "model_config.config.a/b~c",
                "/@model_config#/config/a~1b~0c",
            ),
            "inputs": (
                "model_config.config.layers[InputLayer].config.batch_shape",
                "/@model_config#/config/layers/1/config/batch_shape",
            ),
            "properties.backend": ("backend attribute", "/@backend"),
        },
    ),
    "built": (
        {"model_config": _BUILT},
        {
            "name": (
                "model_config.config.model_name",
                "/@model_config#/config/model_name",
            ),
            # The key is no skipped one: a hyperparameter too, as before.
            "hyperparameters.model_name": (
                "model_config.config.model_name",
                "/@model_config#/config/model_name",
            ),
            "inputs": (
                "model_config.config.layers[1].build_config.input_shape",
                "/@model_config#/config/layers/1/build_config/input_shape",
            ),
        },
    ),
    "top": (
        {"model_config": _TOP},
        {
            "type_of_model": ("model_config.class_name", "/@model_config#/class_name"),
            "inputs": (
                "model_config.build_config.input_shape",
                "/@model_config#/build_config/input_shape",
            ),
        },
    ),
    "training": (
        {"training_config": _TRAINING},
        {
            "properties.optimizer": (
                "training_config.optimizer_config.class_name",
                "/@training_config#/optimizer_config/class_name",
            ),
            "properties.loss": ("training_config.loss", "/@training_config#/loss"),
            "properties.metrics": (
                "training_config.metrics",
                "/@training_config#/metrics",
            ),
        },
    ),
    "optimizer": (
        {"training_config": _OPTIMIZER},
        {
            "properties.optimizer": (
                "training_config.optimizer.class_name",
                "/@training_config#/optimizer/class_name",
            )
        },
    ),
}
_COUNT_TEXT = "model_config.config.layers (count)"
_RAW_TEXT = "model_config attribute (unparsed)"


@pytest.mark.parametrize("case", sorted(_HDF5_CASES))
def test_the_hdf5_entries(tmp_path: Path, case: str) -> None:
    """Today's strings of H3, K1 to K4, KT1 and KT2, and of H1 and H2, which
    get no claim."""
    attrs, fields = _HDF5_CASES[case]
    provenance = _hdf5(tmp_path, **attrs).provenance
    expected = {field: _entry(_H, text) for field, (text, _) in fields.items()}
    if "model_config" in attrs and case != "top":
        expected["properties.layer_count"] = _entry(_H, _COUNT_TEXT)
    if case == "model":
        expected["framework_version"] = _entry(_H, "keras_version attribute")
        expected["format_version"] = _entry(
            _H, "keras_version attribute (major version)"
        )
    assert provenance == expected


@pytest.mark.parametrize("case", sorted(_HDF5_CASES))
def test_the_hdf5_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """Each claim is read at the address of its value: the attribute, ``#``
    and a JSON Pointer with the index of the layer used; the layer count is
    Pitloom's own (``element-count``); the two version entries have no
    claim."""
    attrs, fields = _HDF5_CASES[case]
    seen = spy_claims(monkeypatch)
    _hdf5(tmp_path, **attrs)
    for field, (_, location) in fields.items():
        assert written(seen, field) == [row(field, _H, location)], field
    counted = [
        row("properties.layer_count", _H, "/@model_config#/config/layers", *COUNTED)
    ]
    reached = "model_config" in attrs and case != "top"
    assert written(seen, "properties.layer_count") == (counted if reached else [])
    assert not written(seen, "framework_version")
    assert not written(seen, "format_version")
    assert len(seen) == len(fields) + reached


_RAW_CASES = pytest.mark.parametrize(
    ("raw", "kinds"), [("not json", ()), ("x" * 501, ("cut",))], ids=["whole", "cut"]
)
_RAW_FIELD = "properties.model_config_raw"


@_RAW_CASES
def test_the_raw_config_entries(
    tmp_path: Path, raw: str, kinds: tuple[str, ...]
) -> None:
    """Today's string of H4, a ``model_config`` kept as text."""
    meta = _hdf5(tmp_path, model_config=raw)
    assert meta.properties["model_config_raw"] == raw[:500]
    assert (len(raw) > 500) == bool(kinds)
    assert meta.provenance == {_RAW_FIELD: _entry(_H, _RAW_TEXT)}


@_RAW_CASES
def test_the_raw_config_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raw: str, kinds: tuple[str, ...]
) -> None:
    """H4 is read at the attribute, and says ``cut`` only when longer than
    the 500 characters kept."""
    seen = spy_claims(monkeypatch)
    _hdf5(tmp_path, model_config=raw)
    stated = ("originator", None, None, "declared", kinds)
    assert written(seen, _RAW_FIELD) == [row(_RAW_FIELD, _H, "/@model_config", *stated)]


_KERAS_CONFIG = {**_MODEL, "compile_config": {"optimizer": "adam", "loss": "mse"}}
#: Field -> today's ``Field`` text and the claim's location.
_KERAS_FIELDS = {
    "type_of_model": ("config.class_name", "config.json#/class_name"),
    "name": ("config.config.name", "config.json#/config/name"),
    "hyperparameters.a/b~c": ("config.config.a/b~c", "config.json#/config/a~1b~0c"),
    "inputs": (
        "config.config.layers[InputLayer].config.batch_shape",
        "config.json#/config/layers/1/config/batch_shape",
    ),
    "properties.optimizer": (
        "config.compile_config.optimizer",
        "config.json#/compile_config/optimizer",
    ),
    "properties.loss": (
        "config.compile_config.loss",
        "config.json#/compile_config/loss",
    ),
    "properties.date_saved": ("metadata.json date_saved", "metadata.json#/date_saved"),
}


def test_the_keras_entries(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Today's strings of K1, K3a to K3c, K4, KC1, KT1 and KT2 in a
    ``.keras`` archive, and of the Keras version, which gets no claim."""
    provenance = read(tmp_path, caplog, _KERAS_CONFIG, META)[0].provenance
    expected = {field: _entry(_K, text) for field, (text, _) in _KERAS_FIELDS.items()}
    expected["properties.layer_count"] = _entry(_K, "config.config.layers (count)")
    expected["framework_version"] = _entry(_K, "metadata.json keras_version")
    assert {k: provenance[k] for k in expected} == expected
    assert set(provenance) - set(expected) == {
        "properties.archive_contents",
        "properties.archive_member_count",
    }


def test_the_keras_facets(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same claims as HDF5, addressed in the member ``config.json``;
    the save date in ``metadata.json``."""
    seen = spy_claims(monkeypatch)
    read(tmp_path, caplog, _KERAS_CONFIG, META)
    for field, (_, location) in _KERAS_FIELDS.items():
        assert written(seen, field) == [row(field, _K, location)], field
    assert written(seen, "properties.layer_count") == [
        row("properties.layer_count", _K, "config.json#/config/layers", *COUNTED)
    ]
    assert not written(seen, "framework_version")


_OBJECT_CONFIG = {"compile_config": {"optimizer": ADAM}}


def test_the_keras_optimizer_object_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Today's string of KT1 in a ``.keras`` archive whose optimiser is an
    object."""
    provenance = read(tmp_path, caplog, _OBJECT_CONFIG)[0].provenance
    text = "config.compile_config.optimizer.class_name"
    assert provenance["properties.optimizer"] == _entry(_K, text)


def test_the_keras_optimizer_object_facets(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It is read at the object's class name."""
    seen = spy_claims(monkeypatch)
    read(tmp_path, caplog, _OBJECT_CONFIG)
    field = "properties.optimizer"
    location = "config.json#/compile_config/optimizer/class_name"
    assert written(seen, field) == [row(field, _K, location)]


def test_a_config_shape_error_survives_pickling() -> None:
    """The error keeps its part and reason across a process boundary (a
    worker of a parallel run reports it to its parent)."""
    error = ConfigShapeError("model_config.config", "is not an object")
    copy = pickle.loads(pickle.dumps(error))
    assert (copy.part, copy.reason, str(copy)) == (
        "model_config.config",
        "is not an object",
        "model_config.config is not an object",
    )
