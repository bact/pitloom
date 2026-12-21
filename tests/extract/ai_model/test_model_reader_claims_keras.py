# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of the HDF5 and Keras readers (wiring step 3): each site
carries the facets of ``claims.md`` and writes them in the claim form.

The ``*_entries`` tests pin the entries as written; the ``*_facets`` tests
read the claims through a spy (:mod:`tests.extract.ai_model.claim_spy`).

See also: tests/extract/ai_model/test_model_reader_claims_formats.py (the
other formats), test_model_reader_claims.py (GGUF).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.ai_model.hdf5 import read_hdf5
from tests.extract.ai_model._keras_helpers import ADAM, META, read
from tests.extract.ai_model.claim_spy import (
    COUNTED,
    IMPLIED,
    LOOKED_UP,
    row,
    spy_claims,
    written,
)
from tests.extract.ai_model.entry_text import from_stated, implied, made, stated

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


#: Per case: the root attributes and the location of each field's claim.
#: Where an HDF5 model's Keras version is read: it tells the format.
_KV = "/@keras_version"
#: The facets, after the location, of a format told by a signature.
_SIGNATURE = ("sbom-tool", "derived", "format-signature", "measured", ())
_HDF5_CASES: dict[str, tuple[dict[str, Any], dict[str, str]]] = {
    "model": (
        {"model_config": _MODEL, "backend": "tensorflow", "keras_version": "2.1"},
        {
            "type_of_model": "/@model_config#/class_name",
            "name": "/@model_config#/config/name",
            "hyperparameter.a/b~c": "/@model_config#/config/a~1b~0c",
            # the index of the layer used, not a selection by its class
            "input": "/@model_config#/config/layers/1/config/batch_shape",
            "property.backend": "/@backend",
        },
    ),
    "built": (
        {"model_config": _BUILT},
        {
            "name": "/@model_config#/config/model_name",
            # The key is no skipped one: a hyperparameter too.
            "hyperparameter.model_name": "/@model_config#/config/model_name",
            "input": "/@model_config#/config/layers/1/build_config/input_shape",
        },
    ),
    "top": (
        {"model_config": _TOP},
        {
            "type_of_model": "/@model_config#/class_name",
            "input": "/@model_config#/build_config/input_shape",
        },
    ),
    "training": (
        {"training_config": _TRAINING},
        {
            "property.optimizer": "/@training_config#/optimizer_config/class_name",
            "property.loss": "/@training_config#/loss",
            "property.metrics": "/@training_config#/metrics",
        },
    ),
    "optimizer": (
        {"training_config": _OPTIMIZER},
        {"property.optimizer": "/@training_config#/optimizer/class_name"},
    ),
}


@pytest.mark.parametrize("case", sorted(_HDF5_CASES))
def test_the_hdf5_entries(tmp_path: Path, case: str) -> None:
    """The entries of H3, K1 to K4, KT1 and KT2, whole; H1 (the Keras
    version as the framework's) writes none: the SBOM holds no such value.
    The Keras version tells the format, and its generation (H2)."""
    attrs, fields = _HDF5_CASES[case]
    meta = _hdf5(tmp_path, **attrs)
    expected = {field: stated(_H, location) for field, location in fields.items()}
    if "model_config" in attrs and case != "top":
        expected["property.layer_count"] = made(
            _H, "/@model_config#/config/layers", "element-count"
        )
    if "keras_version" in attrs:
        expected["model_format"] = made(_H, _KV, "format-signature")
        expected["format_version"] = from_stated(_H, _KV, "code-lookup")
    assert meta.provenance == expected
    if case == "model":
        info = meta.format_info
        assert (info.framework_version, info.format_version) == ("2.1", "v2")


@pytest.mark.parametrize("case", sorted(_HDF5_CASES))
def test_the_hdf5_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """Each claim is read at the address of its value: the attribute, ``#``
    and a JSON Pointer with the index of the layer used; the layer count is
    Pitloom's own (``element-count``); the framework's version has no claim,
    the Keras version tells the format and its generation."""
    attrs, fields = _HDF5_CASES[case]
    seen = spy_claims(monkeypatch)
    _hdf5(tmp_path, **attrs)
    for field, location in fields.items():
        assert written(seen, field) == [row(field, _H, location)], field
    counted = [
        row("property.layer_count", _H, "/@model_config#/config/layers", *COUNTED)
    ]
    reached = "model_config" in attrs and case != "top"
    assert written(seen, "property.layer_count") == (counted if reached else [])
    assert not written(seen, "framework_version")
    keras = "keras_version" in attrs
    told = [
        row("model_format", _H, _KV, *_SIGNATURE),
        row("format_version", _H, _KV, *LOOKED_UP),
    ]
    assert written(seen, "model_format") + written(seen, "format_version") == (
        told if keras else []
    )
    assert len(seen) == len(fields) + reached + 2 * keras


_RAW_CASES = pytest.mark.parametrize(
    ("raw", "kinds"), [("not json", ()), ("x" * 501, ("cut",))], ids=["whole", "cut"]
)
_RAW_FIELD = "property.model_config_raw"


@_RAW_CASES
def test_the_raw_config_entries(
    tmp_path: Path, raw: str, kinds: tuple[str, ...]
) -> None:
    """The entry of H4, a ``model_config`` kept as text: read at the
    attribute, ``Change: cut`` when longer than what is kept."""
    meta = _hdf5(tmp_path, model_config=raw)
    assert meta.properties["model_config_raw"] == raw[:500]
    assert (len(raw) > 500) == bool(kinds)
    more = " | Change: cut" if kinds else ""
    assert meta.provenance == {_RAW_FIELD: stated(_H, "/@model_config", more)}


@_RAW_CASES
def test_the_raw_config_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raw: str, kinds: tuple[str, ...]
) -> None:
    """H4 is read at the attribute, and says ``cut`` only when longer than
    the 500 characters kept."""
    seen = spy_claims(monkeypatch)
    _hdf5(tmp_path, model_config=raw)
    facets = ("originator", None, None, "declared", kinds)
    assert written(seen, _RAW_FIELD) == [row(_RAW_FIELD, _H, "/@model_config", *facets)]


_KERAS_CONFIG = {**_MODEL, "compile_config": {"optimizer": "adam", "loss": "mse"}}
#: Field -> the claim's location.
_KERAS_FIELDS = {
    "type_of_model": "config.json#/class_name",
    "name": "config.json#/config/name",
    "hyperparameter.a/b~c": "config.json#/config/a~1b~0c",
    "input": "config.json#/config/layers/1/config/batch_shape",
    "property.optimizer": "config.json#/compile_config/optimizer",
    "property.loss": "config.json#/compile_config/loss",
    "property.date_saved": "metadata.json#/date_saved",
}


def test_the_keras_entries(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """The entries of K1, K3a to K3c, K4, KC1, KT1 and KT2 in a ``.keras``
    archive; the Keras version writes none (the SBOM holds no framework
    version); the format version is the one its format implies."""
    meta = read(tmp_path, caplog, _KERAS_CONFIG, META)[0]
    provenance = meta.provenance
    expected = {field: stated(_K, where) for field, where in _KERAS_FIELDS.items()}
    expected["property.layer_count"] = made(
        _K, "config.json#/config/layers", "element-count"
    )
    assert {k: provenance[k] for k in expected} == expected
    assert provenance["format_version"] == implied(_K, None, "format-implied")
    assert set(provenance) - set(expected) == {
        "format_version",
        "property.archive_content",
        "property.archive_member_count",
    }
    assert meta.format_info.framework_version == META["keras_version"]


def test_the_keras_facets(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same claims as HDF5, addressed in the member ``config.json``;
    the save date in ``metadata.json``."""
    seen = spy_claims(monkeypatch)
    read(tmp_path, caplog, _KERAS_CONFIG, META)
    for field, location in _KERAS_FIELDS.items():
        assert written(seen, field) == [row(field, _K, location)], field
    assert written(seen, "property.layer_count") == [
        row("property.layer_count", _K, "config.json#/config/layers", *COUNTED)
    ]
    assert not written(seen, "framework_version")
    assert written(seen, "format_version") == [
        row("format_version", _K, None, *IMPLIED)
    ]


_OBJECT_CONFIG = {"compile_config": {"optimizer": ADAM}}


def test_the_keras_optimizer_object_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The entry of KT1 in a ``.keras`` archive whose optimiser is an
    object."""
    provenance = read(tmp_path, caplog, _OBJECT_CONFIG)[0].provenance
    where = "config.json#/compile_config/optimizer/class_name"
    assert provenance["property.optimizer"] == stated(_K, where)


def test_the_keras_optimizer_object_facets(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It is read at the object's class name."""
    seen = spy_claims(monkeypatch)
    read(tmp_path, caplog, _OBJECT_CONFIG)
    field = "property.optimizer"
    location = "config.json#/compile_config/optimizer/class_name"
    assert written(seen, field) == [row(field, _K, location)]
