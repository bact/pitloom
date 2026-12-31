# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for how parse_file_header() decodes a file's head, line by line: a
Python script by its coding cookie or byte-order mark, any other file as
strict UTF-8; only a header line that cannot be decoded is a failure.

See also: tests/extract/test_file_headers.py (the tag rules),
tests/core/models_wheel/test_models_wheel_header_encoding.py and
tests/assemble/test_message_surfaces_file_header.py (the warning).
"""

import logging

import pytest

from pitloom.extract._file_headers import (
    _HEADER_SCAN_MAX_BYTES,
    parse_file_header,
    read_file_header,
)

_NAME = "José García"
_TAG = b"# SPDX-FileCopyrightText: 2020 "
_LATIN_1 = _TAG + _NAME.encode("latin-1") + b"\n"
_COOKIE = b"# -*- coding: latin-1 -*-\n"


@pytest.mark.parametrize(
    ("data", "python"),
    [
        (_COOKIE + _LATIN_1, True),
        (b"#!/usr/bin/env python\n# coding: cp1252\n" + _LATIN_1, True),
        (_TAG + _NAME.encode() + b"\n", True),
        (_TAG + _NAME.encode() + b"\n", False),
        (b"\xef\xbb\xbf" + _TAG + _NAME.encode() + b"\n", True),
        (b"\xef\xbb\xbf" + _TAG + _NAME.encode() + b"\n", False),
    ],
    ids=["cookie", "cookie-line-2", "utf8-py", "utf8", "bom-py", "bom"],
)
def test_header_decoded_as_its_encoding(data: bytes, python: bool) -> None:
    """A cookie decides a script's encoding; UTF-8 otherwise, a byte-order
    mark dropped (it would hide the first line's comment marker)."""
    result = parse_file_header(data, python)
    assert result is not None
    assert result.copyright_text == f"2020 {_NAME}"


@pytest.mark.parametrize(
    ("data", "python"),
    [
        (_LATIN_1, True),
        (_LATIN_1, False),
        # A cookie applies to a script only.
        (_COOKIE + _LATIN_1, False),
        (b"# Copyright 2020 " + _NAME.encode("latin-1") + b"\n", False),
        (b"# COPYRIGHT 2020 " + _NAME.encode("latin-1") + b"\n", False),
        (b" * Copyright Jos\xe9\n", False),  # a block comment's continuation
        # a whole line inside a head cut from a longer file
        (b"# Copyright Jos\xe9\n" + b"x" * 5000, False),
    ],
    ids=[
        "no-cookie-py",
        "not-py",
        "cookie-not-py",
        "bare-copyright",
        "in-caps",
        "star-comment",
        "long-file",
    ],
)
def test_undecodable_header_line_raises(data: bytes, python: bool) -> None:
    """A header line that is not text of its encoding is a read failure: no
    mangled value (``Jos Garca``), the caller warns."""
    with pytest.raises(UnicodeDecodeError) as caught:
        parse_file_header(data, python)
    assert caught.value.object[caught.value.start] == 0xE9  # in the head


def test_readable_header_lines_are_kept_beside_one_that_is_not() -> None:
    """A latin-1 C file whose header lines are ASCII keeps them; its other
    line, unreadable and holding no mark, is left out quietly."""
    data = (
        b"/* SPDX-FileCopyrightText: 2020 Jo\n"
        b" \t\n"
        b" * SPDX-License-Identifier: MIT */\n"
        b'const char *s = "caf\xe9";\n'
    )
    result = parse_file_header(data, False)
    assert result is not None
    assert (result.copyright_text, result.spdx_license_identifier) == ("2020 Jo", "MIT")


def test_a_decoded_line_splits_where_str_splitlines_does() -> None:
    """A form feed inside a line ends it, as ``str.splitlines`` reads it."""
    data = b"# SPDX-License-Identifier: MIT\x0c# SPDX-FileCopyrightText: 2020 A\n"
    result = parse_file_header(data, False)
    assert result is not None
    assert (result.spdx_license_identifier, result.copyright_text) == ("MIT", "2020 A")


@pytest.mark.parametrize(
    "data",
    [
        b"value = '\xe9'\n",
        # a mark only past the 30 non-blank lines read
        b"a,caf\xe9\n" * 60 + b"copyright \xe9\n",
        b"\x80\x81\n" * 40 + b"\xffCopyright",
        # a mark that does not start the line: no header line
        b"\x01\x02\n\x80\x81 \xffCopyright",
    ],
    ids=["no-mark", "csv", "binary", "binary-short"],
)
@pytest.mark.parametrize("python", [True, False], ids=["py", "other"])
def test_undecodable_lines_without_a_read_mark_are_absent(
    data: bytes, python: bool
) -> None:
    """No header line is unreadable: nothing lost, quiet."""
    assert parse_file_header(data, python) is None


@pytest.mark.parametrize("python", [True, False], ids=["py", "other"])
@pytest.mark.parametrize("cut", [1, 2], ids=["cut-1", "cut-2"])
def test_character_cut_at_scan_bound_is_left_out(python: bool, cut: int) -> None:
    """A multi-byte character the scan bound cuts is left out, not a
    failure; the same bytes ending the whole file are one."""
    tagged = b"# SPDX-License-Identifier: MIT\n"
    char = "€".encode()  # three bytes
    pad = b"# Copyright " + b"x" * (_HEADER_SCAN_MAX_BYTES - len(tagged) - 12 - cut)
    result = parse_file_header(tagged + pad + char + b"\n", python)
    assert result is not None
    assert result.spdx_license_identifier == "MIT"
    whole = tagged + pad + char[:cut]
    assert len(whole) == _HEADER_SCAN_MAX_BYTES
    with pytest.raises(UnicodeDecodeError):
        parse_file_header(whole, python)


def test_cookie_character_cut_at_scan_bound_is_left_out() -> None:
    """The bound cuts a character of the cookie's own multi-byte codec."""
    head = b"# coding: shift_jis\n# SPDX-License-Identifier: MIT\n"
    char = "あ".encode("shift_jis")  # two bytes
    pad = b"#" * (_HEADER_SCAN_MAX_BYTES - len(head) - 1) + char
    result = parse_file_header(head + pad + b"\n", True)
    assert result is not None
    assert result.spdx_license_identifier == "MIT"


@pytest.mark.parametrize(
    ("name", "copyright_text", "code"),
    [
        ("pkg/a.py", f"2020 {_NAME}", None),
        # a cookie in a file that is no script is a comment, not a codec
        ("pkg/notes.txt", None, "file-unreadable/not-utf8"),
    ],
    ids=["py", "txt"],
)
def test_read_file_header_uses_a_cookie_for_a_script_only(
    caplog: pytest.LogCaptureFixture,
    name: str,
    copyright_text: str | None,
    code: str | None,
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        result = read_file_header(_COOKIE + _LATIN_1, name, "src/" + name)
    assert (result.copyright_text if result else None) == copyright_text
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes == ([code] if code else [])
    if code:
        assert (
            caplog.records[0]
            .getMessage()
            .startswith(
                f"FILE=src/{name}: could not read for its file header; not UTF-8: "
            )
        )


@pytest.mark.parametrize(
    ("line", "text"),
    [
        (b"https://reader:made-up@host.example/x", "2020 https://***"),
        (b"https://host.example/made-up/licence", "2020 https://host.example/made"),
        (b"https://host:made-up\n# x@host.example/x", "2020 https://host:made"),
    ],
    ids=["credential", "none", "next-line"],
)
@pytest.mark.parametrize("end", [b"\n" + b"y = 1\n" * 99, b""], ids=["more", "end"])
def test_a_header_line_is_not_cut_inside_a_credential(
    line: bytes, text: str, end: bytes
) -> None:
    header = _TAG + line
    start = b"#" * (_HEADER_SCAN_MAX_BYTES - header.index(b"-up") - 1) + b"\n"
    result = parse_file_header(start + header + end)
    assert result is not None
    assert result.copyright_text == text


def test_a_header_line_that_ends_at_the_scan_bound_is_whole() -> None:
    line = _TAG + b"https://host.example\n"
    start = b"#" * (_HEADER_SCAN_MAX_BYTES - len(line) - 1) + b"\n"
    result = parse_file_header(start + line + b"ann@host.example\n")
    assert result is not None
    assert result.copyright_text == "2020 https://host.example"
