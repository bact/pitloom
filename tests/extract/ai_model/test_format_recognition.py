# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a model file's format is recognised
(:func:`~pitloom.extract.ai_model.format_recognition.recognise_model_format`):
the rule that decided (its own bytes, its suffix, its exact name) and the
container a suffix's check found, one case per rule and boundary.

See also: tests/extract/ai_model/test_unread_formats.py (the rules of the
formats with no reader) and tests/core/test_model_format_entry.py (the
claim each recognition gives).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import struct
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.model_format_recognition import (
    BY_FILE_NAME,
    BY_SIGNATURE,
    BY_SUFFIX,
    MESSAGEPACK_MAP,
    PICKLE,
    ZIP_ARCHIVE,
    FormatRecognition,
)
from pitloom.extract.ai_model import reader
from pitloom.extract.ai_model.format_recognition import recognise_model_format
from pitloom.extract.ai_model.reader import read_ai_model, recognise_model_file
from pitloom.extract.ai_model.unread_formats import RECOGNISED_BY, RECOGNISED_FORMATS
from tests._model_fixtures import fixture_path

_ZIP = b"PK\x03\x04" + bytes(8)
_PICKLE = b"\x80\x02}q\x00."
_TFL3 = b"\x1c\x00\x00\x00TFL3" + bytes(8)
_COREML = b"\x08\x04\x12\x02ab"
_GGUF = b"GGUF" + struct.pack("<I", 3) + bytes(8)
_SAFETENSORS = struct.pack("<Q", 2) + b"{}"
_XML = b'<?xml version="1.0"?>\n<net name="x" version="11">\n\t<layers>\n'
_LFS = b"version https://git-lfs.github.com/spec/v1\noid sha256:" + b"0" * 64

_F = AiModelFormat


def _rec(
    fmt: AiModelFormat, rule: str, container: str | None = None
) -> FormatRecognition:
    return FormatRecognition(fmt, rule, container)


def _named(fmt: AiModelFormat) -> FormatRecognition:
    """Its bytes, under that name only."""
    return FormatRecognition(fmt, BY_SIGNATURE, name_needed=True)


@pytest.mark.parametrize(
    ("header", "name", "expected"),
    [
        (_GGUF, "m.gguf", _rec(_F.GGUF, BY_SIGNATURE)),
        (_GGUF, "m.dat", _rec(_F.GGUF, BY_SIGNATURE)),
        (_SAFETENSORS, "m.dat", _rec(_F.SAFETENSORS, BY_SIGNATURE)),
        (_ZIP, "m.keras", _rec(_F.KERAS, BY_SUFFIX, ZIP_ARCHIVE)),
        (_ZIP, "m.PT2", _rec(_F.PYTORCH_PT2, BY_SUFFIX, ZIP_ARCHIVE)),
        (_ZIP, "m.npz", _rec(_F.NUMPY, BY_SUFFIX, ZIP_ARCHIVE)),
        (_ZIP, "m.pt", _rec(_F.PYTORCH, BY_SUFFIX, ZIP_ARCHIVE)),
        (_PICKLE, "m.pth", _rec(_F.PYTORCH, BY_SUFFIX, PICKLE)),
        (b"\x00\x01", "m.onnx", _rec(_F.ONNX, BY_SUFFIX)),
        (b"\x00\x01", "m.h5", _rec(_F.HDF5, BY_SUFFIX)),
        (_TFL3, "m.tflite", _rec(_F.TFLITE, BY_SIGNATURE)),
        (_TFL3, "m.dat", _rec(_F.TFLITE, BY_SIGNATURE)),
        (_COREML, "m.mlmodel", _named(_F.COREML)),
        (b"\x81\xa1a\x01", "flax_model.msgpack", RECOGNISED_BY[_F.FLAX]),
        (_ZIP, "rust_model.ot", RECOGNISED_BY[_F.RUST_OT]),
    ],
    ids=[
        "magic",
        "magic-any-name",
        "safetensors-heuristic",
        "keras-zip",
        "pt2-zip-upper-suffix",
        "npz-zip",
        "pt-zip",
        "pth-pickle",
        "onnx-name-only",
        "h5-no-signature",
        "tflite-suffix",
        "tflite-identifier",
        "coreml-prefix",
        "flax-name",
        "rust-ot-name",
    ],
)
def test_each_rule_names_how_the_format_was_told(
    header: bytes, name: str, expected: FormatRecognition
) -> None:
    assert recognise_model_format(header, name) == expected


_GGUF_V0 = b"GGUF" + bytes(12)  # version 0: unconfirmed
_CRF = b"lCRF" + bytes(4) + b"FOMC" + bytes(4)


@pytest.mark.parametrize(
    ("header", "name", "expected"),
    [
        (_GGUF, "m.gguf", _rec(_F.GGUF, BY_SIGNATURE)),
        (_GGUF_V0, "m.gguf", _named(_F.GGUF)),
        (_GGUF_V0, "m.dat", None),
        (_CRF, "m.crfsuite", _rec(_F.CRFSUITE, BY_SIGNATURE)),
        (b"lCRF" + bytes(12), "m.crfsuite", _named(_F.CRFSUITE)),
        (_TFL3, "m.tflite", _rec(_F.TFLITE, BY_SIGNATURE)),
        (_COREML, "m.mlmodel", _named(_F.COREML)),
    ],
    ids=[
        "gguf-confirmed",
        "gguf-own-suffix",
        "gguf-unconfirmed",
        "crfsuite-confirmed",
        "crfsuite-own-suffix",
        "tflite-any-name",
        "coreml-suffix-only",
    ],
)
def test_a_signature_says_whether_the_name_took_part(
    header: bytes, name: str, expected: FormatRecognition | None
) -> None:
    """Bytes told under that name only need the name too; bytes a rule
    tells under any name do not."""
    assert recognise_model_format(header, name) == expected


@pytest.mark.parametrize(
    ("header", "name"),
    [
        (b"", "m.onnx"),
        (_LFS, "m.onnx"),
        (b"hello", "m.keras"),
        (b"import os\n", "m.pth"),
        (_ZIP, "m.tflite"),
        (_ZIP, "m.mlmodel"),
        (b"hello", "m.dat"),
        (b"GGUF" + b"text and more", "m.txt"),
    ],
    ids=[
        "empty",
        "lfs-pointer",
        "keras-not-zip",
        "pth-text",
        "tflite-no-identifier",
        "mlmodel-no-prefix",
        "unknown",
        "printable-magic-unconfirmed",
    ],
)
def test_no_rule_no_recognition(header: bytes, name: str) -> None:
    assert recognise_model_format(header, name) is None


@pytest.mark.parametrize(
    ("sibling", "expected"),
    [
        (None, None),
        (lambda _name: False, None),
        (lambda name: name == "ov.bin", RECOGNISED_BY[_F.OPENVINO]),
    ],
    ids=["no-look", "no-bin", "bin-beside"],
)
def test_an_openvino_ir_needs_its_bin(
    sibling: Callable[[str], bool] | None, expected: FormatRecognition | None
) -> None:
    assert recognise_model_format(_XML, "ov.xml", sibling=sibling) == expected


def test_every_unread_format_has_its_rule() -> None:
    assert set(RECOGNISED_BY) == set(RECOGNISED_FORMATS)
    assert {r.model_format for r in RECOGNISED_BY.values()} == set(RECOGNISED_FORMATS)
    assert RECOGNISED_BY[_F.FLAX] == _rec(_F.FLAX, BY_FILE_NAME, MESSAGEPACK_MAP)
    assert RECOGNISED_BY[_F.OPENVINO] == _named(_F.OPENVINO)


@pytest.mark.platform
@pytest.mark.parametrize(
    ("make", "expected"),
    [
        (lambda p: p.write_bytes(_GGUF), _rec(_F.GGUF, BY_SIGNATURE)),
        (lambda p: p.mkdir(), _rec(_F.GGUF, BY_SUFFIX)),
        (lambda p: None, _rec(_F.GGUF, BY_SUFFIX)),
    ],
    ids=["read", "unreadable-directory", "missing"],
)
def test_a_file_unread_is_told_by_its_suffix(
    tmp_path: Path, make: Callable[[Path], None], expected: FormatRecognition
) -> None:
    path = tmp_path / "m.gguf"
    make(path)
    assert recognise_model_file(path) == expected


@pytest.mark.platform
def test_a_header_that_cannot_be_read_is_told_by_its_suffix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "m.gguf"
    path.write_bytes(_GGUF)

    def refuse(_path: Path) -> bytes:
        raise PermissionError("denied")

    monkeypatch.setattr(reader, "read_ai_model_header", refuse)
    assert recognise_model_file(path) == _rec(_F.GGUF, BY_SUFFIX)


@pytest.mark.platform
@pytest.mark.parametrize(
    ("given", "expected"),
    [(None, _rec(_F.GGUF, BY_SIGNATURE)), (_F.GGUF, None)],
    ids=["recognised-here", "format-given"],
)
def test_the_library_read_carries_its_own_recognition_only(
    given: AiModelFormat | None, expected: FormatRecognition | None
) -> None:
    meta = read_ai_model(fixture_path(_F.GGUF), model_format=given)
    assert meta.format_info.recognition == expected
