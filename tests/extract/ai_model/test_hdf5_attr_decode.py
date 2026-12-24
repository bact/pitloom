# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How an HDF5 root attribute's value is read as text
(``pitloom.extract.ai_model.hdf5._decode_h5_attr``).

See also: test_hdf5_parsing.py (the config parsers) and
test_hdf5_hostile_attrs.py (crafted attributes).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from pitloom.extract.ai_model.hdf5 import _decode_h5_attr, read_hdf5
from pitloom.messages.files import over_cap_of

# ---------------------------------------------------------------------------
# _decode_h5_attr -- direct unit tests
# ---------------------------------------------------------------------------


def test_decode_h5_attr_bytes() -> None:
    assert _decode_h5_attr(b"2.15.0") == "2.15.0"


def test_decode_h5_attr_numpy_like_tobytes() -> None:
    # numpy.bytes_ (and similar) expose .tobytes() rather than being a
    # plain `bytes` instance.
    fake_numpy_bytes = MagicMock(spec=["tobytes"])  # no dtype
    fake_numpy_bytes.tobytes.return_value = b"tensorflow"
    assert _decode_h5_attr(fake_numpy_bytes) == "tensorflow"


@pytest.mark.parametrize(
    ("make", "expected"),
    [
        (lambda np: np.float64(1e-7), "1e-7"),
        (lambda np: np.float32(0.5), "0.5"),
        (lambda np: np.int64(3), "3"),
        (lambda np: np.bool_(True), "true"),
    ],
    ids=["float64", "float32", "int64", "bool"],
)
def test_decode_h5_attr_number_is_its_scalar_text(make: Any, expected: str) -> None:
    """A numeric attribute is not its raw bytes decoded as UTF-8."""
    numpy = pytest.importorskip("numpy")
    assert _decode_h5_attr(make(numpy)) == expected


@pytest.mark.parametrize(
    ("make", "expected"),
    [
        (
            lambda np: np.array([1e-7, np.nan, np.inf, -np.inf]),
            '[1e-7,"NaN","INF","-INF"]',
        ),
        (lambda np: np.array([7.0]), "[7]"),
        (lambda np: np.array([[1, 2], [3, 4]], dtype="float32"), "[[1,2],[3,4]]"),
        (lambda np: np.array([1 + 2j, 3j]), '["(1+2j)","3j"]'),
        (lambda np: np.complex128(1 + 2j), "(1+2j)"),
        (lambda np: np.zeros((0, 3)), "[]"),
        (lambda np: np.zeros((10**9, 0)), "[]"),
        (lambda np: _vlen(np, [1.5, 2], [3]), "[[1.5,2],[3]]"),
        (lambda np: _vlen(np, [1.5], []), "[[1.5],[]]"),
    ],
    ids=[
        "special-floats",
        "one-element",
        "2d",
        "complex",
        "complex-scalar",
        "empty",
        "empty-of-a-billion-rows",
        "variable-length",
        "variable-length-empty-row",
    ],
)
def test_decode_h5_attr_float_array_is_its_json_text(make: Any, expected: str) -> None:
    numpy = pytest.importorskip("numpy")
    assert _decode_h5_attr(make(numpy)) == expected


@pytest.mark.parametrize(
    ("make", "expected"),
    [
        (lambda np: np.frombuffer(b'{"a": 1}', dtype="u1"), '{"a": 1}'),
        (lambda np: np.frombuffer(b'{"a": 1}', dtype="i1"), '{"a": 1}'),
        (lambda np: np.array([True, False]), "\x01\x00"),
        (lambda np: _vlen(np, [65, 66], [67], dtype="u1"), "AB\nC"),
    ],
    ids=["uint8", "int8", "bool", "variable-length"],
)
def test_decode_h5_attr_integer_array_is_its_bytes(make: Any, expected: str) -> None:
    """A string may be stored as a byte array."""
    numpy = pytest.importorskip("numpy")
    assert _decode_h5_attr(make(numpy)) == expected


@pytest.mark.parametrize("dtype", ["u1", "i1"])
def test_a_model_config_stored_as_bytes_is_read(tmp_path: Path, dtype: str) -> None:
    h5py = pytest.importorskip("h5py")
    numpy = pytest.importorskip("numpy")
    path = tmp_path / "m.h5"
    config = b'{"class_name": "Sequential", "config": {"name": "net"}}'
    with h5py.File(path, "w") as hf:
        hf.attrs["model_config"] = numpy.frombuffer(config, dtype=dtype)
    model = read_hdf5(path)
    assert (model.type_of_model, model.name) == ("Sequential", "net")


def _vlen(numpy: Any, *rows: list[float], dtype: str | None = None) -> Any:
    """A variable-length attribute as h5py reads it: an object array of arrays."""
    value = numpy.empty(len(rows), dtype=object)
    for index, row in enumerate(rows):
        value[index] = numpy.array(row, dtype=dtype or "float32")
    return value


def test_a_numeric_array_attribute_of_a_file_is_its_json_text(tmp_path: Path) -> None:
    h5py = pytest.importorskip("h5py")
    numpy = pytest.importorskip("numpy")
    path = tmp_path / "m.h5"
    with h5py.File(path, "w") as hf:
        hf.attrs["backend"] = numpy.array([numpy.inf, 0.5])
    assert read_hdf5(path).properties["backend"] == '["INF",0.5]'


def test_decode_h5_attr_plain_str() -> None:
    assert _decode_h5_attr("already-a-str") == "already-a-str"


def test_decode_h5_attr_none() -> None:
    assert _decode_h5_attr(None) is None


def test_an_array_over_the_cap_is_one_over_cap_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    h5py = pytest.importorskip("h5py")
    numpy = pytest.importorskip("numpy")
    path = tmp_path / "m.h5"
    with h5py.File(path, "w", libver="latest") as hf:
        hf.attrs["backend"] = numpy.zeros(65537)
    with caplog.at_level(logging.WARNING):
        assert "backend" not in read_hdf5(path).properties
    [record] = caplog.records
    cap, outcome = over_cap_of(record) or (None, "")
    assert cap is not None and cap.setting == "reader_field_limit"
    assert outcome == "backend attribute not read"
    assert record.getMessage().startswith("FORMAT=hdf5 FILE=")
    assert "larger than the 65536-element HDF5-array cap" in record.getMessage()
