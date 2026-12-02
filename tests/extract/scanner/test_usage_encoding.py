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
import warnings

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.model_usage import ModelUsage, UsageAccess
from pitloom.extract._usage_parse import decode_python
from pitloom.extract.scanner import UsageSource, attach_usage_references
from tests.extract.scanner._usage_helpers import accesses

pytestmark = pytest.mark.platform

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
        ("# Auteur: Jos\xe9\n# -*- coding: latin-1 -*-\n" + _OPEN).encode("latin-1"),
        ("# -*- coding: latin-1 -*- Jos\xe9\n" + _OPEN).encode("latin-1"),
        ("#!/usr/bin/python\n# coding: cp1252 \u2014 outil\n" + _OPEN).encode("cp1252"),
        b"# coding: hex\n" + _OPEN.encode("utf-8"),
        b"# coding: rot13\n" + _OPEN.encode("utf-8"),
        b"# coding: undefined\n" + _OPEN.encode("utf-8"),
        b"# coding: utf-16\n" + _OPEN.encode("utf-8"),
        b"# coding:  utf-16\n" + _OPEN.encode("utf-8"),
    ],
    ids=[
        "latin-1-cookie",
        "second-line-cookie",
        "bom",
        "utf-8",
        "unknown-codec",
        "latin-1-byte-above-cookie",
        "latin-1-byte-on-cookie-line",
        "cp1252-byte-on-cookie-line",
        "bytes-codec",
        "str-codec",
        "undefined-codec",
        "utf-16-odd-line",
        "utf-16-even-line",
    ],
)
def test_a_script_is_decoded_as_python_reads_it(
    data: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    """A cookie that names no usable codec is ignored: UTF-8."""
    assert _usages(data, caplog) == [ModelUsage("pkg/a.py", UsageAccess.READ)]
    assert not caplog.records


@pytest.mark.parametrize(
    ("data", "said"),
    [
        (b"# coding: utf-8\n" + _OPEN.encode("latin-1"), "; not UTF-8: "),
        (_OPEN.encode("latin-1"), "; not UTF-8: "),
        (
            b"# coding: ascii\n" + _OPEN.encode("utf-8"),
            "; not text of the encoding its coding cookie names: 'ascii' codec",
        ),
    ],
    ids=["cookie-disagrees", "latin-1-without-cookie", "utf-8-under-ascii-cookie"],
)
def test_a_script_python_cannot_decode_is_skipped_with_a_warning(
    data: bytes, said: str, caplog: pytest.LogCaptureFixture
) -> None:
    assert not _usages(data, caplog)
    (record,) = caplog.records
    assert "could not read for usage scanning" + said in record.getMessage()


def test_a_codec_warning_is_dropped(caplog: pytest.LogCaptureFixture) -> None:
    r"""``unicode_escape`` warns of ``\d``, on the cookie line too."""
    data = b"# coding: unicode_escape \\d\nopen('model.onnx')  # \\d\n"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        usages = _usages(data, caplog)
    assert usages == [ModelUsage("pkg/a.py", UsageAccess.READ)]
    assert not caught and not caplog.records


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
        ('open(b"data/mo\\xffdel.pkl")', set()),
    ],
    ids=["read", "write", "constant", "nul", "undecodable-other-name", "undecodable"],
)
def test_a_bytes_path_names_a_model(code: str, expected: set[UsageAccess]) -> None:
    assert accesses(code + "\n", "model.pkl", ("data/model.pkl",)) == expected
