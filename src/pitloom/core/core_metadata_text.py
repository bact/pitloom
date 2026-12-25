# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core Metadata (``METADATA``, ``PKG-INFO``) as text, whatever its bytes.

The format is UTF-8, but old builds wrote Latin-1. The readers whose values
an SBOM states decode through here, so one stray byte costs a character and
not the file, and each can say so (``text-malformed/not-utf8``).

See also: :mod:`pitloom.messages.text` (the lines) and
:mod:`pitloom.extract.env_left_out` (packages ``pipdeptree`` passes over).
"""

from __future__ import annotations

import csv
import email.parser
import re
from importlib.metadata import Distribution, PackagePath
from typing import Final

__all__ = [
    "REPLACEMENT",
    "decode_core_metadata",
    "distribution_metadata_text",
    "installed_files",
]

#: What bytes that are not UTF-8 are read as.
REPLACEMENT: Final = "\ufffd"
#: A header that says which release it is, and holds one: no name and no
#: version has that character, so it states neither.
_NO_IDENTITY: Final = re.compile(r"(?:name|version):.*\ufffd", re.IGNORECASE)


def decode_core_metadata(raw: bytes) -> tuple[str, bool]:
    """*raw* as text, what is not UTF-8 read as :data:`REPLACEMENT`, and a
    ``Name`` or ``Version`` that holds one left out; and whether that touched
    a header an SBOM can hold (any but ``Description``; the body is the
    description too), or left no header to read."""
    try:
        return raw.decode("utf-8"), False
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace")
    block, rest = _split(text)
    if not _touched(block):
        return text, False
    # A name or version that holds one states neither.
    kept = [line for line in block if not _NO_IDENTITY.match(line)]
    return "".join(kept + rest), True


def _split(text: str) -> tuple[list[str], list[str]]:
    """The lines of the headers of *text*, and the rest."""
    lines = text.splitlines(keepends=True)
    end = next((n for n, line in enumerate(lines) if not line.strip()), len(lines))
    return lines[:end], lines[end:]


def _touched(block: list[str]) -> bool:
    """Whether a header of *block* an SBOM can hold has a
    :data:`REPLACEMENT`, or none can be read from some line on: a header's
    own name with one ends them."""
    headers = email.parser.HeaderParser().parsestr("".join(block))
    if not headers.keys() or any(
        REPLACEMENT in line.partition(":")[0] and not line[0].isspace()
        for line in block
    ):
        return True
    return any(
        REPLACEMENT in value
        for name, value in headers.items()
        if name.lower() != "description"
    )


def _read(dist: Distribution, name: str) -> tuple[str, bool]:
    """:func:`decode_core_metadata` of the file *name* of *dist*, ``""``
    when it is not there or cannot be opened."""
    try:
        return dist.read_text(name) or "", False
    except OSError:  # what read_text() lets through: a looped link, an I/O error
        return "", False
    except UnicodeDecodeError as exc:
        # The whole file: read_text() decodes it in one piece.
        return decode_core_metadata(bytes(exc.object))


def distribution_metadata_text(dist: Distribution) -> tuple[str, bool]:
    """The Core Metadata of the installed *dist*, as
    :func:`decode_core_metadata` gives it: its raw ``METADATA``, else
    ``PKG-INFO``, else an old single-file ``.egg-info``; ``""`` for none."""
    for name in ("METADATA", "PKG-INFO", ""):
        text, touched = _read(dist, name)
        if text:
            return text, touched
    return "", False


def installed_files(dist: Distribution) -> list[PackagePath]:
    """The files the ``RECORD`` of *dist* lists, there or not; ``[]`` for
    none, or a list that cannot be opened.

    :attr:`importlib.metadata.Distribution.files` ends in an error when one
    byte of the list is not UTF-8. It also asks for each file: when the
    system refuses one, it ends in an error too (Python 3.13), or leaves the
    file out and says nothing (3.14)."""
    record, _ = _read(dist, "RECORD")
    found = []
    # No file's name holds a NUL, which the reader refuses (Python 3.10).
    for row in csv.reader(line for line in record.splitlines() if "\0" not in line):
        if row:
            path = PackagePath(row[0])
            path.dist = dist
            found.append(path)
    return found
