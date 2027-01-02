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
from pitloom.extract._license_relation import statement_family
from pitloom.extract._license_root_read import (
    RootLicence,
    RootRead,
    expression_of,
    leaving_open,
)
from pitloom.extract._license_root_variant import variant_beside
from pitloom.extract._license_statement import LicenseStatement
from pitloom.extract._license_value_beside import (
    names_another_licence,
    names_of_files,
)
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


def _files_read(stated: Sequence[RootRead]) -> list[str]:
    """The paths of those of *stated* that are files read as a licence."""
    known = [r.statement for r in stated if expression_of(r) is not None]
    return [str(PurePosixPath(one.path)) for one in known if one.path is not None]


def _is_told(read: RootRead, licences: Sequence[str], files: Sequence[str]) -> bool:
    """Whether *read* is a value of the metadata that says which licence the *licences*
    of the *files* are: the name of a family (``BSD License``), a name in use
    (``Apache``) or words that point to one."""
    if read.is_of_file or read.is_named_text:
        return False
    return statement_family(read.statement) is not None or (
        read.is_value and tells_licence_beside(read.text, licences, files)
    )


def _is_open(read: RootRead, stated: Sequence[RootRead]) -> bool:
    """Whether *read*, one of *stated*, is a licence file in words of its own
    beside a licence that is read, which may be further terms
    (:func:`~pitloom.extract._license_words_beside.tells_licence_beside`); beside one
    of another file alone (``LICENSE-APACHE``), with no metadata that tells of it
    (:func:`_is_told`), whatever its words are: the package's may be the one or the
    other."""
    licences = [one for r in stated if (one := expression_of(r)) is not None]
    if not licences or not is_in_own_words(read):
        return False
    files = _files_read(stated)
    is_told = any(_is_told(r, licences, files) for r in stated)
    if len(files) == len(licences) and not is_told:
        return True
    if is_custom_licence_text(licences, sum(map(is_in_own_words, stated))):
        return False
    # a file that the metadata points to, read or not, holds its own words
    named = [] if read.is_of_file else names_of_files(read.text)
    return not tells_licence_beside(read.text, licences, [*files, *named])


def _is_of_a_file_alone(stated: Sequence[RootRead], conclusion: Conclusion) -> bool:
    """Whether *conclusion* is what one project file of *stated* says, with
    nothing that agrees with it."""
    says = [r for r in stated if expression_of(r) is not None]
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
