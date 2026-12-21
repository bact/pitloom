# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the classic PyTorch reader says a ``.pt`` file is, from its first
bytes: a ZIP archive cut short is a broken container (``failed``,
``source-malformed``), never a ``raw pickle``; ``raw pickle`` only for a
file opening with a pickle's PROTO opcode. Every input is bytes written
here; nothing is unpickled.

See also: tests/extract/ai_model/test_pytorch.py (the reader),
tests/extract/scanner/test_scanner_limit_outcomes.py (the outcome rules).
"""

from __future__ import annotations

import io
import logging
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.claim import SourceOutcome, SourceRef
from pitloom.core.model_format_recognition import BY_SUFFIX, FormatRecognition
from pitloom.extract import scanner
from pitloom.extract._model_named import read_model_file
from pitloom.extract.ai_model import read_ai_model
from pitloom.extract.ai_model.pytorch import read_pytorch
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import code_of
from tests.extract.ai_model.entry_text import made

pytestmark = pytest.mark.platform  # model files on disk

_NAME = "m.pt"
_FORMAT_DETAIL = "property.format_detail"
#: A raw pickle's opening, then STOP: never loaded, only looked at.
_RAW_PICKLE = b"\x80\x02."
#: Fixed bytes that open no ZIP archive and no pickle.
_NOISE = bytes(range(70))
#: A whole ZIP archive with no member: the end record alone.
_EMPTY_ZIP = b"PK\x05\x06" + bytes(18)
_NO_FICKLING = {"fickling": None, "fickling.fickle": None}


def _archive() -> bytes:
    """A stored two-member PyTorch-shaped ZIP archive with fixed dates."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for name, data in (
            ("archive/data.pkl", b"\x80\x02}q\x00."),
            ("archive/version", b"3\n"),
        ):
            zf.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), data)
    return buf.getvalue()


def _cut_inside_directory() -> bytes:
    data = _archive()
    return data[: data.index(b"PK\x01\x02") + 20]


def _write(folder: Path, data: bytes) -> Path:
    path = folder / _NAME
    path.write_bytes(data)
    return path


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    found = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    return [code for code in found if code is not None]


@pytest.mark.parametrize(
    "data",
    [_archive()[:70], _cut_inside_directory()],
    ids=["cut-after-local-header", "cut-inside-directory"],
)
def test_a_cut_zip_is_a_broken_container_not_a_raw_pickle(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, data: bytes
) -> None:
    assert data.startswith(b"PK\x03\x04")
    assert not zipfile.is_zipfile(io.BytesIO(data))  # the trap: no end record
    with caplog.at_level(logging.WARNING):
        model = read_model_file(_write(tmp_path, data))
    source = SourceRef(label=_NAME, kind="artifact-content")
    assert model.source_outcome == [
        SourceOutcome(source=source, outcome="failed", reason="source-malformed")
    ]
    assert "format_detail" not in model.properties
    assert _FORMAT_DETAIL not in model.provenance
    assert _codes(caplog) == ["model-unreadable"]


def test_a_whole_zip_with_no_member_is_read_as_an_archive(tmp_path: Path) -> None:
    model = read_model_file(_write(tmp_path, _EMPTY_ZIP))
    assert model.source_outcome == []
    assert model.properties["archive_member_count"] == "0"
    assert "format_detail" not in model.properties


@pytest.mark.parametrize(
    ("data", "line"),
    [(_NOISE, "not an AI model"), (b"", "file is empty")],
    ids=["noise", "empty"],
)
def test_noise_and_an_empty_file_are_refused(
    tmp_path: Path, data: bytes, line: str
) -> None:
    with pytest.raises(ValueError, match=line) as caught:
        read_model_file(_write(tmp_path, data))
    assert code_of(caught.value) == "model-wrong-format"


def test_a_raw_pickle_opening_is_still_a_raw_pickle(tmp_path: Path) -> None:
    with patch.dict("sys.modules", _NO_FICKLING):
        model = read_model_file(_write(tmp_path, _RAW_PICKLE))
    assert model.source_outcome == []
    assert model.properties["format_detail"] == "raw pickle"
    assert model.provenance[_FORMAT_DETAIL] == made(_NAME, None, "format-signature")


@pytest.mark.parametrize(
    "data",
    [_RAW_PICKLE, b"\x80\x05."],
    ids=["protocol-2", "protocol-5"],
)
def test_the_reader_claims_raw_pickle_for_a_pickle_opening(
    tmp_path: Path, data: bytes
) -> None:
    with patch.dict("sys.modules", _NO_FICKLING):
        meta = read_pytorch(_write(tmp_path, data))
    assert meta.properties["format_detail"] == "raw pickle"
    assert _FORMAT_DETAIL in meta.provenance


_NEITHER = pytest.mark.parametrize(
    "data",
    [b"\x80\x01.", b"\x80\x06.", _NOISE, b"junk" + _archive()],
    ids=["protocol-1", "protocol-6", "noise", "junk-then-archive"],
)


@_NEITHER
def test_a_file_opening_as_neither_is_not_read(tmp_path: Path, data: bytes) -> None:
    """Named by the caller as PyTorch, past the header check: a file that
    opens as neither a ZIP archive nor a pickle is refused, not read as an
    empty model."""
    path = _write(tmp_path, data)
    with pytest.raises(ValueError, match="neither a ZIP archive nor a pickle"):
        read_pytorch(path)
    with pytest.raises(ValueError, match="neither a ZIP archive nor a pickle"):
        read_ai_model(path, model_format=AiModelFormat.PYTORCH)


@_NEITHER
def test_a_scan_forced_to_pytorch_records_the_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    data: bytes,
) -> None:
    """The shared route of a scan, the format forced past the header
    check: the reader's refusal is the file's ``failed`` outcome."""
    forced = FormatRecognition(AiModelFormat.PYTORCH, BY_SUFFIX)
    monkeypatch.setattr(scanner, "sniff_recognition", lambda _c: forced)
    with caplog.at_level(logging.WARNING):
        model = read_model_file(_write(tmp_path, data))
    source = SourceRef(label=_NAME, kind="artifact-content")
    assert model.source_outcome == [
        SourceOutcome(source=source, outcome="failed", reason="source-malformed")
    ]
    assert model.properties == {}
    assert _codes(caplog) == ["model-unreadable"]
