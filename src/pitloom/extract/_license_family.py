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

from typing import Final, NamedTuple

from licenseid import in_family

from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.legacy_licence_entry import with_segments
from pitloom.core.provenance import (
    parse_provenance_value,
    provenance_segment,
    without_provenance_segment,
)
from pitloom.extract._license_classify import classify_license

__all__ = [
    "NARROWED_FROM_KEY",
    "Narrowing",
    "in_named_family",
    "named_family",
    "narrowing",
    "split_narrowed_from",
    "tag_narrowed_from",
]

#: The provenance key of a licence that is a member of the family another
#: source names: the value that names only the family.
NARROWED_FROM_KEY: Final = "Narrowed-From"

#: Any one SPDX id: LicenseID answers ``None`` about it only for a name
#: that is no family, or one with no members (``Public Domain``).
_PROBE_ID: Final = "MIT"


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
    classified = classify_license(value, warn=False)
    if classified is None or classified.kind != "text":
        return None
    name = classified.value
    return None if in_family(_PROBE_ID, name) is None else name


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


def tag_narrowed_from(provenance: str, family: str) -> str:
    """*provenance*, the entry of a licence, with the key ``Narrowed-From``:
    the value another source states, which names only its *family*. An
    entry that has the key already is kept as it is. The claim an entry
    keeps (:class:`~pitloom.core.claim.entry.LegacyEntry`) is kept: the key
    says what another source states, the claim is still of this one."""
    if NARROWED_FROM_KEY.lower() in parse_provenance_value(provenance):
        return provenance
    segment = provenance_segment("", NARROWED_FROM_KEY, family)
    tagged = with_segments(provenance, segment)
    if isinstance(provenance, LegacyEntry):
        return LegacyEntry.of(tagged, provenance.claim, provenance.beside)
    return tagged


def split_narrowed_from(provenance: str) -> tuple[str, str | None]:
    """*provenance* without its ``Narrowed-From`` segment
    (:func:`~pitloom.core.provenance.without_provenance_segment`),
    and the family's name; as given, and ``None``, when it has none."""
    family = parse_provenance_value(provenance).get(NARROWED_FROM_KEY.lower())
    if family is None:
        return provenance, None
    return without_provenance_segment(provenance, NARROWED_FROM_KEY), family
