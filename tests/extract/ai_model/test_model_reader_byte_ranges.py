# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A field at fixed bytes is located ``<part>/<label>[bytes a-b]``, from 0,
both ends included (owner, 2026-12-09): the bytes named are the ones the
format's own layout gives the field, and they hold the value recorded.

Layouts, from the formats' own definitions: GGUF (specification, "File
Structure"): a 4-byte magic, a uint32 version, a uint64 tensor count, a
uint64 key/value count, little-endian. CRFsuite (``crf1d_model.c``,
``header_t``): a 4-byte magic, a uint32 file size, a 4-byte model type, a
uint32 version, then uint32 counts of features, labels and attributes.
NumPy (``.npy`` format): a 6-byte magic, then the major and minor version.

See also: tests/extract/ai_model/test_model_reader_claims.py,
test_model_reader_claims_formats.py (the whole entries).
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import entry_claims
from pitloom.extract.ai_model.crfsuite import read_crfsuite
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.extract.ai_model.numpy import read_numpy
from tests.extract.ai_model.gguf_builders import STRING, gguf_file, kv, string

pytestmark = pytest.mark.platform  # model files written and read

_CRF = Path(__file__).parents[2] / "fixtures" / "aimodels" / "crfsuite"
_RANGE = re.compile(r"^(?P<part>[a-z]+)/(?P<label>[a-z_]+)\[bytes (\d+)-(\d+)\]$")


def _location(entry: str) -> str:
    assert isinstance(entry, cm.ClaimText)
    (claim,) = entry_claims(entry) or ()
    assert claim.source is not None and isinstance(claim.source.location, str)
    return claim.source.location


def _bytes_of(data: bytes, location: str, part: str, label: str) -> bytes:
    found = _RANGE.match(location)
    assert found is not None, location
    assert (found["part"], found["label"]) == (part, label)
    start, end = int(found[3]), int(found[4])
    return data[start : end + 1]


@pytest.mark.parametrize(
    ("key", "label", "spec"),
    [
        ("property.GGUF.version", "version", ("<I", 4, 7)),
        ("property.GGUF.tensor_count", "tensor_count", ("<Q", 8, 15)),
        ("property.GGUF.kv_count", "kv_count", ("<Q", 16, 23)),
    ],
)
def test_a_gguf_header_count_is_at_its_bytes(
    tmp_path: Path, key: str, label: str, spec: tuple[str, int, int]
) -> None:
    pytest.importorskip("gguf")
    data = gguf_file(0, 1, kv(b"general.name", STRING, string("n")))
    path = tmp_path / "m.gguf"
    path.write_bytes(data)
    meta = read_gguf(path)
    location = _location(meta.provenance[key])
    fmt, start, end = spec
    assert location == f"header/{label}[bytes {start}-{end}]"
    (value,) = struct.unpack(fmt, _bytes_of(data, location, "header", label))
    assert str(value) == str(meta.properties[key.removeprefix("property.")])


#: A CRFsuite header built from its layout (``crf1d_model.c``,
#: ``header_t``), every field a different value, so a range one field off
#: reads another value: magic, file size, model type, version, then the
#: counts of features, labels and attributes.
_CRF_HEADER = struct.pack("<4sI4sIIII", b"lCRF", 999, b"FOMC", 100, 11, 22, 33)


@pytest.mark.parametrize(
    ("key", "label", "start", "end", "value"),
    [
        ("property.model_type", "type", 8, 11, b"FOMC"),
        ("property.num_labels", "num_labels", 20, 23, struct.pack("<I", 22)),
        ("property.attribute_count", "num_attrs", 24, 27, struct.pack("<I", 33)),
    ],
)
def test_a_crfsuite_header_field_is_at_its_bytes(
    key: str, label: str, start: int, end: int, value: bytes
) -> None:
    """The reader's location (taken from a fixture's claims) names the
    bytes the layout gives the field, in a header whose fields differ, and
    the value the reader reports is the fixture's bytes at that range."""
    path = _CRF / "minimal.model"
    if not path.is_file():
        pytest.skip("minimal.model is not on disk")
    meta = read_crfsuite(path)
    location = _location(meta.provenance[key])
    assert location == f"header/{label}[bytes {start}-{end}]"
    assert _bytes_of(_CRF_HEADER, location, "header", label) == value
    raw = _bytes_of(path.read_bytes(), location, "header", label)
    reported = meta.properties[key.removeprefix("property.")]
    if label == "type":
        assert raw.decode("ascii") == reported
    else:
        assert struct.unpack("<I", raw) == (int(reported),)
    assert _location(meta.provenance["property.feature_count"]) == "FEAT/num"


def test_the_npy_version_is_at_its_bytes(tmp_path: Path) -> None:
    np = pytest.importorskip("numpy")
    path = tmp_path / "a.npy"
    np.save(path, np.zeros(1))
    data = path.read_bytes()
    meta = read_numpy(path)
    location = _location(meta.provenance["property.header_encoding"])
    assert location == "header/version[bytes 6-7]"
    assert _bytes_of(data, location, "header", "version") == data[6:8]
    assert data[:6] == b"\x93NUMPY"
