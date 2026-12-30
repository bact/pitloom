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

from pitloom.extract._license_relation import terms_of
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import (
    ID,
    MATCHED,
    READ,
    LicenseStatement,
)
from pitloom.logging_config import details_wanted
from pitloom.messages import say_summary
from pitloom.messages.licences import LICENSE_FILE_GPL_OF_LGPL

log = logging.getLogger(__name__)

__all__ = ["without_gpl_of_lgpl"]

_LGPL: Final = frozenset({"LGPL-3.0", "LGPL-3.0-only", "LGPL-3.0-or-later"})
_GPL: Final = frozenset({"GPL-3.0", "GPL-3.0-only", "GPL-3.0-or-later"})


def without_gpl_of_lgpl(
    files: Sequence[RootRead], named: Collection[str]
) -> list[RootRead]:
    """*files*, the licence files of one package, without those that hold the text
    of GPL-3.0 alone, when each licence *named* by the metadata is LGPL-3.0, of any
    variant, and another file holds that text. Neither text has a word changed, and
    no notice above that of the GPL states a variant: it would be of the package.
    One ``INFO:`` for each says so, a dependency's with ``-v`` only."""
    lgpl = next((read for read in files if _is_text_of(read, _LGPL)), None)
    if lgpl is None or not named or not all(_is_lgpl(one) for one in named):
        return list(files)
    kept = []
    for read in files:
        if not _is_text_of(read, _GPL) or read.statement.variant_stated is True:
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
    return (found.method, found.outcome) == (MATCHED, ID) and (
        found.expression in licences
    )


def _is_lgpl(expression: str) -> bool:
    """Whether *expression* is LGPL-3.0, with no exception and no other licence."""
    found = LicenseStatement(expression, READ, ID, expression=expression)
    return [term.text in _LGPL for term in terms_of(found)] == [True]
