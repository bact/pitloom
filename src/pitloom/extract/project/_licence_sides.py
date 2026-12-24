# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What two sources of a project's metadata state of its licence, as the two
sides of a conflict, when they differ: one rule for a directory and its
installed copy, an sdist's ``PKG-INFO`` and its manifest, and ``setup.py``
and ``setup.cfg``.

See also: :mod:`pitloom.extract._license_compare` (whether two differ).
"""

from __future__ import annotations

from collections.abc import Sequence

from pitloom.core.field_conflict import ConflictSide
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance_keys import provenance_key_for
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license import stated_license_entry
from pitloom.extract._license_compare import (
    differing,
    differing_within,
    source_licences,
)
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract._license_reading import licence_text
from pitloom.extract._license_root_read import is_project_file, settled_licence

__all__ = ["differing_sides", "licence_side", "metadata_licences"]

_KEY = provenance_key_for("license_name")


def licence_side(licence: StatedLicence) -> ConflictSide | None:
    """The licence *licence* states and its entry, as a directory's reader
    gives them; ``None`` when it states none. The names of classifiers are
    no licence text, however long, so they are not matched as one."""
    origin = LicenceOrigin(licence.source)
    value, entry = licence_text(licence), None
    if isinstance(licence.text, str):
        value, entry = stated_license_entry(licence.text, origin)
    return ConflictSide(value, entry or stated_licence_entry(origin)) if value else None


def metadata_licences(metadata: ProjectMetadata) -> list[StatedLicence]:
    """What the source of *metadata*'s settled licence states, that licence
    first; what every source states when no reader carried it. The project's
    files are left out."""
    stated = [s for s in metadata.stated_licences if not is_project_file(s)]
    settled = settled_licence(metadata)
    if settled is None or settled not in stated:
        return stated
    place = (settled.source.label, settled.source.container)
    own = [s for s in stated if (s.source.label, s.source.container) == place]
    return [settled, *(s for s in own if s != settled)]


def _side_in(metadata: ProjectMetadata, licence: StatedLicence) -> ConflictSide | None:
    """The side *licence* is, by the entry *metadata* holds when it is the
    settled one."""
    if licence == settled_licence(metadata) and metadata.license_name:
        return ConflictSide(metadata.license_name, metadata.provenance[_KEY])
    return licence_side(licence)


def differing_sides(
    metadata: ProjectMetadata,
    ours: Sequence[StatedLicence],
    theirs: Sequence[StatedLicence],
    other: ProjectMetadata | None = None,
) -> tuple[ConflictSide, ConflictSide] | None:
    """The two sides of the first difference between *ours*, what
    *metadata*'s source states, and *theirs*, of *other* when it is read
    already; ``None`` when they agree, and when *ours*, of which the settled
    licence is, differs in itself or neither names a licence, which the
    project's licence rules say, with every source at hand
    (:mod:`pitloom.extract._license_root_conflict`)."""
    sources = source_licences(ours), source_licences(theirs)
    if differing_within(sources[0]) is not None:
        return None
    if not (sources[0].naming or sources[1].naming):
        return None
    pair = differing(*sources)
    if pair is None:
        return None
    first = _side_in(metadata, pair[0])
    second = licence_side(pair[1]) if other is None else _side_in(other, pair[1])
    return None if first is None or second is None else (first, second)
