# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core Metadata (``METADATA``, ``PKG-INFO``) as text, whatever its bytes.

The format is UTF-8, but old builds wrote Latin-1. The readers whose values
an SBOM states decode through here, so one stray byte costs a character and
not the file, and each says so through :func:`say_core_metadata`.

See also: :mod:`pitloom.messages.text` (the lines) and
:mod:`pitloom.extract.env_left_out` (packages ``pipdeptree`` passes over).
"""

from __future__ import annotations

import csv
import email.parser
import logging
import re
from importlib.metadata import Distribution, PackagePath
from pathlib import Path
from typing import Final, NamedTuple

from pitloom.messages.text import warn_metadata_no_headers, warn_metadata_not_utf8

__all__ = [
    "REPLACEMENT",
    "CoreMetadataText",
    "decode_core_metadata",
    "distribution_metadata_text",
    "installed_files",
    "say_core_metadata",
]

#: What bytes that are not UTF-8 are read as.
REPLACEMENT: Final = "\ufffd"
#: A byte-order mark some editors put first; no header's name holds it.
_BOM: Final = "\ufeff"
#: A line as the email parser splits them: not at a form feed or U+2028.
_LINE: Final = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")
#: The headers that say which release it is: no name and no version holds
#: :data:`REPLACEMENT`, so one that does states neither.
_IDENTITY: Final = ("name", "version")


class CoreMetadataText(NamedTuple):
    """Core Metadata as text, and what there is to say of it."""

    text: str
    #: A header an SBOM can hold (any but ``Description``; the body is the
    #: description too) has a :data:`REPLACEMENT`.
    replaced: bool = False
    #: Those of ``name`` and ``version`` left out of the text for it.
    unstated: tuple[str, ...] = ()
    #: There is text, and no header can be read in it.
    no_headers: bool = False


def decode_core_metadata(raw: bytes) -> CoreMetadataText:
    """*raw* as text without a byte-order mark, what is not UTF-8 read as
    :data:`REPLACEMENT`, and a ``Name`` or ``Version`` that holds one left
    out."""
    try:
        return _sound(raw.decode("utf-8"))
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace").removeprefix(_BOM)
    fields, rest = _split(text)
    kept: list[str] = []
    unstated: list[str] = []
    for field in fields:
        name = field.partition(":")[0].lower()
        if name in _IDENTITY and REPLACEMENT in field:
            unstated.append(name)
        else:
            kept.append(field)
    return CoreMetadataText(
        "".join(kept) + rest,
        replaced=bool(unstated) or _touched(kept),
        unstated=tuple(name for name in _IDENTITY if name in unstated),
        no_headers=not unstated and not _has_headers(text),
    )


def _sound(text: str) -> CoreMetadataText:
    """What there is to say of *text*, all of which decoded."""
    bare = text.removeprefix(_BOM)
    return CoreMetadataText(bare, no_headers=bool(text) and not _has_headers(bare))


def _has_headers(text: str) -> bool:
    return bool(email.parser.HeaderParser().parsestr(text).keys())


def _split(text: str) -> tuple[list[str], str]:
    """The headers of *text*, each with the lines it is folded over, and the
    rest. An empty line ends them; one of white space continues the header
    before it, as the email parser has it."""
    fields: list[str] = []
    for line in _LINE.finditer(text):
        if line[0] in ("\n", "\r", "\r\n"):
            return fields, text[line.start() :]
        if fields and line[0][0] in " \t":
            fields[-1] += line[0]
        else:
            fields.append(line[0])
    return fields, ""


def _touched(fields: list[str]) -> bool:
    """Whether one of *fields* an SBOM can hold has a :data:`REPLACEMENT`, or
    none can be read from some field on: a header's own name with one ends
    them."""
    if any(REPLACEMENT in field.partition(":")[0] for field in fields):
        return True
    headers = email.parser.HeaderParser().parsestr("".join(fields))
    return any(
        REPLACEMENT in value
        for name, value in headers.items()
        if name.lower() != "description"
    )


def say_core_metadata(
    log: logging.Logger,
    read: CoreMetadataText,
    *,
    file: str | None = None,
    package: str | None = None,
) -> None:
    """The one ``WARNING:`` on *log* of what is wrong with *read*, if
    anything: the Core Metadata *file*, or that of the installed *package*."""
    if read.no_headers:
        warn_metadata_no_headers(log, file=file, package=package)
    elif read.replaced:
        warn_metadata_not_utf8(log, file=file, package=package, unstated=read.unstated)


def _read(dist: Distribution, name: str) -> CoreMetadataText:
    """:func:`decode_core_metadata` of the file *name* of *dist*, no text
    when it is not there or cannot be opened."""
    try:
        return _sound(dist.read_text(name) or "")
    except UnicodeDecodeError as exc:
        # The whole file: read_text() decodes it in one piece.
        return decode_core_metadata(bytes(exc.object))


def distribution_metadata_text(dist: Distribution) -> CoreMetadataText:
    """The Core Metadata of the installed *dist*, as
    :func:`decode_core_metadata` gives it: its raw ``METADATA``, else
    ``PKG-INFO``, else an old single-file ``.egg-info``; no text for none."""
    for name in ("METADATA", "PKG-INFO", ""):
        read = _read(dist, name)
        if read.text or read.replaced or read.no_headers:
            return read
    return CoreMetadataText("")


def installed_files(dist: Distribution) -> tuple[list[PackagePath], list[str]]:
    """The files *dist* lists that are there
    (:attr:`importlib.metadata.Distribution.files`, ``[]`` for none), and the
    paths of its ``RECORD`` that are not UTF-8, as :data:`REPLACEMENT` shows
    them: they name no file. One such byte ends that property in an error;
    here the other files are still listed."""
    try:
        return list(dist.files or ()), []
    except UnicodeDecodeError:
        try:
            record = dist.read_text("RECORD") or ""
        except UnicodeDecodeError as exc:
            record = bytes(exc.object).decode("utf-8", errors="replace")
    found = []
    lost = []
    for row in csv.reader(record.splitlines()):
        path = PackagePath(row[0] if row else "")
        path.dist = dist
        if row and Path(path.locate()).exists():
            found.append(path)
        elif REPLACEMENT in str(path):
            lost.append(str(path))
    return found, lost
