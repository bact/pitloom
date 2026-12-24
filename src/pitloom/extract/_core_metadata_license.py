# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence a Core-Metadata file states, and the entry of its claim.

:func:`core_metadata_license_with_source` reads the licence of a
``PKG-INFO`` or ``METADATA`` (``License-Expression``, ``License``, then
the ``License ::`` classifiers) and prints the claim that the file states
it at the header picked, as today's entry. The caller names where the
file is (:func:`core_metadata_licence_origin` for a file of an archive or
of a metadata folder; a dependency's record is named by its caller).

See also: :mod:`pitloom.extract._core_metadata` (the cascade and the
other fields) and :mod:`pitloom.extract._license_entries` (the claims).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from pitloom.core.legacy_entry import NO_FIELD
from pitloom.core.lfs_pointer import is_pointer_text
from pitloom.core.stated_licence import StatedLicence, stated_licences
from pitloom.extract._core_metadata import (
    CoreMetadataSource,
    header_text,
    license_cascade,
    stated_licence_classifiers,
)
from pitloom.extract._license import warn_unless_expression
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry

if TYPE_CHECKING:
    from pitloom.extract._extract_utils import CoreMetadata

__all__ = [
    "CLASSIFIER_FIELD",
    "LICENCE_LOCATIONS",
    "core_metadata_licence_origin",
    "core_metadata_licences",
    "core_metadata_license_with_source",
    "header_licences",
    "stated_at",
]

#: The fold a Core-Metadata writer puts before each continuation line of a
#: multi-line value: 8 spaces (setuptools, hatchling), 7 spaces and ``|``
#: (the older ``Description`` convention) or a tab (RFC 5322).
_FOLD_RE: Final = re.compile(r"\n(?:        |       \||\t)")

#: Today's ``Field`` text of a licence the classifiers gave, and the
#: header they are read from.
CLASSIFIER_FIELD: Final = "Classifier"

#: The header a licence is read from, by its index in the cascade
#: (:func:`pitloom.extract._core_metadata.license_cascade`): the location
#: of the claim.
LICENCE_LOCATIONS: Final = ("License-Expression", "License", CLASSIFIER_FIELD)


def _unfolded(value: str | None) -> str | None:
    """*value* with each continuation line's fold removed, so a multi-line
    licence text reads as the bytes the project wrote."""
    if value is None:
        return None
    return _FOLD_RE.sub("\n", value)


def _license_header(msg: CoreMetadata, name: str) -> str | None:
    """Licence header *name* of *msg*, unfolded (:func:`_unfolded`), or
    ``None`` when absent or a whole Git LFS pointer: a licence file not
    pulled, which a build backend wrote in as its text, states no licence
    (:func:`pitloom.extract._license.stated_license` reads a pointer hint
    the same way)."""
    value = _unfolded(header_text(msg, name))
    if value is not None and is_pointer_text(value):
        return None
    return value


def core_metadata_licence_origin(source: CoreMetadataSource) -> LicenceOrigin:
    """The origin of a licence the Core-Metadata file *source* states: the
    claim names the file and what holds it; today's entry names them as
    *source*'s legacy label, with its legacy container as ``File``, and
    writes no ``Field`` for a header."""
    return LicenceOrigin(
        source.at(None),
        label=source.legacy_label,
        file=source.legacy_container,
        field=NO_FIELD,
    )


def stated_at(
    origin: LicenceOrigin, index: int, locations: Sequence[str] = LICENCE_LOCATIONS
) -> LicenceOrigin:
    """*origin* located at the header the cascade picked at *index* of
    *locations*, the classifiers last; today's entry names the classifiers
    alone (``Field: Classifier``)."""
    located = origin._replace(ref=replace(origin.ref, location=locations[index]))
    if index == len(locations) - 1:
        return located._replace(field=CLASSIFIER_FIELD)
    return located


def core_metadata_license_with_source(
    msg: CoreMetadata, origin: LicenceOrigin
) -> tuple[str | None, str]:
    """``(licence, provenance)`` for a Core-Metadata carrier read from
    *origin*: ``License-Expression``, ``License``, then its ``License ::``
    classifiers, by :func:`~pitloom.extract._core_metadata.license_cascade`
    (so a weak ``License-Expression: UNKNOWN`` gives way to ``License``),
    each header unfolded, so *msg* is parsed from the raw
    ``METADATA``/``PKG-INFO`` text
    (:attr:`importlib.metadata.Distribution.metadata` has removed the fold
    already). The provenance is the entry of the claim that *origin*
    states the licence at the header picked
    (:func:`~pitloom.extract._license_entries.stated_licence_entry`); it
    names the classifier when one was used. When none states a licence:
    ``None`` if neither header is present, ``""`` if one is present but
    blank (declared "no value", not absent), and the entry names *origin*
    with no location. A header that is a whole Git LFS pointer is absent
    (:func:`_license_header`). A ``License-Expression`` that is no SPDX
    expression is recorded as text with a ``WARNING:``
    (:func:`~pitloom.extract._license.warn_unless_expression`); a
    ``License`` text is free text, quiet.
    """
    fields = [
        _license_header(msg, "License-Expression"),
        _license_header(msg, "License"),
    ]
    index, licence = license_cascade(fields, msg.get_all(CLASSIFIER_FIELD) or [])
    if index is None:
        entry = stated_licence_entry(origin)
        if fields == [None, None]:
            return None, entry
        return "", entry
    if index == 0:
        warn_unless_expression(licence, "License-Expression")
    return licence, stated_licence_entry(stated_at(origin, index))


def core_metadata_licences(
    msg: CoreMetadata, origin: LicenceOrigin
) -> tuple[StatedLicence, ...]:
    """What each header of the Core-Metadata carrier *msg*, read from
    *origin*, says of the licence, in the order of
    :data:`LICENCE_LOCATIONS`: all of them, not only the one
    :func:`core_metadata_license_with_source` picks. Not interpreted: two
    classifiers are not joined here, which would ask LicenseID and say so."""
    fields = [
        _license_header(msg, "License-Expression"),
        _license_header(msg, "License"),
    ]
    return header_licences(fields, msg.get_all(CLASSIFIER_FIELD) or [], origin)


def header_licences(
    fields: Sequence[str | None],
    classifiers: Iterable[object],
    origin: LicenceOrigin,
    locations: Sequence[str] = LICENCE_LOCATIONS,
) -> tuple[StatedLicence, ...]:
    """What each of *fields*, and the ``License ::`` *classifiers* together,
    of one record at *origin* says of the licence, each at its place in
    *locations*."""
    values = [*fields, stated_licence_classifiers(classifiers)]
    found = stated_licences(
        *((v, stated_at(origin, i, locations).ref) for i, v in enumerate(values))
    )
    return tuple(licence._replace(package=origin.package) for licence in found)
