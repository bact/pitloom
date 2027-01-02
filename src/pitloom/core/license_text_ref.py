# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence text of no listed licence: whether a file's content is one, and
the ``LicenseRef-`` that names it.

See also: :mod:`pitloom.assemble.spdx3._license_elements` (its element).
"""

from __future__ import annotations

import hashlib
import re
from typing import Final

__all__ = [
    "BOM",
    "TEXT_REF_PREFIX",
    "empty_blank_lines",
    "is_plain_text",
    "reading_key",
    "same_words",
    "text_ref",
]

#: The byte order mark some editors write before a UTF-8 text.
BOM: Final = "\ufeff"

#: Prefix of the ``LicenseRef-`` a text's wrapping expression is named by.
TEXT_REF_PREFIX: Final = "LicenseRef-loom-text-"


#: What a file that is no text holds once decoded: a control character that
#: is no tab, line end or form feed, or the stand-in for bytes that are not
#: UTF-8.
_NOT_TEXT: Final = re.compile("[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f\ufffd]")
#: How a document written in text characters starts, and is no plain text:
#: PDF, PostScript, RTF.
_DOCUMENTS: Final = ("%PDF-", "%!PS", "{\\rtf")


#: A line of spaces and tabs only, after any line break (CR, LF, CRLF): a
#: Core Metadata writer folding with more than 8 spaces (numpy's 9) leaves
#: one on every blank line; a file may have them too.
_BLANK_LINE_RE: Final = re.compile(r"(?<![^\r\n])[ \t]+(?![^\r\n])")


def empty_blank_lines(text: str) -> str:
    """*text* with each line of only spaces and tabs emptied, so a licence
    text compares and records alike from a file and from Core Metadata."""
    return _BLANK_LINE_RE.sub("", text)


def is_plain_text(text: str) -> bool:
    """Whether *text*, a file's bytes decoded as UTF-8 with stand-ins, is
    plain text: every byte was UTF-8, with no control character but tabs,
    line ends and form feeds, and it is no document in another format (a
    PDF, an RTF file)."""
    if _NOT_TEXT.search(text):
        return False
    return not text.lstrip(BOM + " \t\r\n").startswith(_DOCUMENTS)


def reading_key(file: str, text: str) -> str:
    """The key of the line that says what the licence *file*, holding *text*,
    gave: once per file and text."""
    digest = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()
    return f"licence reading {file}\x00{digest}"


def text_ref(text: str) -> str:
    """The ``LicenseRef-`` naming *text* as an SBOM records it (stripped, without
    byte order marks, its lines of blank space emptied): the first 16 hex digits
    (64 bits) of its SHA-256, unique within one document in practice (about
    3 in 10^14 that two of 1,000 different texts share one)."""
    words = empty_blank_lines(text.strip().lstrip(BOM + " \t\r\n").strip())
    digest = hashlib.sha256(words.encode("utf-8")).hexdigest()
    return TEXT_REF_PREFIX + digest[:16]


def same_words(text: str) -> str:
    """*text* without what a header fold or a line end changes: the text of
    a licence file as a manifest's ``file`` table or a ``License`` header
    holds it is the file's own, one source and not two."""
    return " ".join(text.replace("\ufeff", "").split())
