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
import re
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
#: A name of the LGPL, in small letters, with its version 3 or none.
_LGPL_NAME: Final = re.compile(
    r"(?:license :: osi approved :: )?(?:the )?(?:gnu[ /])?"
    r"(?:lgpl|(?:library or )?(?:lesser|library) (?:general public licen[cs]e|gpl))"
    r"(?:(?:,? |-)?(?:version |v\.? ?)?(?P<version>3)(?:\.0)?)?"
    r"(?: ?\+| or (?:any )?(?:later|newer)(?: version)?| only)?"
    r"(?: \(lgpl(?:v3\+?)?\))?"
)
_GPL: Final = frozenset({"GPL-3.0", "GPL-3.0-only", "GPL-3.0-or-later"})


def without_gpl_of_lgpl(
    files: Sequence[RootRead], stated: Sequence[LicenseStatement]
) -> list[RootRead]:
    """*files*, the licence files of one package, without those that hold the text of
    GPL-3.0 alone, when the metadata, whose statements are *stated*, states LGPL-3.0,
    of any variant, and no other licence, and another file holds that text. Neither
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
    """Whether a licence *stated* is LGPL-3.0, and each other is, or names no other:
    a placeholder, or the name of the LGPL without a version (``GNU LGPL``)."""
    named = [_versions_named(one) for one in stated if not is_weak_licence(one.written)]
    return "3" in named and None not in named


def _versions_named(stated: LicenseStatement) -> str | None:
    """``3`` when *stated* is LGPL-3.0, an empty string when it is the name of the
    LGPL without a version; ``None`` for anything else, a name with more words too
    (``LGPL or commercial``)."""
    if _is_lgpl(stated):
        return "3"
    name = _LGPL_NAME.fullmatch(" ".join((stated.written or "").casefold().split()))
    return None if name is None else name["version"] or ""


def _is_lgpl(stated: LicenseStatement) -> bool:
    """Whether *stated* is LGPL-3.0, with no exception and no other licence."""
    return [term.text in _LGPL for term in terms_of(stated)] == [True]
