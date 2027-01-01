# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A tensor dimension that is no size, in each format whose count is summed
from tensor shapes: the count is claimed ``not-measured`` with the reason, and
what else the file states stays.

ONNX and Safetensors have the same test in their own files (see also
tests/extract/ai_model/test_onnx_producer_count.py and
test_safetensors_count.py); GGUF stores a dimension unsigned, so it has no
malformed one.
"""

from __future__ import annotations

import dataclasses
import json
import logging
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.model_parameters import PARAMETER_COUNT_PROVENANCE_KEY
from pitloom.extract.ai_model.coreml import read_coreml
from pitloom.extract.ai_model.pytorch_pt2 import read_pytorch_pt2
from pitloom.extract.ai_model.tflite import read_tflite
from tests.fixtures import coreml_build, tflite_build
from tests.warning_helpers import logged_warnings

from .test_pytorch_pt2 import _make_pt2_zip

_MALFORMED = (
    "source-malformed | Reason-Class: fault"
    " | Note: a tensor dimension is not a non-negative integer"
)
_UNSIZED = (
    "format-unsupported | Reason-Class: unable"
    " | Note: a tensor dimension has no fixed size"
)


def _pt2(size: object) -> bytes:
    meta: dict[str, object] = {
        "sizes": [{"as_int": 2}, size],
        "storage_offset": {},
        "strides": None,
    }
    config = {"w": {"path_name": "w", "is_param": True, "tensor_meta": meta}}
    return _make_pt2_zip(
        {
            "m/archive_format": b"pt2",
            "m/models/model.json": b'{"torch_version": "2.11.0"}',
            "m/data/weights/model_weights_config.json": json.dumps(
                {"config": config}
            ).encode(),
        }
    )


def _tflite(size: int) -> bytes:
    graph = tflite_build.subgraph([tflite_build.tensor([2, size], 1, "w")], name="g")
    return tflite_build.tflite(
        tflite_build.model([graph], [tflite_build.buffer(b"12345678")])
    )


def _coreml(size: int | None) -> bytes:
    blob = ("@model_path/weights/weight.bin", 0)
    value = coreml_build.const(coreml_build.tensor_type(2, size), blob=blob)
    return coreml_build.model(
        coreml_build.description(
            coreml_build.lfield(
                1, coreml_build.feature("x", coreml_build.multi_array([2, 3]))
            )
        ),
        coreml_build.ml_program(value),
    )


@pytest.mark.parametrize(
    ("name", "read", "good", "bad", "reason"),
    [
        ("m.pt2", read_pytorch_pt2, _pt2({"as_int": 3}), _pt2({"as_int": -1}), 0),
        ("m.pt2", read_pytorch_pt2, _pt2({"as_int": 3}), _pt2({"as_expr": "s"}), 1),
        ("m.tflite", read_tflite, _tflite(3), _tflite(-1), 0),
        ("m.mlmodel", read_coreml, _coreml(3), _coreml(None), 1),
    ],
    ids=["pt2", "pt2-symbolic", "tflite", "coreml-unknown"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_only_the_count_is_lost(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    name: str,
    read: Callable[[Path], AiModelMetadata],
    good: bytes,
    bad: bytes,
    reason: int,
) -> None:
    path = tmp_path / name
    path.write_bytes(good)
    whole = read(path)
    assert whole.parameter_count == 6
    path.write_bytes(bad)
    with caplog.at_level(logging.WARNING):
        meta = read(path)
    assert meta.parameter_count is None
    entry = meta.provenance.pop(PARAMETER_COUNT_PROVENANCE_KEY)
    assert entry.endswith(
        f"Basis: not-measured | Reason: {(_MALFORMED, _UNSIZED)[reason]}"
    )
    [warning] = logged_warnings(caplog)
    assert "is not a non-negative integer; parameter count not recorded" in warning
    # What else the file states is as without the bad dimension.
    del whole.provenance[PARAMETER_COUNT_PROVENANCE_KEY]
    assert meta == dataclasses.replace(whole, parameter_count=None)
    assert meta.provenance
