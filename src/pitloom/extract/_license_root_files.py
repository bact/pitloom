# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each licence file of a package gave: the line that says so, and the
text that is the package's own licence when nothing names one.

See also: :mod:`pitloom.extract._license_root` (the caller) and
:mod:`pitloom.extract._license_statement` (the outcomes).
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Collection, Iterable, Sequence
from typing import Final

from pitloom.core.license_text_ref import text_ref
from pitloom.extract._license_file_name import is_licence_file_name
from pitloom.extract._license_notice import without_copyright_lines
from pitloom.extract._license_relation import holds_licence
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import (
    MATCHED,
    NEAR_MISS,
    NO_MATCH,
    NOT_READ,
    NOTICE,
    SEVERAL_TEXTS,
    TIE,
)
from pitloom.logging_config import details_wanted
from pitloom.messages import emit, say_summary
from pitloom.messages.licences import (
    LICENSE_CUSTOM_TEXT,
    LICENSE_FILE_AS_STATED,
    LICENSE_FILE_NO_LICENSE,
    LICENSE_FILE_READ,
    LICENSE_NEAR_MISS,
    LICENSE_TIE,
    say_license_notice,
    say_license_several_texts,
)

log = logging.getLogger(__name__)

__all__ = ["custom_texts", "say_files"]

#: The outcomes that name licences and declare none.
_NAMING: Final = frozenset({NOTICE, TIE, NEAR_MISS})


def _is_licence_file(read: RootRead) -> bool:
    """Whether *read* is a whole file, not the value of a key of one."""
    return read.statement.path is not None


def custom_texts(
    files: Iterable[RootRead], declared: Sequence[RootRead]
) -> list[RootRead]:
    """Those of *files* that are the package's own licence in words of its
    own: named as a licence file, matching no known licence, and more than
    copyright lines. None when one of *declared*, what else is declared,
    names a licence, even one that cannot be read (``MIT OR Foo``)."""
    if any(read.declares or read.is_broken for read in declared):
        return []
    return [
        read
        for read in files
        if _is_licence_file(read)
        and read.statement.outcome == NO_MATCH
        and is_licence_file_name(str(read.statement.path))
        and without_copyright_lines(read.text).strip()
    ]


def say_files(
    files: Iterable[RootRead], concluded: str | None, custom: Collection[RootRead] = ()
) -> None:
    """One ``INFO:`` for each licence file of *files*, with what it gave
    beside the licence *concluded*, once per file and text per process;
    *custom*, those declared as a text of their own. A dependency's is said
    with ``-v`` only
    (:func:`~pitloom.logging_config.details_wanted`)."""
    for read in files:
        if _is_licence_file(read) and (read.package is None or details_wanted()):
            _say_file(read, concluded, read in custom)


def _say_file(read: RootRead, concluded: str | None, is_custom: bool) -> None:
    """The line of the licence file *read* (:func:`say_files`)."""
    found, file = read.statement, read.shown
    digest = hashlib.sha256(read.text.encode("utf-8", "replace")).hexdigest()
    once = f"licence reading {file}\x00{digest}"
    if read.declares:
        value = read.licence.value
        say_summary(log, LICENSE_FILE_READ, once=once, file=file, expression=value)
    elif found.outcome == SEVERAL_TEXTS:
        say_license_several_texts(
            log, once=once, file=file, licences=", ".join(found.candidates)
        )
    elif found.outcome in _NAMING:
        _say_naming(read, concluded, once)
    elif is_custom:
        ref = text_ref(read.licence.value)
        emit(
            log, LICENSE_CUSTOM_TEXT, logging.INFO, once=once, file=file, expression=ref
        )
    elif found.outcome != NOT_READ or found.method != MATCHED:
        # else the database could not be used, which has a line of its own
        say_summary(log, LICENSE_FILE_NO_LICENSE, once=once, file=file)


def _say_naming(read: RootRead, concluded: str | None, once: str) -> None:
    """The line of the file *read*, which names licences and declares none."""
    found, file = read.statement, read.shown
    named = found.candidates
    agreed = [n for n in named if concluded and holds_licence(concluded, n)]
    if agreed:
        say_summary(
            log, LICENSE_FILE_AS_STATED, once=once, file=file, expression=agreed[0]
        )
    elif found.outcome == NOTICE:
        say_license_notice(log, once=once, file=file, expression=named[0])
    elif found.outcome == TIE:
        licences = ", ".join(named)
        emit(log, LICENSE_TIE, logging.INFO, once=once, file=file, licences=licences)
    else:
        emit(
            log,
            LICENSE_NEAR_MISS,
            logging.INFO,
            once=once,
            file=file,
            expression=named[0],
        )
