# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.json_encoding`.

See also: tests/assemble/test_sbom_not_utf8.py (the lines that say it).
"""

from __future__ import annotations

import codecs

import pytest

from pitloom.core.json_encoding import encoded_as_utf8, proven_encoding

_TEXT = '{"a": "\u00e9"}'


@pytest.mark.parametrize(
    ("data", "proven", "utf8"),
    [
        (_TEXT.encode(), None, True),
        (codecs.BOM_UTF8 + _TEXT.encode(), None, True),
        (b"", None, True),
        (b"{", None, True),
        (_TEXT.encode("latin-1"), None, False),
        (codecs.BOM_UTF16_LE + _TEXT.encode("utf-16-le"), "UTF-16", False),
        (codecs.BOM_UTF16_BE + _TEXT.encode("utf-16-be"), "UTF-16", False),
        (_TEXT.encode("utf-16-le"), "UTF-16", False),
        (_TEXT.encode("utf-16-be"), "UTF-16", False),
        # Its mark starts with the UTF-16 one.
        (codecs.BOM_UTF32_LE + _TEXT.encode("utf-32-le"), "UTF-32", False),
        (codecs.BOM_UTF32_BE + _TEXT.encode("utf-32-be"), "UTF-32", False),
        (_TEXT.encode("utf-32-le"), "UTF-32", False),
        (_TEXT.encode("utf-32-be"), "UTF-32", False),
        (codecs.BOM_UTF16_LE, "UTF-16", False),
        (codecs.BOM_UTF16_LE + b"{", "UTF-16", False),
        # Zeros that are no pattern prove nothing, and are UTF-8.
        (b"{\0", None, True),
        (b"\0\0\0\0", None, True),
        (b"{\0\0a", None, True),
    ],
    ids=lambda value: repr(value)[:40],
)
def test_only_proof_names_an_encoding(
    data: bytes, proven: str | None, utf8: bool
) -> None:
    assert (proven_encoding(data), encoded_as_utf8(data)) == (proven, utf8)
