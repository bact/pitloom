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
import posixpath
from collections.abc import Collection, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any, NamedTuple

from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.field_conflict import ConflictSide, source_order_conflict
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance_keys import provenance_key_for
from pitloom.core.stated_licence import StatedLicence, joined_licences
from pitloom.extract._core_metadata import license_from_classifiers
from pitloom.extract._license import (
    is_weak_licence,
    stated_license_entry,
    stating_file,
)
from pitloom.extract._license_detect import decode_text
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract._license_outcomes import Unread
from pitloom.extract._license_root_conflict import statements_differ
from pitloom.extract.project._field_agreement import add_conflict, disagree
from pitloom.extract.project._licence_family import settle_family
from pitloom.extract.project._pyproject_license import (
    licences_from_project_table,
    license_table_file,
)
from pitloom.extract.project._sdist_scan import read_named_member
from pitloom.logging_config import once_path
from pitloom.messages import emit
from pitloom.messages.metadata import METADATA_CONFLICT, SDIST_MANIFEST_LINE
from pitloom.messages.metadata_no_effect import METADATA_NO_EFFECT_PLACEHOLDER

__all__ = ["apply_manifest_licence", "named_licence_file"]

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


class NamedFile(NamedTuple):
    """The file a ``license.file`` table names: its bytes by the path as the
    table spells it, what it *holds*, and why it was not read, by its path."""

    members: Mapping[str, bytes] = MappingProxyType({})
    holds: StatedLicence | None = None
    unread: Mapping[str, Unread] = MappingProxyType({})


def named_licence_file(
    pyproject: object, sdist_path: Path, container: str, picked: Collection[str]
) -> NamedFile:
    """The file that the ``license.file`` table of the archive's *pyproject*
    names, when it is not one of the *picked* licence files, read with the
    others (:class:`NamedFile`)."""
    project = pyproject.get("project") if isinstance(pyproject, dict) else None
    table = project.get("license") if isinstance(project, dict) else None
    file = table.get("file") if isinstance(table, dict) else None
    if not isinstance(file, str) or posixpath.normpath(file) in picked:
        return NamedFile()
    path = posixpath.normpath(file)
    raw = read_named_member(sdist_path, file)
    if raw is None:
        return NamedFile()
    if isinstance(raw, Unread):
        return NamedFile(unread={path: raw})
    held = license_table_file(decode_text(raw, "replace"), path, Path(), container)
    return NamedFile({file: raw}, held)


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
        if held:
            emit(
                log,
                METADATA_NO_EFFECT_PLACEHOLDER,
                logging.INFO,
                once=f"licence-placeholder|{once_path(archive)}|{held}",
                archive=archive,
                field=_KEY,
                license=held,
                source=stating_file(entry),
                expression=side.value,
                file=stating_file(side.entry),
            )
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
    dropped = _side(manifest)
    kept = ConflictSide(str(metadata.license_name), metadata.provenance[_KEY])
    if dropped is None or settle_family(
        metadata, (kept, dropped), archive, quiet=False, sdist=True
    ):
        return
    if not disagree("license_name", kept.value, dropped.value):
        return
    if not statements_differ(header, manifest):
        return
    add_conflict(metadata, _KEY, source_order_conflict(_KEY, kept, dropped))
    emit(
        log,
        METADATA_CONFLICT,
        logging.WARNING,
        line=SDIST_MANIFEST_LINE,
        # an embed reads the project for its config, then for its authors
        once=f"sdist-licence|{once_path(archive)}|{kept.value}|{dropped.value}",
        archive=archive,
        field=_KEY,
        kept=kept.value,
        dropped=dropped.value,
    )
