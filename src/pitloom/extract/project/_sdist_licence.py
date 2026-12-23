# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence an sdist's archived ``pyproject.toml`` states beside its
``PKG-INFO``: the two are one statement, ``PKG-INFO`` first, so the
manifest fills in a licence ``PKG-INFO`` does not state, and one that
differs is a conflict, not a second declared licence.

See also: :mod:`pitloom.extract.project.sdist` (the caller) and
:mod:`pitloom.extract.project._installed_reconcile` (the same rule for a
directory and its installed copy).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.field_conflict import ConflictSide, source_order_conflict
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance_keys import provenance_key_for
from pitloom.core.stated_licence import StatedLicence, joined_licences
from pitloom.extract._core_metadata import license_from_classifiers
from pitloom.extract._license import is_weak_licence, stated_license_entry
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract._license_reading import statement_of
from pitloom.extract._license_relation import names_no_licence, relate
from pitloom.extract._license_statement import NO_MATCH
from pitloom.extract.project._field_agreement import add_conflict, disagree
from pitloom.extract.project._licence_family import settle_family
from pitloom.extract.project._pyproject_license import licences_from_project_table
from pitloom.messages import emit
from pitloom.messages.metadata import METADATA_CONFLICT, SDIST_MANIFEST_LINE

__all__ = ["apply_manifest_licence"]

log = logging.getLogger(__name__)

_KEY = provenance_key_for("license_name")


def _weak(licence: StatedLicence) -> bool:
    return isinstance(licence.text, str) and is_weak_licence(licence.text.strip())


def _side(licence: StatedLicence) -> ConflictSide | None:
    """The licence *licence* states and its entry, as a directory's reader
    gives them; ``None`` when it states none."""
    origin = LicenceOrigin(licence.source)
    text = licence.text
    if not isinstance(text, str):
        text = license_from_classifiers(text) or ""
    value, entry = stated_license_entry(text, origin)
    return ConflictSide(value, entry or stated_licence_entry(origin)) if value else None


def _differ(held: StatedLicence, other: StatedLicence) -> bool:
    """Whether the two, each read alone, state two licences. The header a
    build wrote from the manifest's text or ``file`` table is that text,
    folded, and may say less or more of the variant; a text that could not
    be read, or that names no one licence (several, a notice), tells
    nothing."""
    if isinstance(held.text, str) and isinstance(other.text, str):
        if held.text.split() == other.text.split():
            return False
    first = statement_of(held, beside_stated=True)
    second = statement_of(other, beside_stated=True)
    if first is None or second is None:
        return False
    if names_no_licence(first) != names_no_licence(second):
        return False  # one names none: the other is declared
    if first.expression is not None and second.expression is not None:
        return relate(first, second).conflict
    return all(s.expression or s.outcome == NO_MATCH for s in (first, second))


def apply_manifest_licence(
    metadata: ProjectMetadata,
    project: dict[str, Any],
    members: Mapping[str, bytes],
    container: str,
    archive: str,
) -> None:
    """Fill in, on *metadata* read from ``PKG-INFO``, the licence the
    archive's ``[project]`` table (*project*) states, when ``PKG-INFO``
    states none or only a placeholder; when both state one and they differ,
    record the conflict, with one ``WARNING:`` (``metadata-conflict``)
    naming *archive*, and keep ``PKG-INFO``'s. *members*: the archive's
    licence files, for a ``file`` table; *container*: the archive's name in
    a claim. Several classifiers fill in, but are not compared: ``PKG-INFO``
    holds the same ones."""
    carried = licences_from_project_table(project, members.get, container)
    if not carried:
        return
    first = next((c for c in carried if not _weak(c)), carried[0])
    held = (metadata.license_name or "").strip()
    entry = metadata.provenance.get(_KEY)
    source = entry.claim.source if isinstance(entry, LegacyEntry) else None
    header = next((s for s in metadata.stated_licences if s.source == source), None)
    metadata.stated_licences = joined_licences(metadata.stated_licences, carried)
    if held and not is_weak_licence(held):
        several = not isinstance(first.text, str) and len(first.text) > 1
        if header is not None and not (several or _weak(first)):
            _compare(metadata, header, first, archive)
        return
    side = None if held and _weak(first) else _side(first)
    if side is not None:
        metadata.license_name = side.value
        metadata.provenance[_KEY] = side.entry


def _compare(
    metadata: ProjectMetadata,
    header: StatedLicence,
    manifest: StatedLicence,
    archive: str,
) -> None:
    """Record on *metadata* that *manifest* differs from *header*, the
    licence taken from ``PKG-INFO``, when it does."""
    if not _differ(header, manifest):
        return
    dropped = _side(manifest)
    kept = ConflictSide(str(metadata.license_name), metadata.provenance[_KEY])
    if dropped is None or settle_family(
        metadata, (kept, dropped), archive, quiet=False
    ):
        return
    if not disagree("license_name", kept.value, dropped.value):
        return
    add_conflict(metadata, _KEY, source_order_conflict(_KEY, kept, dropped))
    emit(
        log,
        METADATA_CONFLICT,
        logging.WARNING,
        line=SDIST_MANIFEST_LINE,
        dir=archive,
        field=_KEY,
        kept=kept.value,
        dropped=dropped.value,
    )
