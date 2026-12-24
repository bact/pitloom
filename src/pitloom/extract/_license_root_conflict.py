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
from collections.abc import Iterable

from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    source_order_conflict,
)
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_compare import (
    Pair,
    SourceLicences,
    differing,
    differing_within,
    source_licences,
)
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

__all__ = ["metadata_conflict", "metadata_sources"]

log = logging.getLogger(__name__)


def metadata_sources(main: RootRead, metadata: ProjectMetadata) -> list[SourceLicences]:
    """What each file or record of the project's *metadata* states of its
    licence, in the order carried, that of *main*, its settled licence,
    first."""
    stated = [s for s in metadata.stated_licences if not is_project_file(s)]
    settled = [s for s in stated if s.source == main.source]
    groups: dict[tuple[str, str | None], list[StatedLicence]] = {}
    for one in settled + stated:
        group = groups.setdefault((one.source.label, one.source.container), [])
        if one not in group:
            group.append(one)
    return [source_licences(group, main.source) for group in groups.values()]


def _two_that_differ(sources: Iterable[SourceLicences]) -> Pair | None:
    """The first two statements that differ, source by source: those of one,
    then one of it and one of a later source; ``None`` when all agree. Two
    later sources that name no licence (``BSD``, ``Dual``) give way to one
    that does, and are not compared."""
    held = list(sources)
    named = any(source.naming for source in held)
    for place, source in enumerate(held):
        found = differing_within(source)
        if found is not None:
            return found
        pairs = (
            differing(source, other)
            for other in held[place + 1 :]
            if source.naming or other.naming or not named
        )
        if (found := next(filter(None, pairs), None)) is not None:
            return found
    return None


def metadata_conflict(
    main: RootRead, metadata: ProjectMetadata
) -> FieldConflict | None:
    """The conflict of the first two statements of the project's *metadata*
    that differ (:func:`_two_that_differ`), the source of *main*, its settled
    licence, first, with one ``WARNING:``
    (``metadata-conflict``); ``None`` when there is none. For a licence of a
    reader only: a library caller's has no source."""
    if main.source is None:
        return None
    pair = _two_that_differ(metadata_sources(main, metadata))
    if pair is not None and pair[1].source == main.source:
        # a field too long to be declared: the settled classifier is kept
        pair = (pair[1], pair[0])
    reads = [_read_of(one, main) for one in pair or ()]
    sides = [r for r in reads if r is not None]
    if len(sides) < 2:
        return None
    kept, dropped = (ConflictSide(*read.licence) for read in sides)
    emit(
        log,
        METADATA_CONFLICT,
        logging.WARNING,
        line=TWO_STATEMENTS_LINE
        if main.package is None
        else PACKAGE_TWO_STATEMENTS_LINE,
        once=f"two-licences|{metadata.name}|{kept}|{dropped}",
        **subject_of(sides[0]),
        field=DECLARED_KEY,
        kept=kept.value,
        dropped=dropped.value,
    )
    return source_order_conflict(DECLARED_KEY, kept, dropped)


def _read_of(licence: StatedLicence, main: RootRead) -> RootRead | None:
    """*licence* read alone, *main* as it is declared."""
    if licence.source == main.source:
        return main
    return read_alone(licence, beside_stated=True)
