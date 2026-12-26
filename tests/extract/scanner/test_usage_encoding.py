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
from pitloom.extract._usage_parse import _reads_ascii, decode_python
from pitloom.extract.scan_candidates import UsageSource
from pitloom.extract.scanner import attach_usage_references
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
        ("# hello\r# coding: latin-1\r" + _OPEN).encode("latin-1"),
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
        "cr-line-ends",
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
        (
            b"# hello\rs = 'coding: latin-1'\r" + _OPEN.encode("latin-1"),
            "; not UTF-8: ",
        ),
    ],
    ids=[
        "cookie-disagrees",
        "latin-1-without-cookie",
        "utf-8-under-ascii-cookie",
        "cr-third-line-is-no-cookie",
    ],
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


_READ = {UsageAccess.READ}
_WRITE = {UsageAccess.WRITE}
_UNKNOWN = {UsageAccess.UNKNOWN}


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ('open(b"data/model.pkl")', _READ),
        ('open(b"data/model.pkl", "wb")', _WRITE),
        ('M = b"data/model.pkl"\nopen(M)', _READ),
        ('def f(m=b"data/model.pkl"):\n    open(m)', _READ),
        ('open(b"data/" + b"model.pkl")', _READ),
        ('D = b"data/"\nopen(D + b"model.pkl")', _READ),
        ('open(d + b"/model.pkl")', _READ),
        ('import os\nopen(os.path.join(b"data", b"model.pkl"))', _READ),
        ('import os\nopen(os.path.join(d, b"model.pkl"))', _READ),
        ('import os\nopen(os.path.abspath(b"data/model.pkl"))', _READ),
        ('open(b"data/model\\x00.pkl")', set()),
        ('open(b"data/m\\xff.pkl")', set()),
        ('open(b"data/mo\\xffdel.pkl")', set()),
    ],
    ids=[
        "read",
        "write",
        "constant",
        "default",
        "bytes-plus-bytes",
        "constant-plus-bytes",
        "unknown-plus-bytes",
        "join-of-bytes",
        "join-unknown-and-bytes",
        "path-function",
        "nul",
        "undecodable-other-name",
        "undecodable",
    ],
)
def test_a_bytes_path_names_a_model(code: str, expected: set[UsageAccess]) -> None:
    assert accesses(code + "\n", "model.pkl", ("data/model.pkl",)) == expected


@pytest.mark.parametrize(
    "code",
    [
        """open(f"{b'model.pkl'}")""",
        """open(f"{b'data/model.pkl'!s}")""",
        'open("%s" % b"model.pkl")',
        'open("%(m)s" % {"m": b"data/model.pkl"})',
        'open(b"%s" % b"data/model.pkl")',
        'open("{}".format(b"model.pkl"))',
        'open("{m}".format(m=b"data/model.pkl"))',
        'open("data/" + b"model.pkl")',
        'open(b"data/" + "model.pkl")',
        'D = b"data/"\nopen(D + "model.pkl")',
        'import os\nopen(os.path.join("data", b"model.pkl"))',
        'import os\nopen(os.path.join(b"data", "model.pkl"))',
        'from pathlib import Path\nopen(Path(b"data/model.pkl"))',
        'from pathlib import Path\nopen(Path("data", b"model.pkl"))',
        'from pathlib import Path\nopen(Path("data") / b"model.pkl")',
        'from pathlib import Path\nopen(Path("data").joinpath(b"model.pkl"))',
        'open(str(b"data/model.pkl"))',
    ],
    ids=[
        "f-string",
        "f-string-str-conversion",
        "percent",
        "percent-mapping",
        "bytes-percent",
        "format",
        "format-keyword",
        "str-plus-bytes",
        "bytes-plus-str",
        "bytes-constant-plus-str",
        "join-str-bytes",
        "join-bytes-str",
        "path",
        "path-parts",
        "path-div",
        "joinpath",
        "str-call",
    ],
)
def test_bytes_where_python_takes_no_bytes_path_name_no_model(code: str) -> None:
    """Python formats the bytes as their ``repr`` or raises ``TypeError``."""
    assert not accesses(code + "\n", "model.pkl", ("data/model.pkl",))


@pytest.mark.parametrize(
    "code",
    [
        'open("data/model.pkl", b"w")',
        'open("data/model.pkl", mode=b"wb")',
        'W = b"w"\nopen("data/model.pkl", W)',
        'import tarfile\ntarfile.open("data/model.pkl", b"w:gz")',
    ],
    ids=["positional", "keyword", "constant", "tarfile"],
)
def test_a_bytes_mode_is_no_mode(code: str) -> None:
    """Python refuses it (``TypeError``), so the access is not known."""
    assert accesses(code + "\n", "model.pkl", ("data/model.pkl",)) == _UNKNOWN


@pytest.mark.parametrize(
    ("codec", "reads"),
    [
        ("latin-1", True),
        ("hex", False),
        ("undefined", False),
        ("utf-16", False),
        ("no-such-codec", False),
    ],
)
def test_a_codec_that_does_not_read_ascii_is_refused(codec: str, reads: bool) -> None:
    """On every Python: a later one refuses some of them before this check."""
    assert _reads_ascii(codec, b"# coding: x\n") is reads
