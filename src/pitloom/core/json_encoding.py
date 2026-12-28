# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a failure of :func:`json.loads` says of the text: past a limit of the
parser (:func:`parser_limit`), no statement on the JSON itself; and whether
JSON text is UTF-8, as RFC 8259 section 8.1 requires, and the other encoding
its bytes prove. :func:`json.loads` reads UTF-16 and UTF-32
bytes too, so its success says neither.

See also: :mod:`pitloom.messages._file_unreadable` (the lines that say it).
"""

from __future__ import annotations

import codecs
from typing import Final

UTF_16: Final = "UTF-16"
UTF_32: Final = "UTF-32"

#: The byte order marks, UTF-32 first: its little-endian one starts with
#: UTF-16's.
_MARKS: Final = (
    (codecs.BOM_UTF32_LE, UTF_32),
    (codecs.BOM_UTF32_BE, UTF_32),
    (codecs.BOM_UTF16_LE, UTF_16),
    (codecs.BOM_UTF16_BE, UTF_16),
)
#: Which of the first four bytes are not zero, in text of two ASCII
#: characters or one (RFC 4627 section 3).
_PATTERNS: Final = {
    (False, False, False, True): UTF_32,
    (True, False, False, False): UTF_32,
    (False, True, False, True): UTF_16,
    (True, False, True, False): UTF_16,
}


def proven_encoding(data: bytes) -> str | None:
    """:data:`UTF_16` or :data:`UTF_32` when a byte order mark of *data*, JSON
    text, or the zeros of its first four bytes prove it; ``None`` when they
    do not (UTF-8, or an encoding only a guess could name)."""
    for mark, name in _MARKS:
        if data.startswith(mark):
            return name
    head = data[:4]
    if len(head) < 4:
        return None
    return _PATTERNS.get((head[0] != 0, head[1] != 0, head[2] != 0, head[3] != 0))


def encoded_as_utf8(data: bytes) -> bool:
    """Whether *data*, JSON text, is UTF-8 (a byte order mark is left to the
    caller): it decodes, and does not start as UTF-16 or UTF-32, which with
    no mark also decodes, as text full of NULs."""
    if proven_encoding(data) is not None:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


#: In the interpreter's own text for an integer over its digit limit.
_DIGIT_ADVICE = "set_int_max_str_digits"


def parser_limit(exc: BaseException) -> ValueError | None:
    """*exc*, what a JSON or YAML parser raised, in Pitloom's words when a
    limit of this Python stopped it, not the text: nesting over its recursion
    limit, or an integer over its digit limit, whose own text
    (:data:`_DIGIT_ADVICE`) is advice on the interpreter; else ``None``."""
    if isinstance(exc, RecursionError):
        return ValueError("arrays and objects nested too deeply")
    if isinstance(exc, ValueError) and _DIGIT_ADVICE in str(exc):
        return ValueError("an integer of too many digits")
    return None


def failed_as_utf8(exc: BaseException) -> bool:
    """Whether *exc*, what :func:`json.loads` raised for bytes, says they are
    not UTF-8: read as UTF-16 or UTF-32, which it detects, they did not
    decode as that, and the decoder's own text says so."""
    return (
        isinstance(exc, UnicodeDecodeError)
        and exc.encoding == "utf-8"  # else utf-16-le and so on
    )
