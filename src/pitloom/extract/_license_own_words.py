# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file in words of its own, no known licence's text, beside a licence that
is stated.

See also: :mod:`pitloom.extract._license_words_beside` (whether it leaves that one as it
is), :mod:`pitloom.extract._license_root_conclude` (projects and packages) and
:mod:`pitloom.assemble.spdx3._model_licences` (AI models).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.license_text_ref import is_plain_text
from pitloom.extract._license_classify import (
    is_vague_license_value,
    is_weak_licence,
)
from pitloom.extract._license_file_name import is_licence_file_name
from pitloom.extract._license_own_name import ids_of
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import NO_MATCH, NOT_READ
from pitloom.extract._license_unread import is_licence_file
from pitloom.extract._license_words_beside import is_notice_alone
from pitloom.messages import emit
from pitloom.messages.licences import (
    LICENSE_CUSTOM_TEXT,
    LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
    LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE,
)

__all__ = [
    "is_custom_licence_text",
    "is_in_own_words",
    "is_own_text",
    "is_unrecognised",
    "say_own_words",
]

log = logging.getLogger(__name__)

#: The id of a custom licence, not one that is made of a text.
_CUSTOM: Final = re.compile(r"LicenseRef-(?!loom-)|DocumentRef-", re.IGNORECASE)


def is_unrecognised(read: RootRead) -> bool:
    """Whether the text of *read*, a licence file, is no known licence's; not a
    placeholder, a file of copyright lines only, nor one that is not read as text or
    was not compared."""
    if (
        read.declares
        or read.is_broken
        or read.over_cap
        or is_vague_license_value(read.text)
        or is_weak_licence(read.text)
    ):
        return False
    found = read.statement
    is_short = found.outcome == NOT_READ and found.method != cm.MATCHED
    return (
        (found.outcome == NO_MATCH or is_short)
        and is_plain_text(read.text)
        and not is_notice_alone(read.text)
    )


def is_custom_licence_text(licences: Sequence[str], files: int) -> bool:
    """Whether a text in words of its own, one of so many *files*, is taken as the
    text of the *licences* stated beside it: the only one, where each id stated is of a
    custom licence (``LicenseRef-Acme``), whose limits are then its own."""
    ids = ids_of(licences)
    return files == 1 and bool(ids) and all(map(_CUSTOM.match, ids))


def is_own_text(read: RootRead) -> bool:
    """Whether *read* is a licence in words of its own: a file named as a
    licence file, of plain text, matching no known licence, and more than
    copyright lines (:func:`is_notice_alone`)."""
    return (
        is_licence_file(read)
        and read.statement.outcome == NO_MATCH
        and is_licence_file_name(str(read.statement.path))
        and is_plain_text(read.text)
        and not is_notice_alone(read.text)
    )


def is_in_own_words(read: RootRead) -> bool:
    """Whether *read* is one of the package's licence files, whatever its name (a
    listed ``legal.txt``), or the text of the one that the metadata names, and is no
    known licence's text, one too short to be any too."""
    return (
        is_own_text(read)
        or read.is_named_text
        or (is_licence_file(read) and is_unrecognised(read))
    )


def say_own_words(file: str, key: str, beside: str, *, is_open: bool) -> None:
    """The line, once by *key*, of the *file* in words of its own that leaves none
    concluded beside the licence *beside*: a ``WARNING:`` when *is_open*."""
    emit(
        log,
        LICENSE_CUSTOM_TEXT,
        logging.WARNING if is_open else logging.INFO,
        line=LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE
        if is_open
        else LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
        once=f"{key}|{beside}|{is_open}",
        file=file,
        expression=beside,
    )
