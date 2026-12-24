# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each licence file of a package gave: the line that says so, and the
text that is the package's own licence when nothing names one; and the line
of a stated value passed over.

See also: :mod:`pitloom.extract._license_root` (the caller) and
:mod:`pitloom.extract._license_statement` (the outcomes).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Final, NamedTuple

from pitloom.core.license_text_ref import is_plain_text, reading_key, text_ref
from pitloom.extract._license_classify import is_weak_licence
from pitloom.extract._license_file_name import is_licence_file_name
from pitloom.extract._license_notice import without_copyright_lines
from pitloom.extract._license_relation import holds_licence
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootLicence,
    RootRead,
    same_words,
    subject_of,
)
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
    LICENSE_CUSTOM_TEXT_CONCLUDED_LINE,
    LICENSE_CUSTOM_TEXT_LINE,
    LICENSE_FILE_AS_ANOTHER,
    LICENSE_FILE_AS_STATED,
    LICENSE_FILE_NO_LICENSE,
    LICENSE_FILE_NOT_TEXT,
    LICENSE_FILE_PLACEHOLDER,
    LICENSE_FILE_READ,
    LICENSE_FILE_VALUE,
    LICENSE_NEAR_MISS,
    LICENSE_NEAR_MISS_BLOCKS_LINE,
    LICENSE_NEAR_MISS_LINE,
    LICENSE_TIE,
    LICENSE_TIE_BLOCKS_LINE,
    LICENSE_TIE_LINE,
    say_license_notice,
    say_license_several_texts,
)
from pitloom.messages.metadata import METADATA_NO_EFFECT_NO_LICENSE_NAMED

log = logging.getLogger(__name__)

__all__ = [
    "NAMING",
    "Outcome",
    "custom_texts",
    "outcome_of",
    "say_files",
    "say_passed_over",
    "with_blocking",
]

#: The outcomes of a text that names licences and declares none.
NAMING: Final = frozenset({NOTICE, TIE, NEAR_MISS})
#: The same and the texts of several licences: no licence is read from it.
_UNREAD: Final = NAMING | {SEVERAL_TEXTS}


class Outcome(NamedTuple):
    """What the SBOM holds of a package's licence, which the line of each of
    its files is true to."""

    #: The licence concluded.
    concluded: str | None = None
    #: The texts declared as they are written, each by its words
    #: (:func:`~pitloom.extract._license_root_read.same_words`).
    written: frozenset[str] = frozenset()
    #: The licences the metadata states, as it declares them.
    stated: tuple[str, ...] = ()
    #: The files that leave the licence open, none being concluded.
    blocking: tuple[RootRead, ...] = ()
    #: The licence that would be concluded without those.
    without_them: str | None = None


def outcome_of(
    texts: Iterable[str], concluded: str | None, reads: Iterable[RootRead]
) -> Outcome:
    """The :class:`Outcome` of the *texts* declared as they are written and the
    licence *concluded*, from all the *reads*, the metadata's and the files'."""
    licences = (r.statement.expression for r in reads if not r.is_of_file)
    return Outcome(
        concluded, frozenset(map(same_words, texts)), tuple(filter(None, licences))
    )


def with_blocking(
    given: Outcome,
    stated: Sequence[RootRead],
    conclude: Callable[[Sequence[RootRead]], RootLicence | None],
) -> Outcome:
    """*given*, where nothing is concluded, with those of the files among
    *stated* that name licences, declare none and are why: without them
    *conclude* gives a licence, with one of them none."""
    unread = [
        r
        for r in stated
        if r.is_of_file and not r.declares and r.statement.outcome in _UNREAD
    ]
    rest = [r for r in stated if r not in unread]
    without = conclude(rest) if unread else None
    if without is None:
        return given
    blocking = tuple(r for r in unread if conclude([*rest, r]) is None)
    return given._replace(blocking=blocking, without_them=without.value)


def _is_licence_file(read: RootRead) -> bool:
    """Whether *read* is a whole file, not the value of a key of one."""
    return read.statement.path is not None


def custom_texts(
    files: Sequence[RootRead], declared: Sequence[RootRead]
) -> list[RootRead]:
    """Those of *files* that are the package's own licence in words of its
    own: plain text, named as a licence file, matching no known licence, and
    more than copyright lines. None when one of *declared*, what else is
    declared, names a licence, even one that cannot be read (``MIT OR Foo``),
    nor when another file names licences and is read as none (several texts, a
    notice): its licence is not told, and the text is not all there is."""
    if any(read.declares or read.is_broken for read in declared):
        return []
    if any(read.statement.outcome in _UNREAD for read in files):
        return []
    return [
        read
        for read in files
        if _is_licence_file(read)
        and read.statement.outcome == NO_MATCH
        and is_licence_file_name(str(read.statement.path))
        and is_plain_text(read.text)
        and without_copyright_lines(read.text).strip()
    ]


def say_files(files: Sequence[RootRead], given: Outcome) -> None:
    """One ``INFO:`` for each licence file of *files*, with what it gave, true
    to what the SBOM holds (*given*), once per file and text per process. A
    dependency's is said with ``-v`` only
    (:func:`~pitloom.logging_config.details_wanted`)."""
    for read in files:
        if _is_licence_file(read) and (read.package is None or details_wanted()):
            _say_file(read, files, given)


def _say_file(read: RootRead, files: Sequence[RootRead], given: Outcome) -> None:
    """The line of the licence file *read*, one of *files*
    (:func:`say_files`)."""
    found, file = read.statement, read.shown
    once = reading_key(file, read.text)
    if read.declares:
        value = found.expression or read.licence.value
        say_summary(log, LICENSE_FILE_READ, once=once, file=file, expression=value)
    elif found.written and is_weak_licence(found.written):
        text = found.written
        say_summary(log, LICENSE_FILE_PLACEHOLDER, once=once, file=file, license=text)
    elif _is_written(read, given):
        _say_written(read, given.concluded, once)
    elif found.outcome == SEVERAL_TEXTS:
        beside = _blocked_by(read, given)
        licences = ", ".join(found.candidates)
        say_license_several_texts(
            log, once=once, file=file, licences=licences, beside=beside
        )
    elif found.outcome in NAMING:
        _say_naming(read, files, given, once)
    elif found.outcome != NOT_READ or found.method != MATCHED:
        # else the database could not be used, which has a line of its own
        _say_no_licence(read, once)


def _say_no_licence(read: RootRead, once: str) -> None:
    """The line of the file *read*, whose text names no licence or is none."""
    if is_plain_text(read.text):
        say_summary(log, LICENSE_FILE_NO_LICENSE, once=once, file=read.shown)
    else:
        say_summary(log, LICENSE_FILE_NOT_TEXT, once=once, file=read.shown)


def _blocked_by(read: RootRead, given: Outcome) -> str | None:
    """The licence that would be concluded without the file *read*, when it is
    why none is."""
    return given.without_them if read in given.blocking else None


def _is_written(read: RootRead, given: Outcome) -> bool:
    """Whether the text of the file *read* is declared as it is written: a line
    (``Dual``), or words that name no licence. A longer text that names some
    is declared for the metadata that holds it, and named by its licences."""
    if same_words(read.text) not in given.written:
        return False
    return read.statement.outcome not in _UNREAD or "\n" not in read.text.strip()


def _say_written(read: RootRead, concluded: str | None, once: str) -> None:
    """The line of the file *read*, whose text is declared as it is written:
    one line of it (``Dual``), or a licence in its own words."""
    file, text = read.shown, read.licence.value.strip()
    if "\n" not in text and read.statement.outcome != NO_MATCH:
        say_summary(log, LICENSE_FILE_VALUE, once=once, file=file, license=text)
        return
    line = LICENSE_CUSTOM_TEXT_LINE
    if concluded is not None:
        line = LICENSE_CUSTOM_TEXT_CONCLUDED_LINE
    ref = text_ref(text)
    emit(
        log,
        LICENSE_CUSTOM_TEXT,
        logging.INFO,
        line=line,
        once=once,
        file=file,
        expression=ref,
    )


def _say_naming(
    read: RootRead, files: Sequence[RootRead], given: Outcome, once: str
) -> None:
    """The line of the file *read*, one of *files*, which names licences and
    declares none."""
    found, file, concluded = read.statement, read.shown, given.concluded
    if found.outcome == NEAR_MISS:
        _say_unread(read, given, once, nearest=found.candidates[0])
        return
    agreed = [n for n in found.candidates if concluded and holds_licence(concluded, n)]
    if agreed:
        by_metadata = any(holds_licence(one, agreed[0]) for one in given.stated)
        others = (r.statement.expression for r in files if r is not read)
        by_file = any(one and holds_licence(one, agreed[0]) for one in others)
        values = {"file": file, "expression": agreed[0]}
        if by_file and not by_metadata:
            say_summary(log, LICENSE_FILE_AS_ANOTHER, once=once, **values)
        else:
            say_summary(log, LICENSE_FILE_AS_STATED, once=once, **values)
    elif found.outcome == NOTICE:
        say_license_notice(
            log,
            once=once,
            file=file,
            expression=found.candidates[0],
            beside=_blocked_by(read, given),
        )
    else:
        _say_unread(read, given, once, licences=", ".join(found.candidates))


def _say_unread(read: RootRead, given: Outcome, once: str, **named: Any) -> None:
    """The line of the file *read*, a near miss (*named* ``nearest``) or a tie
    (``licences``): no licence is read from it, and, when it leaves the
    licence open beside a stated one, none is concluded."""
    is_near = "nearest" in named
    message = LICENSE_NEAR_MISS if is_near else LICENSE_TIE
    line = LICENSE_NEAR_MISS_LINE if is_near else LICENSE_TIE_LINE
    beside = _blocked_by(read, given)
    if beside is not None:
        line = LICENSE_NEAR_MISS_BLOCKS_LINE if is_near else LICENSE_TIE_BLOCKS_LINE
        named["expression"] = beside
    emit(log, message, logging.INFO, line=line, once=once, file=read.shown, **named)


def say_passed_over(passed: Iterable[RootRead], instead: str, project: str) -> None:
    """One ``INFO:`` for each value *passed* over for the licence *instead*
    of *project*; a licence file has a line of its own (``say_files``)."""
    for read in passed:
        if read.statement.path is not None:
            continue
        key = f"licence-passed-over|{project}|{read.shown}|{read.licence.value}"
        emit(
            log,
            METADATA_NO_EFFECT_NO_LICENSE_NAMED,
            logging.INFO,
            once=key.casefold(),
            **subject_of(read),
            field=DECLARED_KEY,
            license=read.licence.value,
            expression=instead,
        )
