# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line of a licence text that the metadata holds (``license.text``, a
``License`` header) and that is read as no licence, so declared as written.

See also: :mod:`pitloom.extract._license_root` (the caller) and
:mod:`pitloom.extract._license_root_files` (the lines of the files).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Any, Final

from pitloom.core.license_text_ref import reading_key, text_ref
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_root_files import Outcome, leaves_open, nearest_of
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootRead,
    same_words,
    subject_of,
)
from pitloom.extract._license_statement import NEAR_MISS, NOTICE, SEVERAL_TEXTS, TIE
from pitloom.extract._license_text_length import MATCH_CAPS, say_over_long
from pitloom.logging_config import details_wanted
from pitloom.messages import Message, emit
from pitloom.messages.files import Cap
from pitloom.messages.licences import (
    LICENSE_NEAR_MISS,
    LICENSE_NOTICE,
    LICENSE_SEVERAL_TEXTS,
    LICENSE_TIE,
    NOTICE_FIELD_LINES,
    SEVERAL_TEXTS_FIELD_LINES,
    TIE_FIELD_LINES,
    FieldLines,
)

log = logging.getLogger(__name__)

__all__ = ["say_metadata_text"]

#: The message and the lines of each outcome but a near miss, whose line may also
#: name words.
_LINES: Final[Mapping[str, tuple[Message, FieldLines]]] = MappingProxyType(
    {
        NOTICE: (LICENSE_NOTICE, NOTICE_FIELD_LINES),
        TIE: (LICENSE_TIE, TIE_FIELD_LINES),
        SEVERAL_TEXTS: (LICENSE_SEVERAL_TEXTS, SEVERAL_TEXTS_FIELD_LINES),
    }
)


def _say(read: RootRead, given: Outcome) -> None:
    """The line of the text *read*."""
    found, is_open = read.statement, leaves_open(read, given)
    subject = subject_of(read)
    named: dict[str, Any] = {
        **subject,
        "field": DECLARED_KEY,
        "expression": text_ref(read.licence.value),
        "once": f"{subject}|{reading_key(read.shown, read.text)}|{is_open}",
    }
    if found.outcome == NEAR_MISS:
        level = logging.WARNING if is_open else logging.INFO
        emit(log, LICENSE_NEAR_MISS, level, **nearest_of(read), **named)
        return
    message, lines = _LINES[found.outcome]
    line = lines.is_open if is_open else lines.concluded
    if read.package is not None:
        line = lines.package
    if found.outcome == NOTICE:
        named["nearest"] = found.candidates[0]
    else:
        named["licences"] = ", ".join(found.candidates)
    emit(log, message, getattr(logging, line.level), line=line, **named)


def _say_over_long(read: RootRead, cap: Cap, given: Outcome) -> None:
    """The line of the text *read*, too long to be matched (*cap*)."""
    once = f"{subject_of(read)}|{reading_key(read.shown, read.text)}|{given.package}"
    shown, is_open = f"{read.shown}: {DECLARED_KEY}", given.concluded is None
    if read.package is not None:
        shown = DECLARED_KEY
    say_over_long(cap, shown, once=once, licence_open=is_open, package=read.package)


def say_metadata_text(
    reads: Iterable[RootRead],
    files: Iterable[RootRead],
    given: Outcome,
    named: StatedLicence | None = None,
) -> None:
    """The line of each text among *reads*, the statements of the metadata, that
    is a near miss, a notice, a tie or several texts, and is declared as it is
    written (*given*), or is too long to be matched; at the level of a file's. One
    that is the text of a file has the line of that file: one of *files*, or the one
    *named* by a ``license.file`` table
    (:func:`~pitloom.extract._license_root_files.say_files`)."""
    said = {same_words(read.text) for read in files}
    if named is not None:
        said.add(same_words(str(named.text)))
    for read in reads:
        if read.over_cap in MATCH_CAPS and not read.is_of_file:
            if same_words(read.text) not in said:
                said.add(same_words(read.text))
                _say_over_long(read, read.over_cap, given)
            continue
        words, outcome = same_words(read.text), read.statement.outcome
        if read.is_of_file or (outcome != NEAR_MISS and outcome not in _LINES):
            continue
        if words not in given.written - said:
            continue
        if read.package is None or details_wanted():
            said.add(words)
            _say(read, given)
