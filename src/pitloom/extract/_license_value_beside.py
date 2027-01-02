# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a value that is no SPDX licence says another licence than those a package
declares, or more than one of them: ``GPL`` or ``MIT non-commercial`` beside ``MIT``.

See also: :mod:`pitloom.extract._license_declared` (by the words of a licence) and
:mod:`pitloom.extract._license_value_names` (by its names, for AI models too).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Final

from pitloom.extract._license_commons_clause import names_commons_clause
from pitloom.extract._license_creative_commons import with_creative_commons_ids
from pitloom.extract._license_declared import DeclaredLicences
from pitloom.extract._license_file_name import is_licence_file_name
from pitloom.extract._license_gnu_names import respelled
from pitloom.extract._license_many import FEW
from pitloom.extract._license_relation import names_no_licence
from pitloom.extract._license_statement import LicenseStatement
from pitloom.extract._license_value_names import (
    is_whole_name,
    names_one_of,
    states_another_licence,
    without_version,
)
from pitloom.extract._license_words import names_licence_of
from pitloom.extract._license_words_beside import tells_licence_beside

__all__ = [
    "is_none_of",
    "is_of_lines",
    "names_another_licence",
    "names_of_files",
    "says_more",
]

_ID: Final = re.compile(r"[A-Za-z0-9.+-]+")
#: The end of the field of a classifier.
_CLASSIFIER: Final = re.compile(r"classifiers?$", re.IGNORECASE)
_FILE_NAME: Final = re.compile(r"[\w-]+(?:\.[\w-]+)*")
_LINK_END: Final = re.compile(r"/([^\s/()<>\[\]\"']+?)[.,;]?(?=[\s()<>\[\]\"']|$)")


def is_of_lines(text: str) -> bool:
    """Whether *text*, a value, is read as a licence file in words of its own is: one of
    several lines, or with the Commons Clause."""
    return "\n" in text.strip() or names_commons_clause(text)


def names_of_files(text: str) -> list[str]:
    """The names of a licence file that *text* has (``see LICENSE.txt``)."""
    return [one for one in _FILE_NAME.findall(text) if is_licence_file_name(one)]


def says_more(
    statement: LicenseStatement, declared: Iterable[LicenseStatement]
) -> bool:
    """Whether *statement*, a value, names a licence of those *declared*,
    or is a name in use as a whole (``FreeBSD``) or that of a Creative Commons licence
    in words, and has words that no name of it has
    (:func:`~pitloom.extract._license_value_names.states_another_licence`). A
    classifier is a category of a fixed list and has none of its own; a GNU name is
    compared by its own rules (:func:`~pitloom.extract._license_gnu_names.respelled`).
    A value of several lines, unless each is the name of one, is read as a licence file
    in words of its own is
    (:func:`~pitloom.extract._license_words_beside.tells_licence_beside`)."""
    text = (statement.written or "").strip()
    if _CLASSIFIER.search(statement.label):
        return False
    declared = list(declared)
    named = [s for s in declared if s.expression is not None]
    found = {str(s.expression) for s in named}
    if not found or len(found) > FEW:
        return False
    families = DeclaredLicences([s for s in declared if s.expression is None])

    def is_family(name: str) -> bool:
        return any(map(families.are_named_by, (name, without_version(name))))

    if is_of_lines(text):
        lines = [line for line in text.splitlines() if line.strip()]
        if len(lines) <= FEW and all(
            is_family(line) or names_one_of(line, sorted(found)) for line in lines
        ):
            return False
        return not tells_licence_beside(text, sorted(found), names_of_files(text))
    is_name = is_whole_name(text) or with_creative_commons_ids(text) != text
    if not (is_name or any(names_licence_of(text, one) for one in named)):
        return False
    if respelled(statement) is not None:
        return False
    each = {one for expression in found for one in _ID.findall(expression)}
    files = [one for one in _LINK_END.findall(text) if is_licence_file_name(one)]
    return states_another_licence(text, sorted(found | each), files, is_family)


def is_none_of(statement: LicenseStatement, declared: DeclaredLicences) -> bool:
    """Whether *statement*, a value read as no licence, names another than those
    *declared*, or says more than the name of one of them; the text of a file may."""
    if not declared.statements or not names_no_licence(statement):
        return False
    return declared.has_not(statement) or (
        not statement.is_file_text and says_more(statement, declared.statements)
    )


def names_another_licence(
    statement: LicenseStatement, declared: Iterable[LicenseStatement]
) -> bool:
    """:func:`is_none_of` those *declared*."""
    return is_none_of(statement, DeclaredLicences(declared))
