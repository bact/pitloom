# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence Pitloom concludes from what the sources of a package state,
and what leaves it open.

See also: :mod:`pitloom.extract._license_root` (the caller) and
:mod:`pitloom.extract._license_conclude` (the rules).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import PurePosixPath

from pitloom.core.claim_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.extract._license_claims import conclusion_claims
from pitloom.extract._license_conclude import Conclusion, Convention, conclude
from pitloom.extract._license_gnu_names import is_variant_unread, respelled
from pitloom.extract._license_own_words import (
    is_custom_licence_text,
    is_in_own_words,
)
from pitloom.extract._license_root_read import RootLicence, RootRead, leaving_open
from pitloom.extract._license_root_variant import variant_beside
from pitloom.extract._license_statement import LicenseStatement
from pitloom.extract._license_value_beside import names_another_licence
from pitloom.extract._license_words_beside import tells_licence_beside

__all__ = ["conclude_from", "is_unsettled"]


def is_unsettled(read: RootRead, stated: Sequence[RootRead]) -> bool:
    """Whether *read*, one of *stated*, names licences and not which: a
    broken expression, or a value naming another licence than those
    declared (``GPL`` beside an MIT file)."""
    declared = [r.statement for r in stated if r.declares]
    return read.is_broken or (
        read.is_value and names_another_licence(read.statement, declared)
    )


def _concluded_licence(
    statements: Sequence[LicenseStatement], conclusion: Conclusion
) -> RootLicence | None:
    """The licence of *conclusion*, with the entry of its claim; ``None``
    when nothing is concluded."""
    if conclusion.expression is None:
        return None
    claims = conclusion_claims(statements, conclusion).claims
    return RootLicence(conclusion.expression, claims_entry(claims[-1]))


def _is_open(read: RootRead, stated: Sequence[RootRead]) -> bool:
    """Whether *read*, one of *stated*, is a licence file in words of its own
    beside a licence that is read, which may be further terms
    (:func:`~pitloom.extract._license_words_beside.tells_licence_beside`); beside one
    of another file alone (``LICENSE-APACHE``), whatever its words are: the
    package's may be the one or the other."""
    known = [(one, r) for r in stated if (one := r.statement.expression) is not None]
    if not known or not is_in_own_words(read):
        return False
    licences = [one for one, _ in known]
    paths = [r.statement.path for _, r in known if r.statement.path is not None]
    if len(paths) == len(known):
        return True
    if is_custom_licence_text(licences, sum(map(is_in_own_words, stated))):
        return False
    files = [str(PurePosixPath(path)) for path in paths]
    return not tells_licence_beside(read.text, licences, files)


def _is_of_a_file_alone(stated: Sequence[RootRead], conclusion: Conclusion) -> bool:
    """Whether *conclusion* is what one project file of *stated* says, with
    nothing that agrees with it."""
    says = [r for r in stated if r.statement.expression is not None]
    return not conclusion.relations and all(r.is_of_file for r in says)


def conclude_from(
    stated: Sequence[RootRead],
    settled: RootRead | None,
    metadata: ProjectMetadata,
    convention: Convention,
) -> RootLicence | None:
    """The licence Pitloom concludes from *stated*, a variant none states by
    *convention*; *settled*, the one of the metadata's sources among them.
    None beside the text of a file the metadata names, in words of its own; nor
    from one file alone where the metadata states a licence that was not read
    (:attr:`~pitloom.core.project.ProjectMetadata.licence_unread`). A file that
    holds the text of all the metadata states
    (:func:`~pitloom.extract._license_root_read.leaving_open`) leaves nothing open.
    Nor is one version *only* of a GNU licence concluded beside a value that allows
    the later ones in words that are not read, or the reverse
    (:func:`~pitloom.extract._license_gnu_names.is_variant_unread`)."""
    stated = leaving_open(stated)
    if settled is not None and settled.is_named_text:
        return None
    if any(is_unsettled(r, stated) or _is_open(r, stated) for r in stated):
        return None
    statements = [r.statement for r in stated]
    variant = None if settled is None else variant_beside(settled, metadata)
    if variant is not None:
        statements.append(variant)
    # ``GNU GPLv3+`` beside the text of version 3
    values = [r.statement for r in stated if r.is_value]
    again = map(respelled, values)
    statements += [one for one in again if one is not None]
    conclusion = conclude(statements, convention=convention)
    if metadata.licence_unread and _is_of_a_file_alone(stated, conclusion):
        return None
    if is_variant_unread(values, conclusion.expression or ""):
        return None
    return _concluded_licence(statements, conclusion)
