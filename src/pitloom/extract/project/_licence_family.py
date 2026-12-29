# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two sources of a project's licence of which one names only a family
(``BSD License``) and the other a licence of it: the project's licence is
the member, whichever source comes first, and there is no conflict.

See also: :mod:`pitloom.extract._license_family` (the rule),
:mod:`pitloom.extract.project._field_agreement` (every other
disagreement) and its two callers,
:mod:`pitloom.extract.project._installed_reconcile` and
:mod:`pitloom.extract.project._setuptools_conflicts`.
"""

from __future__ import annotations

import logging
from dataclasses import replace

from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.field_conflict import ConflictSide
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance_keys import provenance_key_for
from pitloom.extract._license_family import narrowing
from pitloom.messages.licences import say_project_family

log = logging.getLogger(__name__)


def _beside_family(member: ConflictSide, family: ConflictSide, name: str) -> str:
    """The entry of *member* with the claim of *family*'s source, which
    states only *name*, beside its own; as it is when either keeps no claim,
    a library caller's."""
    entry, other = member.entry, family.entry
    if not isinstance(entry, LegacyEntry) or not isinstance(other, LegacyEntry):
        return entry
    claim = replace(other.claim, value=name)
    beside = (*entry.beside, *(() if claim in entry.beside else (claim,)))
    return LegacyEntry.of(str(entry), entry.claim, beside)


def settle_family(
    metadata: ProjectMetadata,
    sides: tuple[ConflictSide, ConflictSide],
    project: str,
    *,
    quiet: bool,
    sdist: bool = False,
) -> bool:
    """Whether one of the *sides*, two sources' licences, names only a
    family the other is a licence of. When so, *metadata* states the
    member, by its own source's entry with the claim of the family's beside
    it, and one ``INFO:`` (``license-ambiguous/family``) says it
    unless *quiet*. *project* names the project in that line: its directory,
    or, with *sdist*, its archive. Not when the family was kept over a third
    source's licence (*metadata* holds their conflict): the member replacing it
    would be no side of the record."""
    key = provenance_key_for("license_name")
    found = narrowing(sides[0].value, sides[1].value)
    if found is None:
        return False
    family, member = sides if found.family_first else (sides[1], sides[0])
    if metadata.field_conflicts.get(key) and metadata.license_name != member.value:
        return False
    metadata.license_name = member.value
    metadata.provenance[key] = _beside_family(member, family, found.family)
    if not quiet:
        say_project_family(log, project, found.family, found.member, sdist=sdist)
    return True
