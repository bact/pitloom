# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry of a model file in a format Pitloom recognises but does not read
(Flax, Core ML, OpenVINO IR, ``rust_model.ot``; TensorFlow Lite until it got
its reader, choice U4): its format, digests and sidecars, what it leaves
``not_measured``, the one ``reader-missing`` line per model, and a file that
fails its second check, which is no model, as before.

See also: tests/extract/ai_model/test_sidecar_only.py (the recogniser),
tests/test_sidecar_only_surfaces.py (every surface) and
test_scanner_failed_read.py (the same entry for a TensorFlow Lite file that
does not parse, choice B3).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.project import ProjectFile
from pitloom.extract._model_directory_walk import LFS_POINTER
from pitloom.extract.ai_model.sidecar_only import WEIGHT_FIELDS
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scan_candidates import (
    is_model_candidate_name,
    is_scan_candidate_name,
)
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import make_hf_folder
from tests._wheel_models import write_model_wheel

pytestmark = pytest.mark.platform

_FIXTURES = Path(__file__).parents[2] / "fixtures" / "aimodels"
_NO_READER = "Source: {name} | Evidence: not_measured | Reason: reader-missing"
#: format -> the fixture of its folder, and the files the entry's model has.
_FIXTURE_FILES = {
    AiModelFormat.FLAX: "flax/flax_model.msgpack",
    AiModelFormat.COREML: "coreml/tiny.mlmodel",
    AiModelFormat.OPENVINO: "openvino/openvino_model.xml",
    AiModelFormat.RUST_OT: "rust_ot/rust_model.ot",
}
_FORMATS = pytest.mark.parametrize("fmt", sorted(_FIXTURE_FILES, key=str), ids=str)


def _copy(fmt: AiModelFormat, folder: Path) -> Path:
    """The fixture of *fmt* (and, for OpenVINO, its ``.bin``) in *folder*."""
    folder.mkdir(parents=True, exist_ok=True)
    source = _FIXTURES / _FIXTURE_FILES[fmt]
    for part in source.parent.iterdir():
        if part.suffix not in {".md", ".py"}:
            (folder / part.name).write_bytes(part.read_bytes())
    return folder / source.name


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)]


def _scan(folder: Path, *names: str) -> list[AiModelMetadata]:
    files = [ProjectFile(n, n, "0" * 64) for n in names]
    return scan_project_for_ai_models(
        folder, files, scan_usage=False, usage_hint=lambda: False
    )


@_FORMATS
def test_a_lone_file_is_listed_by_its_format_with_every_weight_fact_unmeasured(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, fmt: AiModelFormat
) -> None:
    path = _copy(fmt, tmp_path)
    with caplog.at_level(logging.INFO):
        meta = read_model_file(path)
    assert meta.format_info.model_format is fmt
    assert meta.format_info.file_name == path.name
    for field in WEIGHT_FIELDS:
        assert meta.provenance[field] == _NO_READER.format(name=path.name)
    # nothing is guessed: no value stands behind a not_measured entry
    assert meta.parameter_count is None and meta.quantization is None
    assert not meta.raw_metadata and not meta.properties
    # no sidecar, so no sidecar fact
    assert meta.type_of_model is None and meta.tokenizer is None
    assert not meta.hyperparameters and meta.base_models is None
    assert _codes(caplog) == ["reader-missing"]


def test_a_format_named_only_says_so_and_a_measured_one_does_not(
    tmp_path: Path,
) -> None:
    declared = {AiModelFormat.FLAX, AiModelFormat.COREML, AiModelFormat.RUST_OT}
    for fmt in _FIXTURE_FILES:
        entry = read_model_file(_copy(fmt, tmp_path / str(fmt))).provenance["format"]
        assert ("Evidence: declared" in entry) is (fmt in declared), entry


@_FORMATS
def test_a_file_with_full_sidecars_gets_what_the_files_beside_it_state(
    tmp_path: Path, fmt: AiModelFormat
) -> None:
    folder = make_hf_folder(tmp_path / "hf", weights_name="model.safetensors")
    expected = read_model_file(folder / "model.safetensors")
    (folder / "model.safetensors").unlink()
    path = _copy(fmt, folder)
    meta = read_model_file(path)
    for field in ("type_of_model", "architecture", "model_family", "hyperparameters"):
        assert getattr(meta, field) == getattr(expected, field), field
    assert meta.type_of_model is not None  # not vacuous
    assert meta.tokenizer == expected.tokenizer
    assert meta.tokenizer is not None and expected.tokenizer is not None
    assert [f.name for f in meta.tokenizer.files] == [
        f.name for f in expected.tokenizer.files
    ]
    assert "File: config.json" in meta.provenance["type_of_model"]
    assert meta.parameter_count is None  # the weights' own fact: not measured
    assert meta.provenance["parameter_count"].endswith("Reason: reader-missing")
    assert expected.parameter_count  # and a read format does have it


@_FORMATS
def test_the_line_is_said_once_per_model_not_once_per_field(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, fmt: AiModelFormat
) -> None:
    folder = make_hf_folder(tmp_path / "a")
    (folder / "model.safetensors").unlink()
    first = _copy(fmt, folder)
    other = _copy(fmt, tmp_path / "b")
    with caplog.at_level(logging.INFO):
        read_model_file(first)
        assert _codes(caplog).count("reader-missing") == 1
        read_model_file(other)
    assert _codes(caplog).count("reader-missing") == 2  # one per model


def test_two_models_in_a_scan_are_listed_and_said_once_each(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    a = _copy(AiModelFormat.RUST_OT, tmp_path)  # unread (U4: not TF Lite)
    b = _copy(AiModelFormat.FLAX, tmp_path)
    with caplog.at_level(logging.INFO):
        models = _scan(tmp_path, a.name, b.name)
    assert [m.format_info.model_format for m in models] == [
        AiModelFormat.FLAX,  # the scan's order: by path
        AiModelFormat.RUST_OT,
    ]
    assert _codes(caplog) == ["reader-missing", "reader-missing"]


_FAILING = [
    ("a.tflite", bytes(16)),
    ("a.tflite", b"TFL3" + bytes(12)),
    ("flax_model.msgpack", b"\x91\x01"),
    ("flax_model.msgpack", b""),
    ("a.mlmodel", b"\x08\x80\x12\x00"),
    ("rust_model.ot", bytes(12)),
    ("a.xml", b"<?xml version='1.0'?><project/>"),
    ("a.xml", b""),
]


@pytest.mark.parametrize(("name", "data"), _FAILING)
def test_a_file_failing_its_second_check_is_no_model_and_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, data: bytes
) -> None:
    (tmp_path / name).write_bytes(data)
    (tmp_path / "a.bin").write_bytes(b"w")  # a weights file beside, whatever the name
    with caplog.at_level(logging.DEBUG):
        models = _scan(tmp_path, name)
    assert not models
    assert [r for r in caplog.records if r.levelno >= logging.INFO] == []
    with pytest.raises(ValueError, match="not an AI model file of a supported"):
        read_model_file(tmp_path / name)


def test_an_openvino_xml_without_its_bin_is_no_model_and_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    xml = _copy(AiModelFormat.OPENVINO, tmp_path)
    (tmp_path / "openvino_model.bin").unlink()
    (tmp_path / "other.bin").write_bytes(b"w")  # not the same stem
    with caplog.at_level(logging.DEBUG):
        assert not _scan(tmp_path, xml.name)
    assert [r for r in caplog.records if r.levelno >= logging.INFO] == []
    with pytest.raises(ValueError, match="not an AI model file"):
        read_model_file(xml)
    (tmp_path / "openvino_model.bin").write_bytes(b"w")
    # the project's list says what is beside it, as the wheel built from it
    assert not _scan(tmp_path, xml.name)
    assert len(_scan(tmp_path, xml.name, "openvino_model.bin")) == 1


def test_the_openvino_pair_is_one_model_with_both_files_digested(
    tmp_path: Path,
) -> None:
    xml = _copy(AiModelFormat.OPENVINO, tmp_path)
    weights = (tmp_path / "openvino_model.bin").read_bytes()
    meta = read_model_file(xml)
    assert meta.format_info.file_name == "openvino_model.xml"  # the model file
    (bin_file,) = meta.companion_files
    assert (bin_file.name, bin_file.role) == ("openvino_model.bin", "weights")
    assert bin_file.sha256 == hashlib.sha256(weights).hexdigest()
    assert bin_file.sha512 == hashlib.sha512(weights).hexdigest()
    [other] = [
        m
        for m in _scan(tmp_path, xml.name, "openvino_model.bin")
        if m.format_info.model_format is AiModelFormat.OPENVINO
    ]
    assert other.companion_files == meta.companion_files
    # a lone file of another format has no companion
    assert (
        read_model_file(_copy(AiModelFormat.FLAX, tmp_path / "t")).companion_files == []
    )


def test_an_empty_bin_is_a_file_with_the_digest_of_nothing(tmp_path: Path) -> None:
    xml = _copy(AiModelFormat.OPENVINO, tmp_path)
    (tmp_path / "openvino_model.bin").write_bytes(b"")
    (bin_file,) = read_model_file(xml).companion_files
    assert bin_file.sha256 == hashlib.sha256(b"").hexdigest()


def test_a_bin_that_cannot_be_hashed_is_listed_without_digests_and_warned_of(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise PermissionError(13, "Permission denied")

    xml = _copy(AiModelFormat.OPENVINO, tmp_path)
    monkeypatch.setattr("pitloom.extract._model_directory_walk.open_regular", refuse)
    with caplog.at_level(logging.INFO):
        meta = read_model_file(xml)
    (bin_file,) = meta.companion_files
    assert (bin_file.name, bin_file.sha256, bin_file.sha512) == (
        "openvino_model.bin",
        None,
        None,
    )
    assert _codes(caplog) == ["file-unreadable", "reader-missing"]
    message = caplog.records[0].getMessage()
    assert "openvino_model.bin" in message


def test_a_bin_that_is_a_git_lfs_pointer_says_so_as_a_directory_file_does(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An OpenVINO ``.bin`` left a Git LFS pointer: no digest, and the
    reason a model directory's file records (one helper), not a bare
    missing hash; nothing more said than for any pointer beside a model."""
    xml = _copy(AiModelFormat.OPENVINO, tmp_path)
    (tmp_path / "openvino_model.bin").write_bytes(
        b"version https://git-lfs.github.com/spec/v1\n"
        b"oid sha256:" + b"a" * 64 + b"\nsize 12345\n"
    )
    with caplog.at_level(logging.INFO):
        (bin_file,) = read_model_file(xml).companion_files
    assert (bin_file.sha256, bin_file.unmeasured) == (None, LFS_POINTER)
    assert _codes(caplog) == ["reader-missing"]


def _wheel_models(tmp_path: Path, members: dict[str, bytes]) -> list[AiModelMetadata]:
    wheel = write_model_wheel(tmp_path / "dist", members)
    return scan_wheel_for_ai_models(
        wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=1 << 20
    )


def test_a_wheel_lists_each_format_and_pairs_an_openvino_xml_with_its_bin(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    members = {
        f"demo/{Path(rel).name}": (_FIXTURES / rel).read_bytes()
        for rel in _FIXTURE_FILES.values()
    }
    members["demo/openvino_model.bin"] = (
        _FIXTURES / "openvino/openvino_model.bin"
    ).read_bytes()
    members["demo/pom.xml"] = b"<project/>"
    with caplog.at_level(logging.INFO):
        models = _wheel_models(tmp_path, members)
    assert sorted(str(m.format_info.model_format) for m in models) == sorted(
        str(f) for f in _FIXTURE_FILES
    )
    assert _codes(caplog).count("reader-missing") == len(_FIXTURE_FILES)
    [ov] = [m for m in models if m.format_info.model_format is AiModelFormat.OPENVINO]
    # a wheel member is not read here: its digest comes from the wheel's files
    assert [(f.name, f.sha256) for f in ov.companion_files] == [
        ("openvino_model.bin", None)
    ]
    for meta in models:
        assert meta.provenance["parameter_count"].endswith("Reason: reader-missing")


def test_a_wheel_xml_without_its_bin_in_the_same_folder_is_no_model(
    tmp_path: Path,
) -> None:
    xml = (_FIXTURES / "openvino/openvino_model.xml").read_bytes()
    members: dict[str, Any] = {
        "demo/a/openvino_model.xml": xml,
        "demo/b/openvino_model.bin": b"w",  # another folder
    }
    assert not _wheel_models(tmp_path, members)


@pytest.mark.parametrize(
    ("name", "scan", "folder"),
    [
        ("a.safetensors", True, True),
        ("a.bin", True, True),
        ("a.tflite", True, False),
        ("a.MLMODEL", True, False),
        ("flax_model.msgpack", True, False),
        ("rust_model.ot", True, False),
        ("a.xml", True, False),
        ("a.txt", False, False),
        ("a.tflite.bak", False, False),
    ],
)
def test_a_scan_sniffs_the_suffixes_of_an_unread_format_and_a_git_hint_does_not(
    name: str, scan: bool, folder: bool
) -> None:
    assert is_scan_candidate_name(name) is scan
    assert is_model_candidate_name(name) is folder
