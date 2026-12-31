# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The text of GPL-3.0 beside that of LGPL-3.0, which is an addition to it: a
package under LGPL-3.0 ships both, and the first states no licence of its own.

See also: :mod:`pitloom.extract._license_root` (the caller) and
:mod:`pitloom.extract._license_root_file_conflict` (the line of two files that
differ, which leaves out the GNU files of any version).
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Sequence
from typing import Final

from pitloom.extract._license_classify import is_weak_licence
from pitloom.extract._license_notice import without_copyright_lines
from pitloom.extract._license_relation import terms_of
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import (
    MATCHED,
    LicenseStatement,
)
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_texts_held import checked_words
from pitloom.logging_config import details_wanted
from pitloom.messages import say_summary
from pitloom.messages.licences import LICENSE_FILE_GPL_OF_LGPL

log = logging.getLogger(__name__)

__all__ = ["without_gpl_of_lgpl"]

_LGPL: Final = frozenset({"LGPL-3.0", "LGPL-3.0-only", "LGPL-3.0-or-later"})
_GPL: Final = frozenset({"GPL-3.0", "GPL-3.0-only", "GPL-3.0-or-later"})


def without_gpl_of_lgpl(
    files: Sequence[RootRead], stated: Sequence[LicenseStatement]
) -> list[RootRead]:
    """*files*, the licence files of one package, without those that hold the text
    of GPL-3.0 alone, when each licence *stated* by the metadata is LGPL-3.0, of any
    variant (a placeholder states none), and another file holds that text. Neither
    text has a word changed, and the file of the GPL has no other words but copyright
    lines: a variant or a term would be of the package.
    One ``INFO:`` for each says so, a dependency's with ``-v`` only."""
    lgpl = next((read for read in files if _is_text_of(read, _LGPL)), None)
    if lgpl is None or not _state_lgpl(stated):
        return list(files)
    kept = []
    for read in files:
        if not _is_text_of(read, _GPL) or not _is_alone(read.text):
            kept.append(read)
        elif read.package is None or details_wanted():
            say_summary(
                log,
                LICENSE_FILE_GPL_OF_LGPL,
                once=f"gpl-of-lgpl|{read.shown}|{lgpl.shown}",
                file=read.shown,
                other_path=lgpl.shown,
            )
    return kept


def _is_text_of(read: RootRead, licences: Collection[str]) -> bool:
    """Whether *read* holds the whole text of one of *licences*, and no other."""
    found = read.statement
    return found.method == MATCHED and found.expression in licences


def _is_alone(text: str) -> bool:
    """Whether *text*, which holds that of GPL-3.0, has no words beside it but
    copyright lines."""
    words = ask_detector(
        lambda detector: checked_words(detector, text, "GPL-3.0-only"), declared=True
    )
    if words is None or words.place is None:
        return False
    start, end = words.place
    beside = without_copyright_lines(f"{text[:start]}\n{text[end:]}")
    return not any(map(str.isalnum, beside))


def _state_lgpl(stated: Sequence[LicenseStatement]) -> bool:
    """Whether there is a licence *stated*, and each is LGPL-3.0."""
    named = [one for one in stated if not is_weak_licence(one.written)]
    return bool(named) and all(map(_is_lgpl, named))


def _is_lgpl(stated: LicenseStatement) -> bool:
    """Whether *stated* is LGPL-3.0, with no exception and no other licence."""
    return [term.text in _LGPL for term in terms_of(stated)] == [True]
