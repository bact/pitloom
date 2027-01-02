# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line of a licence file that states another licence than the package's
metadata, or than another of its files, does
(``license-conflict/license-file``).

See also: :mod:`pitloom.extract._license_root` (what calls it),
:mod:`pitloom.extract._license_root_files` (what each file gave) and
:mod:`pitloom.extract._license_root_conflict` (two sources of the metadata).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Collection, Iterator, Sequence
from itertools import combinations
from typing import Any, Final

from pitloom.core.license_text_ref import same_words
from pitloom.extract._license_classify import is_broken_expression
from pitloom.extract._license_family_word import is_named_alone
from pitloom.extract._license_relation import (
    SAME,
    SILENT,
    each_term,
    relate,
)
from pitloom.extract._license_root_read import DECLARED_KEY, RootRead
from pitloom.extract._license_root_record import conflict_grade
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_value_beside import names_another_licence
from pitloom.extract._license_words import names_licence_of
from pitloom.messages import emit
from pitloom.messages.licence_conflicts import (
    FILE_DIFFERS_LINE,
    FILES_DIFFER_LINE,
    LICENSE_FILE_CONFLICT,
    PACKAGE_FILE_DIFFERS_LINE,
    PACKAGE_FILES_DIFFER_LINE,
)

__all__ = ["say_differing_file", "say_differing_files"]

log = logging.getLogger(__name__)


def _is_name_of(text: LicenseStatement, licence: LicenseStatement) -> bool:
    """Whether *text*, read as no licence (``BSD``), names the one *licence*
    (``BSD-2-Clause``), and states no more."""
    written = text.written or ""
    if text.expression is not None or licence.expression is None:
        return False
    if len(each_term(licence)) > 1 or is_broken_expression(written):
        return False
    more = names_another_licence(text, [licence])
    return not more and names_licence_of(written, licence)


def _is_said(read: RootRead, recorded: Collection[str]) -> bool:
    """Whether the licence of *read* is one of those *recorded*, the values
    of a conflict, in a more or a less precise form."""
    if read.licence.value in recorded:
        return True
    source = StatementSource(DECLARED_KEY)
    # the classifiers of a list are recorded as one value, joined
    names = [name for value in recorded for name in (value, *value.split(", "))]
    each = (read_statement(name, source) for name in dict.fromkeys(names))
    held = [one for one in each if one is not None]
    found = [relate(read.statement, one) for one in held]
    if any(one.kind in (SAME, SILENT) and one.term is None for one in found):
        return True
    pairs = [(one, read.statement) for one in held]
    pairs += [(other, one) for one, other in pairs]
    return any(_is_name_of(text, one) for text, one in pairs)


def _say(stated: Sequence[RootRead], file: RootRead, project: str) -> None:
    """One ``WARNING:`` (``license-conflict/license-file``) for the *file* of
    *project* that differs from *stated*, what its metadata states: the line
    names the first source of these, and what that one states."""
    first = stated[0]
    line = FILE_DIFFERS_LINE
    subject: dict[str, Any] = {"file": file.shown, "source": first.shown}
    if first.package is not None:
        line = PACKAGE_FILE_DIFFERS_LINE
        subject = {"package": first.package, "path": file.shown}
    own = [r.licence.value for r in stated if r.shown == first.shown]
    names = ", ".join(dict.fromkeys(own))
    key = "|".join((project, names, file.shown, file.licence.value))
    emit(
        log,
        LICENSE_FILE_CONFLICT,
        logging.WARNING,
        line=line,
        once=f"licence-file-differs|{key}",
        **subject,
        field=DECLARED_KEY,
        license=names,
        file_license=file.licence.value,
    )


def say_differing_file(
    declared: Sequence[RootRead],
    held: Sequence[RootRead],
    project: str,
    recorded: Collection[str],
    differ: Callable[[Sequence[RootRead]], bool],
) -> bool:
    """Say that the first file of *declared* whose licence differs from the
    metadata's, by *differ*, does; nothing when only files differ from each
    other, nor of a licence that a conflict within the metadata names
    (*recorded*), in a more or a less precise form, nor when it names each.
    A statement of the metadata that is the whole text of a file, one of
    those *held*, says what that file does. Whether the line is due, said now
    or before (:func:`say_differing_files`)."""
    values = {r.names for r in declared}
    if recorded and values <= set(recorded):
        return False
    texts = {same_words(r.text) for r in held}
    declared = [r for r in declared if same_words(r.text) not in texts]
    stated = [r for r in declared if not r.is_of_file]
    files = [r for r in declared if r.is_of_file] if stated else []
    for read in files:
        if differ([*stated, read]) and not _is_said(read, recorded):
            _say(stated, read, project)
            return True
    return False


#: GNU's names of the LGPL's file and of the GPL's: the first adds to the
#: second (LGPL 3.0), so a package under the LGPL has both.
_LGPL_FILE: Final = re.compile(r"(?i)copying\.lesser(?:\.(?:txt|md))?")
_GPL_FILE: Final = re.compile(r"(?i)copying(?:\.(?:txt|md))?")


def _is_file_of(read: RootRead, name: re.Pattern[str], prefix: str) -> bool:
    """Whether the file of *read* is called *name* and each licence it states
    is one of the id *prefix*."""
    file = re.split(r"[/\\:]", read.shown)[-1]
    terms = [one.expression or "" for one in each_term(read.statement)]
    return bool(name.fullmatch(file)) and all(t.startswith(prefix) for t in terms)


def _is_gnu_pair(left: RootRead, right: RootRead) -> bool:
    """Whether *left* and *right* are a package's ``COPYING`` (GPL) and
    ``COPYING.LESSER`` (LGPL)."""
    return any(
        _is_file_of(lesser, _LGPL_FILE, "LGPL-")
        and _is_file_of(whole, _GPL_FILE, "GPL-")
        for lesser, whole in ((left, right), (right, left))
    )


def _is_listed(read: RootRead, listed: Sequence[RootRead]) -> bool:
    """Whether each licence that *read* states is one of *listed*, or of the
    family that one states."""
    held = [one.statement for one in listed]
    return all(
        any(found.kind in (SAME, SILENT) and found.term is None for found in told)
        for told in (
            [relate(part, one) for one in held] for part in each_term(read.statement)
        )
    )


def _files_among(
    declared: Sequence[RootRead], held: Sequence[RootRead]
) -> Iterator[RootRead]:
    """The files that state what is *declared*: for a statement of the
    metadata that is the whole text of a file, that one of those *held*."""
    by_text = {same_words(r.text): r for r in reversed(held)}
    for read in declared:
        file = read if read.is_of_file else by_text.get(same_words(read.text))
        if file is not None:
            yield file


def say_differing_files(
    declared: Sequence[RootRead],
    held: Sequence[RootRead],
    project: str,
    listed: Sequence[RootRead] = (),
) -> None:
    """One ``WARNING:`` (``license-conflict/license-file``) that names the
    first two files of *project* whose licences are *declared* and differ, by
    the grade the conflict record gives them (:func:`conflict_grade`), or as one is the
    name of another licence alone (``GPL``); of the
    files *held*, as :func:`say_differing_file`. For a package whose record
    says that nothing is concluded as its licences differ, and of which no
    line named a statement of the metadata. Nothing of the ``COPYING`` and
    ``COPYING.LESSER`` of the LGPL, nor of two that each state a licence
    of *listed*, the classifiers that ``license-ambiguous`` names."""
    for left, right in combinations(_files_among(declared, held), 2):
        both = (left, right)
        is_graded = conflict_grade(left.statement, right.statement) is not None
        if not is_graded and not any(map(is_named_alone, both)):
            continue
        if _is_gnu_pair(*both) or (listed and all(_is_listed(r, listed) for r in both)):
            continue
        line = FILES_DIFFER_LINE
        subject: dict[str, Any] = {"file": left.shown}
        if left.package is not None:
            line = PACKAGE_FILES_DIFFER_LINE
            subject = {"package": left.package, "path": left.shown}
        values = (left.shown, left.licence.value, right.shown, right.licence.value)
        emit(
            log,
            LICENSE_FILE_CONFLICT,
            logging.WARNING,
            line=line,
            once="|".join(("licence-files-differ", project, *values)),
            **subject,
            other_path=right.shown,
            field=DECLARED_KEY,
            license=right.licence.value,
            file_license=left.licence.value,
        )
        return
