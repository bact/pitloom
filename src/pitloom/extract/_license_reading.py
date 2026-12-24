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
from typing import NamedTuple

from pitloom.core.claim import SourceRef
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._core_metadata import license_from_classifiers
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)

__all__ = ["LicenceReading", "licence_text", "read_licences", "statement_of"]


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


def statement_of(
    licence: StatedLicence, *, beside_stated: bool
) -> LicenseStatement | None:
    """*licence* read alone (*beside_stated* as for
    :func:`~pitloom.extract._license_statement.read_statement`)."""
    return read_statement(
        licence_text(licence), _statement_source(licence), beside_stated=beside_stated
    )


def licence_text(licence: StatedLicence) -> str | None:
    """The one text of *licence*: classifiers are the licence they state
    together (:func:`~pitloom.extract._core_metadata.\
license_from_classifiers`), which asks LicenseID for several."""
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
