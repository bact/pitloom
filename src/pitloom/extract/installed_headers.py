# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The headers of the metadata file of an installed package, read no further,
and the ``Name`` they state, as ``pipdeptree`` reads it.

See also: :mod:`pitloom.extract.env_left_out` (the packages ``pipdeptree`` leaves
out), :mod:`pitloom.extract.installed_misnamed` (a folder named for another).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final, NamedTuple

from pitloom.core.core_metadata_text import REPLACEMENT
from pitloom.core.path_confine import NotRegularFileError, open_regular_file
from pitloom.core.wheel_dist_info import HeaderBlockOverCap, read_header_block
from pitloom.messages.metadata import (
    METADATA_ABSENT,
    METADATA_NOT_UTF8,
    METADATA_OVER_CAP,
    METADATA_REFUSED,
)

__all__ = ["HeaderProblem", "given_name", "header_block", "stated_name"]

#: How ``pipdeptree`` reads a ``Name`` (:func:`given_name`).
_EMPTY_LINE: Final = re.compile(r"\n\r?\n")
_NAME: Final = re.compile(r"^name:((?:[^\n]|\n[ \t])*)", re.IGNORECASE | re.MULTILINE)
#: White space there; :meth:`str.strip` takes U+001C to U+001F too.
_SPACE: Final = (
    "\t\n\v\f\r \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008"
    "\u2009\u200a\u2028\u2029\u202f\u205f\u3000"
)
_CONTROL: Final = re.compile(r"[\x00-\x08\x0a-\x1f\x7f-\x9f]")


class HeaderProblem(NamedTuple):
    """What keeps a package out of the list: a word of the ``WARNING:``, and
    the outcome's note where that says more. *cap*: the cap the headers are
    over, whatever else is wrong."""

    why: str
    note: str
    cap: str = ""


def header_block(path: Path) -> tuple[bytes, HeaderProblem | None]:
    """The header block of the metadata file *path*, and what is wrong with
    the file when ``pipdeptree`` cannot read it. It reads no further, and only
    a regular file: a device or a FIFO is as an empty one. A
    block over the cap is judged by its part up to there; with nothing wrong
    in that, what is wrong is not known, and the note names the cap."""
    over_cap, cap = None, ""
    try:
        with open_regular_file(path) as stream:
            block = read_header_block(stream)
    except FileNotFoundError:
        return b"", HeaderProblem(METADATA_ABSENT, METADATA_ABSENT)
    except OSError as exc:
        if isinstance(exc, NotRegularFileError) and not path.is_dir():
            return b"", None
        return b"", HeaderProblem(METADATA_REFUSED, METADATA_REFUSED)
    except HeaderBlockOverCap as over:
        block = over.read
        cap = str(over)
        over_cap = HeaderProblem(METADATA_OVER_CAP, f"cause not known, {cap}", cap)
    try:
        block.decode("utf-8")
    except UnicodeDecodeError:
        return block, HeaderProblem(METADATA_NOT_UTF8, METADATA_NOT_UTF8, cap)
    return block, over_cap


def given_name(headers: str) -> str:
    """The ``Name`` as ``pipdeptree`` gives it (4.2.23): of the first line that
    has one, whatever the lines before it are, up to an empty line; the lines
    it is folded over trimmed and joined with a space, then any control
    character but a tab as U+FFFD."""
    found = _NAME.search(_EMPTY_LINE.split(headers, maxsplit=1)[0])
    if found is None:
        return ""
    lines = (line.strip(_SPACE) for line in found[1].split("\n"))
    return _CONTROL.sub(REPLACEMENT, " ".join(lines))


def stated_name(block: bytes) -> str:
    """The ``Name`` in the header *block* of a metadata file, ``""`` for none
    that can be read."""
    name = given_name(block.decode("utf-8", errors="replace")).strip()
    return "" if REPLACEMENT in name else name
