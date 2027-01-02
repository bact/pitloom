# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence statements of one element, read when asked.

The readers carry what each source says as written
(:mod:`pitloom.core.stated_licence`); :func:`read_licences` reads each
alone (:func:`~pitloom.extract._license_statement.read_statement`), so
that no LicenseID call and no message is made before then.

See also: :mod:`pitloom.extract._license_conclude` (the licence concluded
from the statements) and :mod:`pitloom.extract._license_claims` (their
claims).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import Final, NamedTuple

from pitloom.core.claim import SourceRef
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._core_metadata import (
    licence_classifier_names,
    license_from_classifiers,
)
from pitloom.extract._license_family_name import is_name_alone
from pitloom.extract._license_further_terms import read_with_terms
from pitloom.extract._license_statement import (
    NO_MATCH,
    READ,
    LicenseStatement,
    StatementSource,
)

__all__ = [
    "LicenceReading",
    "is_classifier_list",
    "is_expression_field",
    "is_of_file_table",
    "licence_text",
    "read_licences",
    "statement_of",
]


class LicenceReading(NamedTuple):
    """The *statements* of one element, in the order carried, and the
    source of each in *sources*, place by place."""

    statements: tuple[LicenseStatement, ...]
    sources: tuple[SourceRef, ...]


def _statement_source(licence: StatedLicence) -> StatementSource:
    """A file by its label, as its path too; a value by its label and the
    place in it (``pyproject.toml project.license``)."""
    source = licence.source
    if licence.is_file:
        return StatementSource(source.label, source.label)
    places = source.location or ()
    named = [places] if isinstance(places, str) else places
    return StatementSource(" ".join((source.label, *named)))


def is_classifier_list(licence: StatedLicence) -> bool:
    """Whether *licence* is the ``License ::`` classifiers of one source that
    name several licences."""
    several = not isinstance(licence.text, str)
    return several and len(licence_classifier_names(licence.text)) > 1


#: The fields that hold an SPDX license expression alone (PEP 639), where
#: classifiers are not to state a licence too: a manifest's, a Core Metadata
#: header, a PyPI record's.
_EXPRESSION_FIELDS: Final = frozenset(
    {
        "project.license",
        "License-Expression",
        "license_expression",
        "info.license_expression",
    }
)


def is_expression_field(licence: StatedLicence) -> bool:
    """Whether *licence* is of a field that holds an SPDX license expression
    (:data:`_EXPRESSION_FIELDS`), not of a free-text one (``License``,
    ``project.license.text``, ``license`` of ``setup.cfg``)."""
    location = licence.source.location
    return isinstance(location, str) and location in _EXPRESSION_FIELDS


def is_of_file_table(source: SourceRef | None) -> bool:
    """Whether *source* is the key of a table that names a licence file."""
    place = None if source is None else source.location
    return isinstance(place, str) and place.endswith("license.file")


def statement_of(
    licence: StatedLicence, *, beside_stated: bool
) -> LicenseStatement | None:
    """*licence* read alone (*beside_stated* as for
    :func:`~pitloom.extract._license_statement.read_statement`)."""
    text, source = licence_text(licence), _statement_source(licence)
    if text is not None and is_classifier_list(licence):
        # No one licence, and no text to read: "or later" of one name beside
        # another licence is no operator between them.
        return LicenseStatement(source.label, READ, NO_MATCH)
    read = read_with_terms(text, source, beside_stated=beside_stated)
    if read is None or not is_of_file_table(licence.source):
        return read
    # the name of a licence alone (``GPL``) is read as a value
    return replace(read, is_file_text=not is_name_alone(read))


def licence_text(licence: StatedLicence) -> str | None:
    """The one text of *licence*: of classifiers, the name they give, or
    their names (:func:`~pitloom.extract._core_metadata.\
license_from_classifiers`)."""
    if isinstance(licence.text, str):
        return licence.text
    return license_from_classifiers(licence.text)


def read_licences(stated: Sequence[StatedLicence]) -> LicenceReading:
    """Each of *stated* read alone. With several, a missing LicenseID
    database is said as for a second opinion (*beside_stated* of
    :func:`~pitloom.extract._license_statement.read_statement`)."""
    several = len(stated) > 1
    read = [statement_of(s, beside_stated=several) for s in stated]
    kept = [(r, s.source) for r, s in zip(read, stated, strict=True) if r is not None]
    return LicenceReading(
        tuple(statement for statement, _ in kept),
        tuple(source for _, source in kept),
    )
