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

from pitloom.core.lfs_pointer import is_pointer_text, say_license_pointer
from pitloom.core.license_text_ref import is_plain_text, reading_key, text_ref
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import is_weak_licence
from pitloom.extract._license_detect import member_file
from pitloom.extract._license_file_name import is_licence_file_name, pick_license_names
from pitloom.extract._license_notice import without_copyright_lines
from pitloom.extract._license_relation import holds_licence
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootLicence,
    RootRead,
    read_alone,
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
from pitloom.extract._license_words import names_a_licence, tells_a_licence
from pitloom.logging_config import details_wanted
from pitloom.messages import emit, say_summary
from pitloom.messages.licences import (
    LICENSE_CUSTOM_TEXT,
    LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
    LICENSE_CUSTOM_TEXT_CONCLUDED_LINE,
    LICENSE_CUSTOM_TEXT_LINE,
    LICENSE_FILE_AS_ANOTHER,
    LICENSE_FILE_AS_STATED,
    LICENSE_FILE_NAMES_LICENSES,
    LICENSE_FILE_NAMES_LICENSES_OPEN,
    LICENSE_FILE_NO_LICENSE,
    LICENSE_FILE_NOT_TEXT,
    LICENSE_FILE_PLACEHOLDER,
    LICENSE_FILE_READ,
    LICENSE_FILE_READ_UNCOMPARED,
    LICENSE_FILE_VALUE,
    LICENSE_NEAR_MISS,
    LICENSE_TIE,
    LICENSE_TIE_BLOCKS_LINE,
    LICENSE_TIE_LINE,
    say_license_notice,
    say_license_several_texts,
)
from pitloom.messages.metadata_no_effect import (
    LICENCE_PLACEHOLDER_FOR_TEXT_LINE,
    METADATA_NO_EFFECT_NO_LICENSE_NAMED,
    METADATA_NO_EFFECT_PLACEHOLDER,
)

log = logging.getLogger(__name__)

__all__ = [
    "NAMING",
    "NOTHING_HELD",
    "Outcome",
    "custom_texts",
    "is_own_text",
    "outcome_of",
    "say_files",
    "say_metadata_text",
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
    #: The licence that would be concluded without those, if any.
    without_them: str | None = None


#: Nothing is declared yet, nor concluded.
NOTHING_HELD: Final = Outcome()


def outcome_of(
    texts: Iterable[str], concluded: str | None, reads: Iterable[RootRead]
) -> Outcome:
    """The :class:`Outcome` of the *texts* declared as they are written and the
    licence *concluded*, from all the *reads*, the metadata's and the files'."""
    licences = (r.statement.expression for r in reads if not r.is_of_file)
    return Outcome(
        concluded, frozenset(map(same_words, texts)), tuple(filter(None, licences))
    )


def _states_a_licence(read: RootRead) -> bool:
    """Whether *read* names a licence, even one that cannot be read (``MIT OR
    Foo``) or tells no version (``GPL``); not ``Dual``, nor a text that is no
    known licence."""
    tells = read.is_value and tells_a_licence(read.statement)
    return read.declares or read.is_broken or tells


def _is_unclear(read: RootRead) -> bool:
    """Whether *read* is a file that names licences and declares none, or is in
    words of its own; or a text of the metadata that is a near miss."""
    if not read.is_of_file:
        return _is_metadata_near_miss(read)
    names = not read.declares and read.statement.outcome in _UNREAD
    return names or is_own_text(read)


def _is_metadata_near_miss(read: RootRead) -> bool:
    """Whether *read* is a licence text the metadata holds, and a near miss."""
    return not read.is_of_file and read.statement.outcome == NEAR_MISS


def _names_one(read: RootRead) -> bool:
    """Whether *read* is a file whose words name a licence; ``False`` with no
    LicenseID database: a file it was to match has its record, and one too
    short to match needs no line about it."""
    return read.is_of_file and names_a_licence(read.text, quiet=True)


def with_blocking(
    given: Outcome,
    stated: Sequence[RootRead],
    conclude: Callable[[Sequence[RootRead]], RootLicence | None],
) -> Outcome:
    """*given*, where nothing is concluded, with those of the files among
    *stated* that name licences and declare none, or are in words of their
    own, and are why: without them *conclude* gives a licence, with one of
    them none. With no licence *stated* beside them, each is, one whose words
    are too few to match (``Released under the MIT license.``) too, and none
    would be concluded without them (:attr:`Outcome.without_them`)."""
    unread = tuple(filter(_is_unclear, stated))
    if not any(map(_states_a_licence, stated)):
        return given._replace(
            blocking=tuple(r for r in stated if r in unread or _names_one(r))
        )
    rest = [r for r in stated if r not in unread]
    without = conclude(rest) if unread else None
    if without is None:
        return given
    blocking = tuple(r for r in unread if conclude([*rest, r]) is None)
    # as stated (``GPL-2.0``), whichever variant would be concluded
    beside = given.stated[0] if len(set(given.stated)) == 1 else without.value
    return given._replace(blocking=blocking, without_them=beside)


def _is_licence_file(read: RootRead) -> bool:
    """Whether *read* is a whole file, not the value of a key of one."""
    return read.statement.path is not None


def is_own_text(read: RootRead) -> bool:
    """Whether *read* is a licence in words of its own: a file named as a
    licence file, of plain text, matching no known licence, and more than
    copyright lines."""
    return (
        _is_licence_file(read)
        and read.statement.outcome == NO_MATCH
        and is_licence_file_name(str(read.statement.path))
        and is_plain_text(read.text)
        and bool(without_copyright_lines(read.text).strip())
    )


def custom_texts(
    files: Sequence[RootRead], declared: Iterable[RootRead]
) -> list[RootRead]:
    """Those of *files* that are the package's own licence in words of its
    own (:func:`is_own_text`). None when one of *declared*, what else
    is declared, names a licence, even one that cannot be read (``MIT OR Foo``)
    or tells no version (``GPL``), or is a near miss, nor when another file names
    licences and is read as none (several texts, a notice): its licence is not
    told, and the text is not all there is."""
    if any(_states_a_licence(r) or _is_metadata_near_miss(r) for r in declared):
        return []
    if any(read.statement.outcome in _UNREAD for read in files):
        return []
    return [read for read in files if is_own_text(read)]


def _say_named_file(
    named: StatedLicence | None, files: Sequence[RootRead], given: Outcome
) -> RootRead | None:
    """The line (:func:`say_files`) of the file *named* by the project's
    ``license.file`` table, when it is none of *files*, which have one
    already, and what it says, read once."""
    if named is None or named.source in [read.source for read in files]:
        return None
    text = str(named.text)
    if is_pointer_text(text):
        if pick_license_names([named.source.label]):
            return None  # said where the project's files are read
        archive = named.source.container
        file = member_file(named.source.label, archive)
        shipped = archive is not None
        say_license_pointer(file, once=reading_key(file, text), shipped=shipped)
        return None
    read = read_alone(named, beside_stated=False)
    say_files([read] if read else [], given)
    return read


def say_files(
    files: Sequence[RootRead], given: Outcome, named: StatedLicence | None = None
) -> Sequence[RootRead]:
    """One line for each licence file of *files*, and the one *named* by a
    ``license.file`` table, with what it gave (an ``INFO:``; a ``WARNING:`` for
    several texts or a near miss that leave the project with no concluded
    licence), true to
    what the SBOM holds (*given*), once per file, text and outcome per process.
    A dependency's is said with ``-v`` only
    (:func:`~pitloom.logging_config.details_wanted`).
    Returns *files* and the one *named* when it is none of them."""
    for read in files:
        if _is_licence_file(read) and (read.package is None or details_wanted()):
            _say_file(read, files, given)
    apart = _say_named_file(named, files, given)
    return files if apart is None else [*files, apart]


def _say_file(read: RootRead, files: Sequence[RootRead], given: Outcome) -> None:
    """The line of the licence file *read*, one of *files*
    (:func:`say_files`)."""
    found, file = read.statement, read.shown
    once = reading_key(file, read.text)
    if read.declares:
        value = found.expression or read.licence.value
        once = f"{once}|read|{value}"
        named = {"file": file, "expression": value}
        problem = found.words.problem if found.words is not None else None
        if problem is None:
            say_summary(log, LICENSE_FILE_READ, once=once, **named)
        else:
            named["uncompared"] = problem
            say_summary(log, LICENSE_FILE_READ_UNCOMPARED, once=once, **named)
    elif found.written and is_weak_licence(found.written):
        text = found.written
        say_summary(log, LICENSE_FILE_PLACEHOLDER, once=once, file=file, license=text)
    elif _is_written(read, given):
        _say_written(read, given.concluded, once)
    elif found.outcome == SEVERAL_TEXTS:
        beside = _blocked_by(read, given)
        licences = ", ".join(found.candidates)
        is_open = _leaves_open(read, given)
        say_license_several_texts(
            log,
            is_open=is_open,
            once=f"{once}|{beside}|{is_open}",
            file=file,
            licences=licences,
            beside=beside,
        )
    elif found.outcome in NAMING:
        _say_naming(read, files, given, once)
    elif found.outcome != NOT_READ or found.method != MATCHED:
        # else the database could not be used, which has a line of its own
        _say_no_licence(read, given, once)


def _say_no_licence(read: RootRead, given: Outcome, once: str) -> None:
    """The line of the file *read*, whose text is no licence's: it names some
    (``Licensed under either of ...``), names none, or is no plain text."""
    file, beside = read.shown, _blocked_by(read, given)
    if not is_plain_text(read.text):
        say_summary(log, LICENSE_FILE_NOT_TEXT, once=once, file=file)
    elif names_a_licence(read.text) and (
        given.concluded is not None or read.package is not None
    ):
        # of a dependency, another source may be asked yet
        once += "|names"
        say_summary(log, LICENSE_FILE_NAMES_LICENSES, once=once, file=file)
    elif names_a_licence(read.text):
        once += "|names, open"
        say_summary(log, LICENSE_FILE_NAMES_LICENSES_OPEN, once=once, file=file)
    elif beside is not None:
        emit(
            log,
            LICENSE_CUSTOM_TEXT,
            logging.INFO,
            line=LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
            once=f"{once}|{beside}",
            file=file,
            expression=beside,
        )
    else:
        say_summary(log, LICENSE_FILE_NO_LICENSE, once=once, file=file)


def _leaves_open(read: RootRead, given: Outcome) -> bool:
    """Whether the project of the file *read* has no concluded licence; never
    for a dependency: its detail is no warning, and another source may be asked
    yet."""
    return given.concluded is None and read.package is None


def _blocked_by(read: RootRead, given: Outcome) -> str | None:
    """The licence that would be concluded without the file *read*, when it is
    why none is."""
    return given.without_them if read in given.blocking else None


def _is_written(read: RootRead, given: Outcome) -> bool:
    """Whether the text of the file *read* is declared as it is written: a line
    (``Dual``), or words that name no licence. A longer text that names some
    is declared for the metadata that holds it, and named by its licences, as is
    a near miss of any length."""
    if same_words(read.text) not in given.written:
        return False
    if read.statement.outcome == NEAR_MISS:
        return False
    return read.statement.outcome not in _UNREAD or "\n" not in read.text.strip()


def _say_written(read: RootRead, concluded: str | None, once: str) -> None:
    """The line of the file *read*, whose text is declared as it is written:
    one line of it (``Dual``), or a licence in its own words."""
    file, text = read.shown, read.licence.value.strip()
    if "\n" not in text and read.statement.outcome != NO_MATCH:
        once += "|value"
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
        once=f"{once}|declared|{concluded is None}",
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
        _say_near_miss(read, given, once)
        return
    agreed = [n for n in found.candidates if concluded and holds_licence(concluded, n)]
    if agreed:
        by_metadata = any(holds_licence(one, agreed[0]) for one in given.stated)
        others = (r.statement.expression for r in files if r is not read)
        by_file = any(one and holds_licence(one, agreed[0]) for one in others)
        values = {"file": file, "expression": agreed[0]}
        once += f"|{agreed[0]}|{by_file and not by_metadata}"
        if by_file and not by_metadata:
            say_summary(log, LICENSE_FILE_AS_ANOTHER, once=once, **values)
        else:
            say_summary(log, LICENSE_FILE_AS_STATED, once=once, **values)
    elif found.outcome == NOTICE:
        beside = _blocked_by(read, given)
        name = found.candidates[0]
        once += f"|{beside}"
        say_license_notice(log, once=once, file=file, expression=name, beside=beside)
    else:
        _say_tie(read, given, once)


def _nearest(read: RootRead) -> dict[str, Any]:
    """The licence that *read*, a near miss, is closest to, with the first
    difference in words when the two were compared."""
    words = read.statement.words
    named: dict[str, Any] = {"nearest": read.statement.candidates[0]}
    if words is not None:
        named["word_change"] = (words.licence, words.file)
    return named


def _say_near_miss(read: RootRead, given: Outcome, once: str) -> None:
    """The line of the file *read*, a near miss: a ``WARNING:`` when it leaves
    the project with no concluded licence."""
    named = {"file": read.shown, **_nearest(read)}
    beside = _blocked_by(read, given)
    if beside is not None:
        named["expression"] = beside
    is_open = _leaves_open(read, given)
    level = logging.WARNING if is_open else logging.INFO
    emit(log, LICENSE_NEAR_MISS, level, once=f"{once}|{beside}|{is_open}", **named)


def say_metadata_text(
    reads: Iterable[RootRead],
    files: Iterable[RootRead],
    given: Outcome,
    named: StatedLicence | None = None,
) -> None:
    """The line of each text among *reads*, the statements of the metadata, that
    is a near miss and is declared as it is written (*given*); at the level of
    a file's (:func:`_say_near_miss`). One that is the text of a file has the
    line of that file: one of *files*, or the one *named* by a ``license.file``
    table (:func:`say_files`)."""
    said = {same_words(read.text) for read in files}
    if named is not None:
        said.add(same_words(str(named.text)))
    for read in reads:
        words = same_words(read.text)
        if not _is_metadata_near_miss(read) or words not in given.written - said:
            continue
        if read.package is not None and not details_wanted():
            continue
        said.add(words)
        subject, is_open = subject_of(read), _leaves_open(read, given)
        emit(
            log,
            LICENSE_NEAR_MISS,
            logging.WARNING if is_open else logging.INFO,
            once=f"{subject}|{reading_key(read.shown, read.text)}|{is_open}",
            **subject,
            field=DECLARED_KEY,
            **_nearest(read),
            expression=text_ref(read.licence.value),
        )


def _say_tie(read: RootRead, given: Outcome, once: str) -> None:
    """The line of the file *read*, a tie: no licence is read from it, and, when
    it leaves the licence open beside a stated one, none is concluded."""
    licences = ", ".join(read.statement.candidates)
    named: dict[str, Any] = {"file": read.shown, "licences": licences}
    line, beside = LICENSE_TIE_LINE, _blocked_by(read, given)
    if beside is not None:
        line = LICENSE_TIE_BLOCKS_LINE
        named["expression"] = beside
    emit(log, LICENSE_TIE, logging.INFO, line=line, once=f"{once}|{beside}", **named)


def say_passed_over(passed: Iterable[RootRead], instead: str, project: str) -> None:
    """One ``INFO:`` for each value *passed* over for the licence *instead*
    of *project*, once for one subject; a licence file has a line of its own
    (``say_files``)."""
    for read in passed:
        if read.statement.path is not None:
            continue
        subject, value = subject_of(read), read.licence.value
        key = f"licence-passed-over|{project}|{subject}|{value}".casefold()
        named: dict[str, Any] = {**subject, "field": DECLARED_KEY, "license": value}
        if is_weak_licence(value):
            emit(
                log,
                METADATA_NO_EFFECT_PLACEHOLDER,
                logging.INFO,
                line=LICENCE_PLACEHOLDER_FOR_TEXT_LINE,
                once=key,
                expression=instead,
                **named,
            )
            continue
        emit(
            log,
            METADATA_NO_EFFECT_NO_LICENSE_NAMED,
            logging.INFO,
            once=key,
            expression=instead,
            **named,
        )
