# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The model files the outcome cases of the content sweep write by hand,
byte for byte the same on every run: malformed or unusual files no
fixture holds. Each is written into the run's own folder; nothing is
read from, or written to, the hostile fixtures folder.

See also: ``_cs_outcome_cases.py`` (the cases), ``_cs_outcome_driver.py``
(what runs one), ``_cs_synthetic.py`` (the sweep's other files).
"""

from __future__ import annotations

import pickle  # nosec B403 - written here, never loaded
import struct
from pathlib import Path

__all__ = [
    "gguf_bytes",
    "gguf_declared_array",
    "gguf_declares",
    "gguf_string",
    "gguf_strings",
    "h5_with_config",
    "onnx_with_authors",
    "raw_pickle",
    "zip_bad_header",
    "zip_negative_start",
]

_STRING, _ARRAY = 8, 9
_END_RECORD = struct.Struct("<4s4H2LH")
_END_SIGNATURE = b"PK\x05\x06"
_CENTRAL_SIGNATURE = b"PK\x01\x02"


def _text(value: str) -> bytes:
    raw = value.encode("utf-8")
    return struct.pack("<Q", len(raw)) + raw


def gguf_string(key: str, value: str) -> bytes:
    """One GGUF pair: *key* with the string *value*."""
    return _text(key) + struct.pack("<I", _STRING) + _text(value)


def gguf_strings(key: str, values: list[str]) -> bytes:
    """One GGUF pair: *key* with an array of the strings *values*."""
    head = _text(key) + struct.pack("<IIQ", _ARRAY, _STRING, len(values))
    return head + b"".join(_text(value) for value in values)


def gguf_declared_array(key: str, length: int) -> bytes:
    """One GGUF pair: *key* with an array that declares *length* strings
    and holds none."""
    return _text(key) + struct.pack("<IIQ", _ARRAY, _STRING, length)


def gguf_bytes(pairs: list[bytes], version: int = 3) -> bytes:
    """A GGUF file of *version* with no tensor and the *pairs*."""
    return b"GGUF" + struct.pack("<IQQ", version, 0, len(pairs)) + b"".join(pairs)


def gguf_declares(tensors: int, pairs: int, version: int = 3) -> bytes:
    """A GGUF header that declares *tensors* and *pairs* and holds none."""
    return b"GGUF" + struct.pack("<IQQ", version, tensors, pairs)


def raw_pickle(size: int) -> bytes:
    """A raw pickle (protocol 2) of one dictionary whose one string holds
    *size* characters: a ``.pt`` file that is no archive."""
    return pickle.dumps({"weights": "x" * size}, protocol=2)


def zip_negative_start(archive: bytes) -> bytes:
    """*archive*, a ZIP, with its end record's directory size raised past
    the directory's own position: the directory would start before the
    file does."""
    at = archive.rindex(_END_SIGNATURE)
    fields = list(_END_RECORD.unpack_from(archive, at))
    fields[5] = fields[6] + 1  # size = location + 1
    return archive[:at] + _END_RECORD.pack(*fields) + archive[at + _END_RECORD.size :]


def zip_bad_header(archive: bytes) -> bytes:
    """*archive*, a ZIP, with the signature of its first central directory
    header overwritten."""
    at = archive.index(_CENTRAL_SIGNATURE)
    return archive[:at] + b"XX\x01\x02" + archive[at + 4 :]


def onnx_with_authors(path: Path, authors: str) -> Path:
    """An ONNX model at *path* with an empty graph and the metadata
    property ``model_author`` *authors*; returns *path*."""
    # pylint: disable-next=import-outside-toplevel
    import onnx

    graph = onnx.helper.make_graph([], "empty", [], [])
    model = onnx.helper.make_model(
        graph, opset_imports=[onnx.helper.make_opsetid("", 13)]
    )
    model.ir_version = 8
    model.producer_name = "content_sweep"
    entry = model.metadata_props.add()
    entry.key, entry.value = "model_author", authors
    path.write_bytes(model.SerializeToString(deterministic=True))
    return path


def h5_with_config(path: Path, config: str) -> Path:
    """An HDF5 file at *path* whose root attribute ``model_config`` is the
    text *config*; returns *path*. The file's times are not tracked, so
    its bytes do not depend on the clock."""
    # pylint: disable-next=import-outside-toplevel
    import h5py

    with h5py.File(path, "w", track_order=False, libver="earliest") as handle:
        handle.attrs["model_config"] = config
    return path
