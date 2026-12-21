# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The recogniser of the formats Pitloom recognises and has no reader for
(:mod:`pitloom.extract.ai_model.unread_formats`): each rule, the boundary of
each second check, the dispatch through the header detector, and the
entry a read gives.

See also: tests/extract/scanner/test_scanner_unread_formats.py (the entries).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.claim import KIND_ARTIFACT_CONTENT, OUTCOME_FAILED, reason_class
from pitloom.core.claim.outcome_names import REASON_NO_READER
from pitloom.extract._format_only import NO_READER, no_reader_outcome
from pitloom.extract.ai_model import (
    SNIFF_BYTES,
    detect_ai_model_format,
    detect_ai_model_format_from_header,
    read_ai_model,
)
from pitloom.extract.ai_model._reader_registry import REGISTRY
from pitloom.extract.ai_model.format_roles import UNREAD_FORMATS
from pitloom.extract.ai_model.unread_formats import (
    PREFIX_BYTES,
    RECOGNISED_FORMATS,
    beside,
    has_coreml_prefix,
    pair_name,
    recognise,
)

pytestmark = pytest.mark.platform

REGISTRY_READERS = {row.format: row.reader for row in REGISTRY if row.reader}

_TFL3 = b"\x1c\x00\x00\x00TFL3" + bytes(8)
_XML = b'<?xml version="1.0"?>\n<net name="x" version="11">\n\t<layers>\n'
_ZIP = b"PK\x03\x04" + bytes(8)
_ANY_NAME = "x.dat"

_FOUND = [
    pytest.param(_TFL3, "a.tflite", AiModelFormat.TFLITE, id="tflite"),
    pytest.param(_TFL3, _ANY_NAME, AiModelFormat.TFLITE, id="tflite-any-name"),
    pytest.param(b"\x81\xa1a\x01", "flax_model.msgpack", AiModelFormat.FLAX, id="flax"),
    pytest.param(b"\x8f", "d/flax_model.msgpack", AiModelFormat.FLAX, id="flax-top"),
    pytest.param(b"\xde\x00", "flax_model.msgpack", AiModelFormat.FLAX, id="flax-16"),
    pytest.param(b"\xdf\x00", "flax_model.msgpack", AiModelFormat.FLAX, id="flax-32"),
    pytest.param(b"\x80", "flax_model.msgpack", AiModelFormat.FLAX, id="flax-empty"),
    pytest.param(_ZIP, "rust_model.ot", AiModelFormat.RUST_OT, id="rust-ot"),
    pytest.param(_XML, "ov.xml", AiModelFormat.OPENVINO, id="openvino"),
    pytest.param(b"\xef\xbb\xbf" + _XML, "ov.xml", AiModelFormat.OPENVINO, id="bom"),
    pytest.param(
        b"<net version='10'><layers/>", "ov.xml", AiModelFormat.OPENVINO, id="no-prolog"
    ),
    pytest.param(
        b'<?xml version="1.0"?>\n<!-- a <b> -->\n<!DOCTYPE net>\n'
        b'<net name="m" version="11">\n<layers>',
        "ov.xml",
        AiModelFormat.OPENVINO,
        id="comment-doctype",
    ),
    # the first 4 KiB of real IRs: v11 (sentence-transformers/all-MiniLM-L6-v2
    # openvino/openvino_model.xml) and v10 (Open Model Zoo 2021.4
    # age-gender-recognition-retail-0013)
    pytest.param(
        b'<?xml version="1.0"?>\n<net name="Model0" version="11">\n\t<layers>\n'
        b'\t\t<layer id="2" name="input_ids" type="Parameter" version="opset1">',
        "openvino_model.xml",
        AiModelFormat.OPENVINO,
        id="ir-v11",
    ),
    pytest.param(
        b'<?xml version="1.0" ?>\n<net name="age_gender" version="10">\n\t<layers>',
        "age-gender-recognition-retail-0013.xml",
        AiModelFormat.OPENVINO,
        id="ir-v10",
    ),
]

_NOT_FOUND = [
    # the TFLite magic is exact, and at offset 4
    pytest.param(b"TFL3" + bytes(8), "a.tflite", id="tflite-offset-0"),
    pytest.param(b"\0\0\0\0TFL2", "a.tflite", id="tflite-other-version"),
    pytest.param(b"\0\0\0\0TFL", "a.tflite", id="tflite-short"),
    pytest.param(bytes(16), "a.tflite", id="tflite-name-alone"),
    # Flax: the exact name, and a map opener
    pytest.param(b"\x7f", "flax_model.msgpack", id="flax-below-fixmap"),
    pytest.param(b"\x90", "flax_model.msgpack", id="flax-fixarray"),
    pytest.param(b"\xdc", "flax_model.msgpack", id="flax-array-16"),
    pytest.param(b"", "flax_model.msgpack", id="flax-empty-file"),
    pytest.param(b"\x81", "Flax_Model.msgpack", id="flax-name-case"),
    pytest.param(b"\x81", "my_flax_model.msgpack", id="flax-name-longer"),
    pytest.param(b"\x81", "model.msgpack", id="flax-other-name"),
    # Core ML is read: its suffix admits it (no rule here)
    pytest.param(b"\x08\x04\x12\x00", "m.mlmodel", id="coreml-read"),
    # rust_model.ot: the exact name, and a ZIP local header
    pytest.param(b"PK\x05\x06" + bytes(8), "rust_model.ot", id="ot-empty-zip"),
    pytest.param(bytes(8), "rust_model.ot", id="ot-not-zip"),
    pytest.param(_ZIP, "model.ot", id="ot-other-name"),
    pytest.param(_ZIP, "rust_model.ot.bak", id="ot-name-longer"),
    # OpenVINO: root element net
    pytest.param(b'<?xml version="1.0"?>\n<pom/>', "ov.xml", id="xml-other-root"),
    pytest.param(b"<network/>", "ov.xml", id="xml-root-prefix"),
    pytest.param(b"<net", "ov.xml", id="xml-truncated-tag"),
    pytest.param(b"<?xml <!-- <net/>", "ov.xml", id="xml-unclosed-prolog"),
    pytest.param(b"<!-- <net/> -->", "ov.xml", id="xml-net-only-in-comment"),
    pytest.param(b"<!-- never closed <net>", "ov.xml", id="xml-unclosed-comment"),
    pytest.param(b"<a><net/></a>", "ov.xml", id="xml-net-not-root"),
    pytest.param(b"\xff\xfe<\0n\0e\0t\0", "ov.xml", id="xml-utf16"),
    # the net root needs a whole-number version, then a layers element
    pytest.param(b"<net><layers/>", "ov.xml", id="xml-net-no-version"),
    pytest.param(b'<net version="v11"><layers/>', "ov.xml", id="xml-net-version-text"),
    pytest.param(b'<net subversion="11"><layers/>', "ov.xml", id="xml-net-other-attr"),
    pytest.param(b'<net version="11"></net>', "ov.xml", id="xml-net-no-layers"),
    pytest.param(b'<net version="11"><layer/>', "ov.xml", id="xml-net-layer-only"),
    pytest.param(b'<net version="11"', "ov.xml", id="xml-net-tag-unclosed"),
    pytest.param(_XML, "ov.txt", id="xml-other-extension"),
    pytest.param(b"", "ov.xml", id="xml-empty"),
]


@pytest.mark.parametrize(("prefix", "name", "fmt"), _FOUND)
def test_recognise_finds_each_format(
    prefix: bytes, name: str, fmt: AiModelFormat
) -> None:
    assert recognise(prefix, name) is fmt
    assert fmt in RECOGNISED_FORMATS


@pytest.mark.parametrize(("prefix", "name"), _NOT_FOUND)
def test_recognise_refuses_a_file_failing_its_second_check(
    prefix: bytes, name: str
) -> None:
    assert recognise(prefix, name) is None


@pytest.mark.parametrize(
    ("header", "name", "fmt"),
    [
        (b"\x08\x04\x12\x00", "m.mlmodel", AiModelFormat.COREML),
        (b"\x08\x7f\x12", "M.MLMODEL", AiModelFormat.COREML),
        (b"\x08\x80\x12", "m.mlmodel", AiModelFormat.UNKNOWN),  # version 128
        (b"\x09\x04\x12", "m.mlmodel", AiModelFormat.UNKNOWN),
        (b"\x08\x04\x13", "m.mlmodel", AiModelFormat.UNKNOWN),
        (b"\x08\x04", "m.mlmodel", AiModelFormat.UNKNOWN),
        # the bytes, under a name that is no Core ML suffix: no magic
        (b"\x08\x04\x12", "m.mlpackage", AiModelFormat.UNKNOWN),
        (b"\x08\x04\x12", _ANY_NAME, AiModelFormat.UNKNOWN),
    ],
    ids=["read", "case", "v128", "first", "third", "short", "package", "any-name"],
)
def test_a_coreml_file_is_its_suffix_and_three_bytes(
    header: bytes, name: str, fmt: AiModelFormat
) -> None:
    """``.mlmodel`` admits a file only with ``08 <0x80 12``; the format has
    no magic, so no other name is Core ML."""
    assert detect_ai_model_format_from_header(header, name) is fmt
    if name.lower().endswith(".mlmodel"):
        assert has_coreml_prefix(header) is (fmt is AiModelFormat.COREML)
    else:
        assert has_coreml_prefix(header)


def test_the_openvino_root_is_found_only_within_the_prefix() -> None:
    """A prologue longer than the bytes a scan reads hides the root: it is no
    match, never a read past the bound."""
    comment = b"<!--" + b"x" * PREFIX_BYTES + b"-->"
    root = b'<net version="11"><layers/>'
    assert recognise((comment + root)[:SNIFF_BYTES], "ov.xml") is None
    short = b"<!--" + b"x" * 100 + b"-->" + root
    assert recognise(short, "ov.xml") is AiModelFormat.OPENVINO
    late = b'<net version="11">' + b" " * PREFIX_BYTES + b"<layers/>"
    assert recognise(late[:SNIFF_BYTES], "ov.xml") is None
    assert SNIFF_BYTES >= PREFIX_BYTES


@pytest.mark.parametrize(
    ("name", "expected"),
    [("ov.xml", "ov.bin"), ("a.b.xml", "a.b.bin"), ("d/ov.XML", "ov.bin")],
)
def test_pair_name_is_the_same_stem_with_bin(name: str, expected: str) -> None:
    assert pair_name(name) == expected


@pytest.mark.parametrize("fmt", sorted(UNREAD_FORMATS, key=str), ids=str)
def test_a_read_gives_the_format_and_the_outcome_and_no_fact(
    fmt: AiModelFormat, tmp_path: Path
) -> None:
    """The file is never opened (it does not exist): its entry is its format
    by its name, one ``failed`` / ``no-reader`` outcome naming the file as
    its own content, and no claim, since no fact was taken."""
    meta = REGISTRY_READERS[fmt](tmp_path / "x.file")
    assert meta.format_info.model_format is fmt
    assert meta.format_info.file_name == "x.file"
    assert meta.parameter_count is None  # nothing is guessed
    assert not meta.raw_metadata
    assert meta.provenance == {}  # a fact not taken has no claim
    assert [
        (o.source.label, o.source.kind, o.outcome, o.reason)
        for o in meta.source_outcome
    ] == [("x.file", KIND_ARTIFACT_CONTENT, OUTCOME_FAILED, REASON_NO_READER)]


def test_the_no_reader_pair_is_failed_never_refused_or_tool_missing() -> None:
    """The one pairing every writer uses: Pitloom went to the source and
    took nothing, and no install and no option changes that."""
    assert NO_READER == (OUTCOME_FAILED, REASON_NO_READER)
    assert (OUTCOME_FAILED, REASON_NO_READER) == ("failed", "no-reader")
    made = no_reader_outcome("d/rust_model.ot", "pkg-1.0-py3-none-any.whl")
    assert (made.outcome, made.reason) == NO_READER
    assert made.source.container == "pkg-1.0-py3-none-any.whl"
    assert reason_class(REASON_NO_READER) == "not-able"


@pytest.mark.parametrize(
    ("header", "name", "fmt"),
    [
        (_TFL3, "a.tflite", AiModelFormat.TFLITE),
        (b"\x81", "flax_model.msgpack", AiModelFormat.FLAX),
        (_ZIP, "rust_model.ot", AiModelFormat.RUST_OT),
        # a magic of another format still comes first
        (b"GGUF\x03\0\0\0TFL3" + bytes(20), "a.tflite", AiModelFormat.GGUF),
        # nothing changes for a file that fails its second check
        (bytes(16), "a.tflite", AiModelFormat.UNKNOWN),
        (b"\x81", "flax_model.msgpack.bak", AiModelFormat.UNKNOWN),
        (_ZIP, "rust_model.zip", AiModelFormat.UNKNOWN),
        (b"\x08\x04\x12", "a.onnx", AiModelFormat.ONNX),
        # a read format's suffix decides: TFL3 is no claim
        (_TFL3, "a.onnx", AiModelFormat.ONNX),
        (_TFL3, "a.h5", AiModelFormat.HDF5),
        (_TFL3, "a.gguf", AiModelFormat.UNKNOWN),
        (_TFL3, "a.pt", AiModelFormat.UNKNOWN),
        (_TFL3, "a.SAFETENSORS", AiModelFormat.UNKNOWN),
        # a name no read format has is still recognised
        (_TFL3, "a.bin", AiModelFormat.TFLITE),
        (_TFL3, ".onnx", AiModelFormat.TFLITE),  # a dot file: no suffix
    ],
)
def test_the_header_detector_gives_the_format(
    header: bytes, name: str, fmt: AiModelFormat
) -> None:
    assert detect_ai_model_format_from_header(header, name) is fmt


@pytest.mark.parametrize(
    ("sibling", "fmt"),
    [
        (lambda name: name == "ov.bin", AiModelFormat.OPENVINO),
        (lambda _name: False, AiModelFormat.UNKNOWN),
        (lambda name: name == "other.bin", AiModelFormat.UNKNOWN),
        (None, AiModelFormat.UNKNOWN),
    ],
    ids=["its-bin", "no-file", "another-bin", "unknown"],
)
def test_an_openvino_xml_needs_its_bin_beside_it(
    sibling: object, fmt: AiModelFormat
) -> None:
    found = detect_ai_model_format_from_header(
        _XML,
        "d/ov.xml",
        sibling=sibling,  # type: ignore[arg-type]
    )
    assert found is fmt


def test_the_path_detector_and_the_reader_dispatch_agree(tmp_path: Path) -> None:
    (tmp_path / "ov.xml").write_bytes(_XML)
    assert detect_ai_model_format(tmp_path / "ov.xml") is AiModelFormat.UNKNOWN
    (tmp_path / "ov.bin").write_bytes(b"w")
    assert detect_ai_model_format(tmp_path / "ov.xml") is AiModelFormat.OPENVINO
    meta = read_ai_model(tmp_path / "ov.xml")
    assert meta.format_info.model_format is AiModelFormat.OPENVINO
    assert [o.reason for o in meta.source_outcome] == [REASON_NO_READER]
    (tmp_path / "flax_model.msgpack").write_bytes(b"\x81\xa1a\x01")
    assert read_ai_model(tmp_path / "flax_model.msgpack").format_info.model_format == (
        AiModelFormat.FLAX
    )


@pytest.mark.parametrize("make", ["spelt-otherwise", "a-folder"])
def test_the_bin_must_be_spelt_exactly_and_be_a_file(tmp_path: Path, make: str) -> None:
    (tmp_path / "ov.xml").write_bytes(_XML)
    if make == "a-folder":
        (tmp_path / "ov.bin").mkdir()  # a folder is no weights file
    else:  # a case-insensitive file system lists the name it holds
        (tmp_path / "OV.BIN").write_bytes(b"w")
    assert detect_ai_model_format(tmp_path / "ov.xml") is AiModelFormat.UNKNOWN


def test_beside_finds_a_regular_file_spelt_exactly(tmp_path: Path) -> None:
    model = tmp_path / "ov.xml"
    (tmp_path / "ov.bin").write_bytes(b"w")
    (tmp_path / "dir.bin").mkdir()
    exists = beside(model)
    assert exists("ov.bin")
    assert not exists("OV.BIN")  # every file system answers alike
    assert not exists("dir.bin")  # a directory is no file
    assert not exists("absent.bin")


def test_beside_finds_nothing_in_a_directory_that_cannot_be_listed(
    tmp_path: Path,
) -> None:
    assert not beside(tmp_path / "gone" / "ov.xml")("ov.bin")
