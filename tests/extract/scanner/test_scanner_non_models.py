# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A candidate whose header does not confirm a model gives no entry: silent
when it is simply not one, one ``WARNING:`` when the header contradicts a
model suffix. The reader is never run.

See also: :mod:`tests.extract.scanner.test_scanner` (the rest of the policy)
and :mod:`tests.extract.scanner.test_scanner_path_config` (``.pth`` text).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import contextlib
import dataclasses
import logging
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.lfs_pointer import parse_lfs_pointer
from pitloom.extract.scan_candidates import ModelCandidate
from pitloom.extract.scanner import discover_ai_models
from tests._lfs import lfs_pointer_bytes
from tests.warning_helpers import logged_warnings

_LOGGER_NAME = "pitloom.extract.scanner"
_READ = "pitloom.extract._model_file_read.read_ai_model"
_GGUF = AiModelFormat.GGUF.magic or b""


def _cand(dist: str, phys: str | None = None, header: bytes = b"") -> ModelCandidate:
    return ModelCandidate(
        distribution_path=dist,
        physical_path=phys or dist,
        sniff=Mock(return_value=header),
        materialize=lambda: contextlib.nullcontext(Path("unused")),
    )


_LFS = b"version https://git-lfs.github.com/spec/v1\n"
_LOOKS = "header looks like a Git LFS pointer but is not a valid one"
_LFS_WARNING = f"%sFILE=src/%s: {_LOOKS}; "
_NOT_FMT_WARNING = "FORMAT=gguf FILE=src/m.gguf: header is not gguf; "


@pytest.mark.parametrize(
    ("dist", "header", "warns"),
    [
        # simply not a model: silent (``.pth`` text is path configuration)
        ("pkg/notes.bin", b"plain text", None),
        ("pkg/a.zip", b"PK\x03\x04", None),
        ("pkg/a.bin", b"", None),
        ("pkg/a.bin", _GGUF[:-1], None),
        ("m.onnx", b"", None),  # absent, empty or a directory
        ("m.gguf", b"", None),
        ("m.bin", b"text", None),
        # ``.model`` is shared (SentencePiece): as silent as a non-model .bin
        ("pkg/spiece.model", b"\n\x0f" + bytes(32), None),
        ("m.model", b"", None),
        ("m.pth", b"import os\n", None),
        # the header contradicts the suffix: one WARNING
        ("m.gguf", b"plain text", _NOT_FMT_WARNING),
        ("m.crfsuite", b"plain text", _NOT_FMT_WARNING.replace("gguf", "crfsuite")),
        # TensorFlow Lite's identifier is at offset 4: at 0, or absent, no
        # model under its own suffix either
        ("m.tflite", b"TFL3" + bytes(12), _NOT_FMT_WARNING.replace("gguf", "tflite")),
        ("m.tflite", bytes(16), _NOT_FMT_WARNING.replace("gguf", "tflite")),
        # an exact pointer opening whose whole file is not known to be a
        # valid pointer is a defect, said per file, under any candidate
        # suffix: a magic one, one that admits any header, PyTorch's, and one
        # that names no format (no FORMAT= to give)
        ("m.gguf", _LFS, _LFS_WARNING % ("FORMAT=gguf ", "m.gguf")),
        ("m.onnx", _LFS, _LFS_WARNING % ("FORMAT=onnx ", "m.onnx")),
        ("m.pt", _LFS, _LFS_WARNING % ("FORMAT=pytorch ", "m.pt")),
        ("m.bin", _LFS, _LFS_WARNING % ("", "m.bin")),
        ("m.model", _LFS, _LFS_WARNING % ("", "m.model")),
        ("m.zip", _LFS, _LFS_WARNING % ("", "m.zip")),
    ],
)
def test_discover_lists_no_entry_for_a_non_model_and_warns_only_on_a_contradiction(
    caplog: pytest.LogCaptureFixture, dist: str, header: bytes, warns: str | None
) -> None:
    with patch(_READ, autospec=True) as reader:
        with caplog.at_level(logging.DEBUG, logger=_LOGGER_NAME):
            found = discover_ai_models([_cand(dist, f"src/{dist}", header=header)])
    assert not found
    reader.assert_not_called()
    messages = logged_warnings(caplog)
    assert len(messages) == (warns is not None)
    if warns is not None:
        assert messages[0] == warns + "not listed as an AI model"


@pytest.mark.parametrize(
    ("whole", "warnings"),
    [("valid", 0), ("malformed", 1), ("unknown", 1)],
)
@pytest.mark.parametrize("dist", ["m.gguf", "m.onnx", "m.bin", "m.model", "m.zip"])
def test_a_whole_valid_pointer_is_said_by_the_run_not_per_file(
    caplog: pytest.LogCaptureFixture, dist: str, whole: str, warnings: int
) -> None:
    """The per-file line drops to DEBUG only when the whole file parses as a
    pointer; an opening with a bad rest, or a candidate that cannot say,
    keeps its WARNING."""
    data = lfs_pointer_bytes(b"w") if whole == "valid" else _LFS + b"oid x\n"
    candidate = _cand(dist, header=data[:52])
    if whole != "unknown":
        candidate = dataclasses.replace(
            candidate, pointer=lambda: parse_lfs_pointer(data)
        )
    with caplog.at_level(logging.DEBUG, logger=_LOGGER_NAME):
        assert not discover_ai_models([candidate])
    assert len(logged_warnings(caplog)) == warnings
    said = "header is a Git LFS pointer;" if whole == "valid" else _LOOKS
    assert said in caplog.text
