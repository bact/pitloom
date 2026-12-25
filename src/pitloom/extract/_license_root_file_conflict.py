# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line of a licence file that states another licence than the package's
metadata does (``license-conflict/license-file``).

See also: :mod:`pitloom.extract._license_root` (what calls it),
:mod:`pitloom.extract._license_root_files` (what each file gave) and
:mod:`pitloom.extract._license_root_conflict` (two sources of the metadata).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Collection, Sequence
from typing import Any

from pitloom.extract._license_classify import is_broken_expression
from pitloom.extract._license_relation import (
    SAME,
    SILENT,
    each_term,
    relate,
)
from pitloom.extract._license_root_read import DECLARED_KEY, RootRead, same_words
from pitloom.extract._license_root_values import licence_of
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_words import names_another_licence, names_licence_of
from pitloom.messages import emit
from pitloom.messages.licences import (
    FILE_DIFFERS_LINE,
    LICENSE_FILE_CONFLICT,
    PACKAGE_FILE_DIFFERS_LINE,
)

__all__ = ["say_differing_file"]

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
) -> None:
    """Say that the first file of *declared* whose licence differs from the
    metadata's, by *differ*, does; nothing when only files differ from each
    other, nor of a licence that a conflict within the metadata names
    (*recorded*), in a more or a less precise form, nor when it names each.
    A statement of the metadata that is the whole text of a file, one of
    those *held*, says what that file does."""
    values = {licence_of(r.licence.value) for r in declared}
    if recorded and values <= set(recorded):
        return
    texts = {same_words(r.text) for r in held}
    declared = [r for r in declared if same_words(r.text) not in texts]
    stated = [r for r in declared if not r.is_of_file]
    files = [r for r in declared if r.is_of_file] if stated else []
    for read in files:
        if differ([*stated, read]) and not _is_said(read, recorded):
            _say(stated, read, project)
            return
