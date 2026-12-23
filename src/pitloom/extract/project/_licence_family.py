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

from pitloom.core.field_conflict import ConflictSide
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance_keys import provenance_key_for
from pitloom.extract._license_family import narrowing, tag_narrowed_from
from pitloom.messages.licences import say_project_family

log = logging.getLogger(__name__)


def settle_family(
    metadata: ProjectMetadata,
    sides: tuple[ConflictSide, ConflictSide],
    project_dir: str,
    *,
    quiet: bool,
) -> bool:
    """Whether one of the *sides*, two sources' licences, names only a
    family the other is a licence of. When so, *metadata* states the
    member, by its own source's entry with the family's name as
    ``Narrowed-From``, and one ``INFO:`` (``license-ambiguous/family``) says it
    unless *quiet*. *project_dir* names the project in that line. Not when
    the family was kept over a third source's licence (*metadata* holds
    their conflict): the member replacing it would be no side of the record."""
    key = provenance_key_for("license_name")
    found = narrowing(sides[0].value, sides[1].value)
    if found is None:
        return False
    member = sides[1] if found.family_first else sides[0]
    if metadata.field_conflicts.get(key) and metadata.license_name != member.value:
        return False
    metadata.license_name = member.value
    metadata.provenance[key] = tag_narrowed_from(member.entry, found.family)
    if not quiet:
        say_project_family(log, project_dir, found.family, found.member)
    return True
