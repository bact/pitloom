# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``.mlmodel`` recognised as Core ML whose read fails keeps the entry it
had before Core ML was read (choice B3), as a TensorFlow Lite file does:
the format-only entry (its format declared by name and leading bytes), its
digests and sidecars, its weights' facts ``not_measured`` for the reason the
one ``WARNING:`` gives (``model-unreadable``, or ``over-cap``), and neither
``reader-missing`` nor ``weight-reader-missing``.

See also: test_scanner_failed_read.py (the TensorFlow Lite cases and the
bare stub of a format with no format-only entry) and
tests/extract/test_coreml_surfaces.py (every surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.project import ProjectFile
from pitloom.extract.ai_model import coreml as coreml_adapter
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.sidecar_only import WEIGHT_FIELDS, recognise
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import COREML_UNREADABLE, fixture_path, make_hf_folder
from tests._wheel_models import write_model_wheel

pytestmark = pytest.mark.platform

_FORMAT = (
    "Source: {name} | Field: file name and first bytes | "
    "Method: file_name_and_leading_bytes | Evidence: declared"
)
_FACT = "Source: {name} | Evidence: not_measured | Reason: {reason}"
_UNREADABLE_TEXT = (
    "FORMAT=coreml FILE={name}: failed to extract metadata; not a readable "
    "Core ML model: field 2 declares 16383 bytes, past the end of its message"
)
#: The codes a failed read must not say beside its one warning.
_NOT_SAID = {"reader-missing", "weight-reader-missing"}


def _put(
    folder: Path, data: bytes = COREML_UNREADABLE, name: str = "m.mlmodel"
) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(data)
    return path


def _warnings(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [
        (getattr(r, CODE_ATTR, ""), r.getMessage())
        for r in caplog.records
        if r.levelno >= logging.WARNING
    ]


def _codes(caplog: pytest.LogCaptureFixture) -> set[str]:
    return {getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)}


def _assert_kept(meta: AiModelMetadata, name: str, reason: str) -> None:
    """The format-only entry, its weights' facts not measured for *reason*,
    and nothing of a read: no description, inputs or properties."""
    assert meta.format_info.model_format is AiModelFormat.COREML
    assert meta.format_info.file_name == name
    assert meta.format_info.format_version is None
    assert meta.provenance["format"] == _FORMAT.format(name=name)
    for field in WEIGHT_FIELDS:
        assert meta.provenance[field] == _FACT.format(name=name, reason=reason)
    assert meta.parameter_count is None and not meta.properties
    assert meta.description is None and not meta.inputs and not meta.outputs


def test_the_unparseable_bytes_are_recognised_and_do_not_parse(
    tmp_path: Path,
) -> None:
    """Not vacuous: the bytes pass recognition (so the reader is asked)."""
    assert recognise(COREML_UNREADABLE, "m.mlmodel") is AiModelFormat.COREML
    with pytest.raises(ValueError, match="not a readable Core ML model"):
        coreml_adapter.read_coreml(_put(tmp_path))


def test_a_lone_file_that_does_not_parse_keeps_its_entry_and_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = _put(tmp_path)
    with caplog.at_level(logging.INFO):
        meta = read_model_file(path, shown="m.mlmodel")
    _assert_kept(meta, "m.mlmodel", "model-unreadable")
    assert _warnings(caplog) == [
        ("model-unreadable", _UNREADABLE_TEXT.format(name="m.mlmodel"))
    ]
    assert not _codes(caplog) & _NOT_SAID


def test_the_files_beside_it_still_state_what_they_state(tmp_path: Path) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    (folder / "model.safetensors").unlink()
    meta = read_model_file(_put(folder))
    _assert_kept(meta, "m.mlmodel", "model-unreadable")
    assert meta.type_of_model is not None  # from config.json, as before
    assert "File: config.json" in meta.provenance["type_of_model"]


def test_a_file_over_the_work_budget_keeps_its_entry_with_the_over_cap_reason(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The budget spent before the ML Program walk refuses the file
    (``ModelOverCap``): the entry it had, reason ``over-cap``."""
    monkeypatch.setattr(coreml_adapter, "COREML_LIMITS", Limits(max_coreml_work=10))
    data = fixture_path(AiModelFormat.COREML).read_bytes()
    path = _put(tmp_path, data, "s.mlmodel")
    with caplog.at_level(logging.INFO):
        meta = read_model_file(path, shown="s.mlmodel")
    _assert_kept(meta, "s.mlmodel", "over-cap")
    assert _warnings(caplog) == [
        (
            "over-cap",
            "FORMAT=coreml FILE=s.mlmodel: larger than the 10-unit Core-ML-read "
            "cap; metadata not read",
        )
    ]
    assert not _codes(caplog) & _NOT_SAID


def test_a_project_scan_and_a_wheel_keep_the_entry_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = tmp_path / "p"
    _put(folder)
    files = [ProjectFile("m.mlmodel", "m.mlmodel", "0" * 64)]
    with caplog.at_level(logging.INFO):
        [scanned] = scan_project_for_ai_models(
            folder, files, scan_usage=False, usage_hint=lambda: False
        )
    _assert_kept(scanned, "m.mlmodel", "model-unreadable")
    wheel = write_model_wheel(tmp_path / "dist", {"demo/m.mlmodel": COREML_UNREADABLE})
    with caplog.at_level(logging.INFO):
        [member] = scan_wheel_for_ai_models(
            wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=1 << 20
        )
    _assert_kept(member, "m.mlmodel", "model-unreadable")
    assert _warnings(caplog) == [
        ("model-unreadable", _UNREADABLE_TEXT.format(name="m.mlmodel")),
        ("model-unreadable", _UNREADABLE_TEXT.format(name="demo/m.mlmodel")),
    ]
    assert not _codes(caplog) & _NOT_SAID


def test_a_wheel_member_over_the_model_ceiling_keeps_its_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The wheel's per-model ceiling applies to a Core ML member as to any
    read format; over it, the member keeps the format-only entry."""
    data = fixture_path(AiModelFormat.COREML).read_bytes()
    wheel = write_model_wheel(tmp_path / "dist", {"demo/m.mlmodel": data})
    with caplog.at_level(logging.INFO):
        [member] = scan_wheel_for_ai_models(
            wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=len(data) - 1
        )
    _assert_kept(member, "m.mlmodel", "over-cap")
    [(code, text)] = _warnings(caplog)
    assert code == "over-cap" and "max-model-extract-bytes" in text
