# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A file recognised as a format Pitloom reads whose read fails keeps the
entry it had before the format was read (choice B3): the format-only entry,
its digests and sidecars, its weights' facts ``not_measured`` for the reason
the one ``WARNING:`` gives (``model-unreadable``, or ``over-cap``), never a
bare stub (:func:`~pitloom.extract.ai_model.format_roles.keeps_format_only_entry`).

See also: test_scanner_sidecar_only.py (the same entry for a format with no
reader) and tests/extract/test_sidecar_only_surfaces.py (every surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.project import ProjectFile
from pitloom.extract.ai_model import tflite as tflite_adapter
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.sidecar_only import WEIGHT_FIELDS
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import TFLITE_UNREADABLE, fixture_path, make_hf_folder
from tests._wheel_models import write_model_wheel
from tests.fixtures.tflite_build import offset_buffer, shared_buffers

pytestmark = pytest.mark.platform

_F = AiModelFormat
_FORMAT = "Source: {name} | Field: TFL3 at byte offset 4 | Method: magic_bytes"
_FACT = "Source: {name} | Evidence: not_measured | Reason: {reason}"


def _put(folder: Path, data: bytes | None = None, name: str = "tiny.tflite") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    if data is None:
        shutil.copyfile(TFLITE_UNREADABLE, path)
    else:
        path.write_bytes(data)
    return path


def _warnings(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [
        (getattr(r, CODE_ATTR, ""), r.getMessage())
        for r in caplog.records
        if r.levelno >= logging.WARNING
    ]


def _assert_kept(meta: AiModelMetadata, name: str, reason: str) -> None:
    """The format-only entry, its weights' facts not measured for *reason*."""
    assert meta.format_info.model_format is _F.TFLITE
    assert meta.format_info.file_name == name
    assert meta.provenance["format"] == _FORMAT.format(name=name)
    for field in WEIGHT_FIELDS:
        assert meta.provenance[field] == _FACT.format(name=name, reason=reason)
    assert meta.parameter_count is None and not meta.properties


def test_a_lone_file_that_does_not_parse_keeps_its_entry_and_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = _put(tmp_path)
    with caplog.at_level(logging.INFO):
        meta = read_model_file(path, shown="tiny.tflite")
    _assert_kept(meta, "tiny.tflite", "model-unreadable")
    assert _warnings(caplog) == [
        (
            "model-unreadable",
            "FORMAT=tflite FILE=tiny.tflite: failed to extract metadata; not a "
            "readable TensorFlow Lite model: vtable of the table at 28 has size 0",
        )
    ]
    codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    assert "reader-missing" not in codes


def test_the_files_beside_it_still_state_what_they_state(tmp_path: Path) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    (folder / "model.safetensors").unlink()
    meta = read_model_file(_put(folder))
    _assert_kept(meta, "tiny.tflite", "model-unreadable")
    assert meta.type_of_model is not None  # from config.json, as before
    assert "File: config.json" in meta.provenance["type_of_model"]


def test_a_declaration_past_the_end_is_said_by_its_closed_reason(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = _put(tmp_path, offset_buffer(past_end=1), "far.tflite")
    with caplog.at_level(logging.INFO):
        meta = read_model_file(path, shown="far.tflite")
    _assert_kept(meta, "far.tflite", "model-unreadable")
    assert _warnings(caplog) == [
        (
            "model-unreadable",
            "FORMAT=tflite FILE=far.tflite: TF Lite buffer of 33 bytes, past the "
            "end of the file; metadata not read",
        )
    ]


def test_a_file_over_a_bound_keeps_its_entry_with_the_over_cap_reason(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tflite_adapter, "TFLITE_LIMITS", Limits(max_tflite_subgraphs=1))
    path = _put(tmp_path, shared_buffers(), "two.tflite")
    with caplog.at_level(logging.INFO):
        meta = read_model_file(path, shown="two.tflite")
    _assert_kept(meta, "two.tflite", "over-cap")
    assert _warnings(caplog) == [
        (
            "over-cap",
            "FORMAT=tflite FILE=two.tflite: larger than the 1-entry "
            "TFLite-subgraphs cap; metadata not read",
        )
    ]


def test_a_project_scan_and_a_wheel_keep_the_entry_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = tmp_path / "p"
    _put(folder)
    files = [ProjectFile("tiny.tflite", "tiny.tflite", "0" * 64)]
    with caplog.at_level(logging.INFO):
        [scanned] = scan_project_for_ai_models(
            folder, files, scan_usage=False, usage_hint=lambda: False
        )
    _assert_kept(scanned, "tiny.tflite", "model-unreadable")
    wheel = write_model_wheel(
        tmp_path / "dist", {"demo/tiny.tflite": TFLITE_UNREADABLE.read_bytes()}
    )
    with caplog.at_level(logging.INFO):
        [member] = scan_wheel_for_ai_models(
            wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=1 << 20
        )
    _assert_kept(member, "tiny.tflite", "model-unreadable")
    assert [code for code, _ in _warnings(caplog)] == ["model-unreadable"] * 2


def test_a_format_with_no_format_only_entry_still_gets_a_bare_stub(
    tmp_path: Path,
) -> None:
    """The fallback is keyed on the format: a CRFsuite file that does not
    parse (never recognised before its reader) has no ``format`` entry."""
    broken = fixture_path(_F.CRFSUITE).read_bytes()[:60]
    meta = read_model_file(_put(tmp_path, broken, "m.crfsuite"))
    assert meta.format_info.model_format is _F.CRFSUITE
    assert "format" not in meta.provenance
    assert not any(f in meta.provenance for f in WEIGHT_FIELDS)


def test_a_wheel_member_over_the_model_ceiling_keeps_its_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The wheel's per-model ceiling applies to a TensorFlow Lite member as
    to any read format; over it, the member keeps the format-only entry."""
    data = fixture_path(_F.TFLITE).read_bytes()
    wheel = write_model_wheel(tmp_path / "dist", {"demo/m.tflite": data})
    with caplog.at_level(logging.INFO):
        [member] = scan_wheel_for_ai_models(
            wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=len(data) - 1
        )
    _assert_kept(member, "m.tflite", "over-cap")
    [(code, text)] = _warnings(caplog)
    assert code == "over-cap" and "max-model-extract-bytes" in text
