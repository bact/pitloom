# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether the licences a package declares disagree with each other or with
the one a library caller concludes.

See also: :mod:`pitloom.extract._license_root` (the caller) and
:mod:`pitloom.extract._license_conclude` (what is asked).
"""

from __future__ import annotations

from collections.abc import Sequence

from pitloom.extract._license_classify import is_broken_expression
from pitloom.extract._license_conclude import (
    RELATION_UNKNOWN,
    STATEMENTS_DIFFER,
    conclude,
)
from pitloom.extract._license_family_word import is_named_alone
from pitloom.extract._license_relation import names_no_licence, terms_of
from pitloom.extract._license_root_read import (
    CONCLUDED_KEY,
    RootLicence,
    RootRead,
    apart_from,
    licence_of,
)
from pitloom.extract._license_statement import (
    SEVERAL_TEXTS,
    LicenseStatement,
    StatementSource,
    read_statement,
)

__all__ = ["disagree_beside"]


def _names_no_one(statement: LicenseStatement) -> bool:
    """Whether *statement*, a value, is no one licence and no family."""
    unread = names_no_licence(statement) or is_broken_expression(
        statement.written or ""
    )
    return statement.expression is None and unread


def _disagree(declared: Sequence[RootRead], caller: RootLicence | None) -> bool:
    """Whether the licences *declared*, and the one the *caller* concludes,
    differ or cannot be compared. Several statements of one value are one,
    in the SBOM too, whatever it names (``BSD``). A text that declares none
    is no side, but for a broken expression and for one of several values
    naming none."""
    names = {r.names for r in declared}
    names |= set() if caller is None else {licence_of(caller.value)}
    if len(names) < 2:
        return False
    if len(declared) > 1 and any(r.is_broken or r.is_value for r in declared):
        return True
    # a file made a value, as it differs
    if any(r.is_of_file and is_named_alone(r) for r in declared):
        return True
    sides = [read.statement for read in declared if read.declares]
    if caller is not None:
        given = read_statement(caller.value, StatementSource(CONCLUDED_KEY))
        if given is not None and sides and _names_no_one(given):
            return True
        sides += [given] if given is not None else []
    return conclude(sides).reason in (STATEMENTS_DIFFER, RELATION_UNKNOWN)


def _may_settle(statement: LicenseStatement) -> bool:
    """Whether statements that disagree may not, or not be compared, beside
    *statement*: an expression of several terms, or the text of several
    licences."""
    return len(terms_of(statement)) > 1 or statement.outcome == SEVERAL_TEXTS


def disagree_beside(
    listed: Sequence[RootRead], declared: Sequence[RootRead], caller: RootLicence | None
) -> bool:
    """:func:`_disagree`, whichever of *listed*, the classifiers among
    *declared*, is taken: the list does not say which apply."""
    if not listed:
        return _disagree(declared, caller)
    others = apart_from(declared, listed)
    # those that disagree still do beside one more, but for an expression of
    # several terms: they may be these terms
    apart = _disagree(others, caller)
    return all(
        (apart and not _may_settle(r.statement)) or _disagree([r, *others], caller)
        for r in listed
    )
