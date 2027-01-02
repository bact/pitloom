# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An ONNX file over a bound is not parsed, by either reader of one.

See also: tests/extract/ai_model/formats/test_onnx_count.py (the count).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.extract.ai_model import _onnx_bounds
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.limits import ModelOverCap
from pitloom.extract.ai_model.onnx import read_onnx
from pitloom.extract.ai_model.onnx_external import external_data_files

pytestmark = pytest.mark.platform  # a model file is mapped

onnx = pytest.importorskip("onnx")


def _size(length: int) -> bytes:
    """*length*, of 128 to 16,383, as the wire format writes it."""
    return bytes([length & 0x7F | 0x80, length >> 7])


def _model(path: Path, nodes: int) -> Path:
    """A model of *nodes* nodes: as many messages and 3 more."""
    graph = onnx.helper.make_graph(
        [onnx.helper.make_node("Op", [], []) for _ in range(nodes)], "net", [], []
    )
    onnx.save(onnx.helper.make_model(graph), str(path))
    return path


@pytest.mark.parametrize(
    ("bound", "reason"),
    [
        ("max_onnx_messages", "12-entry ONNX-message cap"),
        ("max_onnx_strings", "12-entry ONNX-string cap"),
    ],
)
def test_a_model_over_a_bound_is_not_parsed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bound: str, reason: str
) -> None:
    model = _model(tmp_path / "m.onnx", 20)
    assert read_onnx(model).name == "net"
    assert external_data_files(model) == []
    monkeypatch.setattr(_onnx_bounds, "ONNX_LIMITS", Limits(**{bound: 12}))
    monkeypatch.setattr(onnx, "load", lambda *_, **__: pytest.fail("parsed"))
    with pytest.raises(ModelOverCap, match=reason):
        read_onnx(model)
    assert external_data_files(model) is None


@pytest.mark.parametrize(
    ("limit", "size", "read"),
    [
        (100, 1_199, True),
        (99, 1_199, False),
        (10, 1_200, True),
        (10, 1_199, False),
    ],
    ids=["at-the-number", "over-the-number", "at-the-share", "over-the-share"],
)
def test_strings_are_bounded_by_a_number_or_a_share_of_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, limit: int, size: int, read: bool
) -> None:
    """A file of 100 strings: one for each 12 bytes of it may stand in any."""
    model = tmp_path / "m.onnx"
    head = b"\x08\x08\x3a\x05\x12\x03net"  # a version and a graph, of 1 string
    inputs = b"\x0a\x01x" * 98  # of a node
    node = b"\x0a" + _size(len(inputs)) + inputs
    graph = b"\x3a" + _size(len(node)) + node
    text = size - len(head) - len(graph) - 3  # the last string: a description
    model.write_bytes(head + graph + b"\x32" + _size(text) + b"x" * text)
    assert model.stat().st_size == size
    monkeypatch.setattr(_onnx_bounds, "ONNX_LIMITS", Limits(max_onnx_strings=limit))
    if read:
        assert read_onnx(model).name == "net"
        return
    with pytest.raises(ModelOverCap, match="99-entry ONNX-string cap"):
        read_onnx(model)


@pytest.mark.parametrize(("limit", "read"), [(23, True), (22, False)])
def test_messages_are_bounded_by_a_number(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, limit: int, read: bool
) -> None:
    model = _model(tmp_path / "m.onnx", 20)
    monkeypatch.setattr(_onnx_bounds, "ONNX_LIMITS", Limits(max_onnx_messages=limit))
    if read:
        assert read_onnx(model).name == "net"
        return
    with pytest.raises(ModelOverCap, match="22-entry ONNX-message cap"):
        read_onnx(model)


@pytest.mark.parametrize("content", [b"\x3a\x05", None], ids=["malformed", "missing"])
def test_what_cannot_be_counted_is_left_to_the_parser(
    tmp_path: Path, content: bytes | None
) -> None:
    model = tmp_path / "m.onnx"
    if content is not None:
        model.write_bytes(content)
    with pytest.raises(ValueError, match="Failed to load ONNX model"):
        read_onnx(model)
