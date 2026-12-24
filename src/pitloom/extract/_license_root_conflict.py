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
from collections.abc import Iterable, Sequence
from typing import Any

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
from pitloom.messages.licences import (
    FILE_DIFFERS_LINE,
    LICENSE_FILE_CONFLICT,
    PACKAGE_FILE_DIFFERS_LINE,
)
from pitloom.messages.metadata import (
    METADATA_CONFLICT,
    PACKAGE_TWO_STATEMENTS_LINE,
    TWO_STATEMENTS_LINE,
)

__all__ = ["metadata_conflict", "metadata_sources", "say_file_conflict"]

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
    then one of it and one of a later source; ``None`` when all agree."""
    held = list(sources)
    for place, source in enumerate(held):
        found = differing_within(source)
        if found is not None:
            return found
        pairs = (differing(source, other) for other in held[place + 1 :])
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
    sides = [s for s in (_side(one, main) for one in pair or ()) if s is not None]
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


def say_file_conflict(stated: Sequence[RootRead], file: RootRead, project: str) -> None:
    """One ``WARNING:`` (``license-conflict/license-file``) for the *file* of
    *project* that differs from *stated*, what its metadata states: the line
    names the first source of these, and what that one states."""
    first = stated[0]
    line = FILE_DIFFERS_LINE
    subject: dict[str, Any] = {"file": file.shown, "source": first.shown}
    if first.package is not None:
        line = PACKAGE_FILE_DIFFERS_LINE
        subject = {"package": first.package, "path": file.shown}
    own = [r.licence.value for r in stated if r.shown == first.shown]
    names = ", ".join(dict.fromkeys(own))
    key = "|".join((project, names, file.shown, file.licence.value))
    emit(
        log,
        LICENSE_FILE_CONFLICT,
        logging.WARNING,
        line=line,
        once=f"licence-file-differs|{key}",
        **subject,
        field=DECLARED_KEY,
        license=names,
        file_license=file.licence.value,
    )


def _side(licence: StatedLicence, main: RootRead) -> ConflictSide | None:
    """*licence* as one side of the record, *main* as it is declared."""
    if licence.source == main.source:
        return ConflictSide(*main.licence)
    read = read_alone(licence, beside_stated=True)
    return None if read is None else ConflictSide(*read.licence)
