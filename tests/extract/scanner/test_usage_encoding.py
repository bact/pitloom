# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The usage scan reads a script as Python does (its coding cookie or
byte-order mark, else UTF-8), and a bytes path names a model as a str does.

See also: tests/extract/scanner/test_scanner.py (a source that cannot be
read) and :mod:`tests.extract.scanner.test_usage_ast` (the paths).
"""

from __future__ import annotations

import io
import logging

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.model_usage import ModelUsage, UsageAccess
from pitloom.extract._usage_parse import decode_python
from pitloom.extract.scanner import UsageSource, attach_usage_references
from tests.extract.scanner._usage_helpers import accesses

_OPEN = 'open("model.onnx")  # café\n'


def _usages(data: bytes, caplog: pytest.LogCaptureFixture) -> list[ModelUsage]:
    meta = AiModelMetadata(format_info=AiModelFormatInfo(AiModelFormat.ONNX))
    meta.format_info.file_name = "model.onnx"
    source = UsageSource("pkg/a.py", "src/pkg/a.py", lambda: io.BytesIO(data))
    with caplog.at_level(logging.WARNING, logger="pitloom.extract.scanner"):
        attach_usage_references([meta], [source])
    return meta.usage_files


@pytest.mark.parametrize(
    "data",
    [
        b"# -*- coding: latin-1 -*-\n" + _OPEN.encode("latin-1"),
        b"#!/usr/bin/env python\n# coding=cp1252\n" + _OPEN.encode("cp1252"),
        b"\xef\xbb\xbf" + _OPEN.encode("utf-8"),
        _OPEN.encode("utf-8"),
        b"# coding: no-such-codec\n" + _OPEN.encode("utf-8"),
    ],
    ids=["latin-1-cookie", "second-line-cookie", "bom", "utf-8", "unknown-codec"],
)
def test_a_script_is_decoded_as_python_reads_it(
    data: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    assert _usages(data, caplog) == [ModelUsage("pkg/a.py", UsageAccess.READ)]
    assert not caplog.records


@pytest.mark.parametrize(
    "data",
    [
        b"# coding: utf-8\n" + _OPEN.encode("latin-1"),
        _OPEN.encode("latin-1"),
    ],
    ids=["cookie-disagrees", "latin-1-without-cookie"],
)
def test_a_script_python_cannot_decode_is_skipped_with_a_warning(
    data: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    assert not _usages(data, caplog)
    (record,) = caplog.records
    assert "could not read for usage scanning" in record.getMessage()


@pytest.mark.parametrize(
    "raw",
    [b"\x80\n", b"x = 1\n\n\xff\n", b"# coding: utf-8\n\x80\n"],
    ids=["first-line", "after-detection", "declared-utf-8"],
)
def test_decode_python_says_a_byte_utf_8_has_not(raw: bytes) -> None:
    """``not-utf8``, wherever the byte is, never a cookie error."""
    with pytest.raises(UnicodeDecodeError):
        decode_python(raw)


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ('open(b"data/model.pkl")', {UsageAccess.READ}),
        ('open(b"data/model.pkl", "wb")', {UsageAccess.WRITE}),
        ('M = b"data/model.pkl"\nopen(M)', {UsageAccess.READ}),
        ('open(b"data/model\\x00.pkl")', set()),
        ('open(b"data/m\\xff.pkl")', set()),
    ],
    ids=["read", "write", "constant", "nul", "undecodable-other-name"],
)
def test_a_bytes_path_names_a_model(code: str, expected: set[UsageAccess]) -> None:
    assert accesses(code + "\n", "model.pkl", ("data/model.pkl",)) == expected
