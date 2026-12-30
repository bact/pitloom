# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""RFC 8785 (JCS) text of a JSON value, the same as :func:`rfc8785.dumps`
gives, sooner: strings, which are most of an SBOM, are written by the standard
library's encoder, in C where Python has it.

Only what is certain to come out the same is written here: plain ``str``,
``dict``, ``list`` and an integer in range. Anything else (a float, a subclass,
a key that is no plain string) goes to the library, and so does the whole value
when it cannot be written, so an error is the library's.

See also: :mod:`pitloom.core.canonical_json` (which makes a value read from a
file one that can be written).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, Final, cast

import rfc8785

from pitloom.core.internal_error import reraise_internal

_Out = Callable[[str], object]

__all__ = ["MAX_SAFE_INTEGER", "rfc8785_bytes", "rfc8785_text"]

#: A string in JSON: ``"``, ``\\`` and U+0000 to U+001F escaped, the short
#: escapes where there are any and lower-case hex, as RFC 8785 section 3.2.2.2
#: has it; every other character as it is.
_quoted: Final = json.JSONEncoder(ensure_ascii=False).encode

#: Largest magnitude of an integer RFC 8785 serialises as a number.
MAX_SAFE_INTEGER: Final = 2**53 - 1

_PLAIN_KEYS: Final[frozenset[type]] = frozenset({str})


def rfc8785_text(value: object) -> str:
    """*value* as RFC 8785 text.

    Raises:
        rfc8785.CanonicalizationError: As :func:`rfc8785.dumps`: a type JSON
            lacks, an integer or a float out of range, a lone surrogate.
        UnicodeEncodeError: A key holds a lone surrogate.
        RecursionError: *value* is nested too deeply.
    """
    parts: list[str] = []
    try:
        _write(value, parts.append)
        text = "".join(parts)
        if not text.isascii():
            text.encode("utf-8")  # A lone surrogate has no RFC 8785 form.
    except (ValueError, RecursionError) as exc:  # The library says which.
        reraise_internal(exc)
        return _by_library(value)
    return text


def rfc8785_bytes(value: object) -> bytes:
    """:func:`rfc8785_text` of *value* as UTF-8 bytes."""
    return rfc8785_text(value).encode("utf-8")


def _by_library(value: object) -> str:
    return rfc8785.dumps(cast(Any, value)).decode("utf-8")


def _utf16(item: tuple[str, object]) -> bytes:
    """The order RFC 8785 section 3.2.3 gives the keys of an object."""
    return item[0].encode("utf-16-be")


# Each writer calls the next, so a level of nesting is one stack frame, as in
# the library.
def _write(value: object, out: _Out) -> None:
    """Give *out* the text of *value*, in pieces."""
    _WRITERS.get(type(value), _write_other)(value, out)


def _write_object(value: Any, out: _Out) -> None:
    if not _PLAIN_KEYS.issuperset(map(type, value)):
        _write_other(value, out)
        return
    items = value.items()
    # Code points and UTF-16 code units order ASCII alike.
    ordered = sorted(items) if "".join(value).isascii() else sorted(items, key=_utf16)
    mark = "{"
    for key, item in ordered:
        out(mark)
        out(_quoted(key))
        out(":")
        _WRITERS.get(type(item), _write_other)(item, out)
        mark = ","
    out("{}" if mark == "{" else "}")


def _write_array(value: Any, out: _Out) -> None:
    mark = "["
    for item in value:
        out(mark)
        _WRITERS.get(type(item), _write_other)(item, out)
        mark = ","
    out("[]" if mark == "[" else "]")


def _write_string(value: Any, out: _Out) -> None:
    out(_quoted(value))


def _write_integer(value: Any, out: _Out) -> None:
    out(str(value) if abs(value) <= MAX_SAFE_INTEGER else _by_library(value))


def _write_other(value: object, out: _Out) -> None:
    out(_by_library(value))


#: By the type itself: a subclass goes to the library.
_WRITERS: Final[dict[type, Callable[[Any, _Out], None]]] = {
    str: _write_string,
    dict: _write_object,
    list: _write_array,
    int: _write_integer,
}
