# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for how parse_file_header() decodes a file's head: a Python script
by its coding cookie or byte-order mark, any other file as strict UTF-8.

See also: tests/extract/test_file_headers.py (the tag rules) and
tests/core/models_wheel/test_models_wheel_files.py (the warning a header
that cannot be decoded gets).
"""

import pytest

from pitloom.extract._file_headers import _HEADER_SCAN_MAX_BYTES, parse_file_header

_NAME = "José García"
_TAG = b"# SPDX-FileCopyrightText: 2020 "
_LATIN_1 = _TAG + _NAME.encode("latin-1") + b"\n"


@pytest.mark.parametrize(
    ("data", "python"),
    [
        (b"# -*- coding: latin-1 -*-\n" + _LATIN_1, True),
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
        (b"# -*- coding: latin-1 -*-\n" + _LATIN_1, False),
        (b"# Copyright 2020 " + _NAME.encode("latin-1") + b"\n", False),
    ],
    ids=["no-cookie-py", "not-py", "cookie-not-py", "bare-copyright"],
)
def test_undecodable_header_raises(data: bytes, python: bool) -> None:
    """A head that states a header but is not text of its encoding is a read
    failure: no mangled value (``Jos Garca``), the caller warns."""
    with pytest.raises(UnicodeDecodeError):
        parse_file_header(data, python)


@pytest.mark.parametrize("python", [True, False], ids=["py", "other"])
def test_undecodable_head_without_mark_is_absent(python: bool) -> None:
    """A head with no header mark states no header: nothing lost, quiet."""
    assert parse_file_header(b"value = '\xe9'\n", python) is None


@pytest.mark.parametrize("python", [True, False], ids=["py", "other"])
@pytest.mark.parametrize("cut", [1, 2], ids=["cut-1", "cut-2"])
def test_character_cut_at_scan_bound_is_left_out(python: bool, cut: int) -> None:
    """A multi-byte character the scan bound cuts is left out, not a
    failure; the same bytes ending the whole file are one."""
    tagged = b"# SPDX-License-Identifier: MIT\n"
    char = "€".encode()  # three bytes
    pad = b"#" * (_HEADER_SCAN_MAX_BYTES - len(tagged) - cut) + char
    result = parse_file_header(tagged + pad + b"\n", python)
    assert result is not None
    assert result.spdx_license_identifier == "MIT"
    whole = tagged + pad[: len(pad) - len(char) + cut]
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
