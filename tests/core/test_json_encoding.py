# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.json_encoding`.

See also: tests/assemble/test_sbom_not_utf8.py (the lines that say it).
"""

from __future__ import annotations

import codecs
import json

import pytest

from pitloom.core.json_encoding import encoded_as_utf8, parser_limit, proven_encoding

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


class _HookError(ValueError):
    """A refusal by a caller's ``json.loads`` hook."""


@pytest.mark.parametrize(
    ("exc", "said"),
    [
        (RecursionError("maximum"), "arrays and objects nested too deeply"),
        (
            ValueError("Exceeds ...; use sys.set_int_max_str_digits() to increase"),
            "an integer of too many digits",
        ),
        (ValueError("model.json is not an object"), None),
        (json.JSONDecodeError("Expecting", "", 0), None),
        (UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid"), None),
        (_HookError("NaN is not a JSON value"), None),
        (OSError("gone"), None),
    ],
    ids=lambda value: type(value).__name__,
)
def test_only_a_limit_of_the_parser_is_one(exc: Exception, said: str | None) -> None:
    limit = parser_limit(exc)
    assert said == (None if limit is None else str(limit))


def test_the_parser_still_raises_what_the_rule_reads() -> None:
    """What a real over-long integer and a real nesting raise."""
    for text in ("9" * 5000, "[" * 1_000_000):
        with pytest.raises((ValueError, RecursionError)) as raised:
            json.loads(text)
        assert parser_limit(raised.value) is not None
