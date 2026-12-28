# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A stated licence that names only a family of licences, beside a licence
of that family: the one rule for every place that compares two licences.

``BSD License`` (a trove classifier's name) says which family and not which
licence; ``BSD-3-Clause`` is one of its members. The two do not conflict:
the member says more. A licence outside the family does conflict. The
families are LicenseID's (:func:`licenseid.in_family`); Pitloom keeps no
table of them. A pair LicenseID cannot tell is no member.

See also: :mod:`pitloom.extract._license_relation` (the relation of two
licence statements, which asks here for the family and member levels) and
:mod:`pitloom.assemble.spdx3._document_conflicts` (a caller's conclusion),
:mod:`pitloom.extract.project._licence_family` (two sources of a project)
and :mod:`pitloom.core.dataset_merge` (two references to a dataset).
"""

from __future__ import annotations

import functools
from typing import Final, NamedTuple

from licenseid import in_family

from pitloom.extract._license_classify import classify_license
from pitloom.extract._license_resolve import forget_with_resolutions, shared_resolution

__all__ = [
    "Narrowing",
    "in_named_family",
    "named_family",
    "narrowing",
]

#: Any one SPDX id: LicenseID answers ``None`` about it only for a name
#: that is no family, or one with no members (``Public Domain``).
_PROBE_ID: Final = "MIT"
#: The longest value whose family is kept: longer than any name of one.
_MAX_NAME: Final = 200


class Narrowing(NamedTuple):
    """Two licence values of which one names only a *family* and the other,
    the *member*, is a licence of it, each as classified."""

    family: str
    member: str
    #: Whether the first value given is the family.
    family_first: bool


def named_family(value: str | None) -> str | None:
    """*value*, stripped, when it names a family of licences LicenseID
    knows and no licence (``BSD License``, or the whole classifier), else
    ``None``: a name that is also one licence (``MIT License``), a
    placeholder and a text are none."""
    if value is None or len(value) > _MAX_NAME or shared_resolution(value) is None:
        return _family_of(value)
    return _family_kept(value)


def _family_of(value: str | None) -> str | None:
    """:func:`named_family`, looked up."""
    classified = classify_license(value, warn=False)
    if classified is None or classified.kind != "text":
        return None
    name = classified.value
    return None if in_family(_PROBE_ID, name) is None else name


#: :func:`_family_of`, its answers kept: many statements are each asked of
#: several times. Of a value LicenseID could be asked about only.
_family_kept = functools.lru_cache(maxsize=4096)(_family_of)
forget_with_resolutions(_family_kept.cache_clear)


def in_named_family(family: str, licence: str) -> bool | None:
    """Whether *licence*, one SPDX id (or one ``WITH`` an exception), is in
    *family*, a name :func:`named_family` gave; ``None`` when LicenseID
    cannot tell (an expression of several licences, a GNU id that states
    no "or later" against an "or later" family)."""
    return in_family(licence, family)


def narrowing(first: str | None, second: str | None) -> Narrowing | None:
    """The :class:`Narrowing` of *first* and *second*, whichever names the
    family; ``None`` when neither names only a family, when the other is
    outside it, and when LicenseID cannot tell."""
    for stated, other, family_first in ((first, second, True), (second, first, False)):
        family = named_family(stated)
        licence = classify_license(other, warn=False)
        if family is None or licence is None or licence.kind != "expression":
            continue
        if in_named_family(family, licence.value) is True:
            return Narrowing(family, licence.value, family_first)
    return None
