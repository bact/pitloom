# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two statements of one project's metadata that differ: a ``License`` field
and a classifier, an sdist's ``PKG-INFO`` and its manifest.

See also: :mod:`pitloom.extract._license_compare` (whether two differ),
:mod:`pitloom.extract._license_root` (what is concluded beside
such a conflict), :mod:`pitloom.extract.project._field_agreement` (two
sources a reader compares).
"""

from __future__ import annotations

import logging
from itertools import combinations

from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    source_order_conflict,
)
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_compare import two_licences
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootRead,
    is_project_file,
    read_alone,
    subject_of,
)
from pitloom.messages import emit
from pitloom.messages.metadata import (
    METADATA_CONFLICT,
    PACKAGE_TWO_STATEMENTS_LINE,
    TWO_STATEMENTS_LINE,
)

__all__ = ["metadata_conflict"]

log = logging.getLogger(__name__)


def metadata_conflict(
    main: RootRead, beside: RootRead | None, metadata: ProjectMetadata
) -> FieldConflict | None:
    """The conflict of the first two statements of the project's *metadata*
    that differ, *main*, its settled licence, before the others and *beside*,
    the one declared in its place, next, with one
    ``WARNING:`` (``metadata-conflict``); ``None`` when there is none. For a
    licence of a reader only: a library caller's has no source."""
    if main.source is None:
        return None
    stated = [s for s in metadata.stated_licences if not is_project_file(s)]
    first = [main.source, None if beside is None else beside.source]
    stated.sort(key=lambda s: first.index(s.source) if s.source in first else 2)
    pair = next((p for p in combinations(stated, 2) if two_licences(*p)), ())
    sides = [s for s in (_side(one, main) for one in pair) if s is not None]
    if not sides:
        return None
    kept, dropped = sides
    emit(
        log,
        METADATA_CONFLICT,
        logging.WARNING,
        line=TWO_STATEMENTS_LINE
        if main.package is None
        else PACKAGE_TWO_STATEMENTS_LINE,
        once=f"two-licences|{metadata.name}|{kept}|{dropped}",
        **subject_of(main),
        field=DECLARED_KEY,
        kept=kept.value,
        dropped=dropped.value,
    )
    return source_order_conflict(DECLARED_KEY, kept, dropped)


def _side(licence: StatedLicence, main: RootRead) -> ConflictSide | None:
    """*licence* as one side of the record, *main* as it is declared."""
    if licence.source == main.source:
        return ConflictSide(*main.licence)
    read = read_alone(licence, beside_stated=True)
    return None if read is None else ConflictSide(*read.licence)
