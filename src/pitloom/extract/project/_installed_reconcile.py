# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Reconciliation of parsed in-tree installed metadata
(:mod:`pitloom.extract.project.installed`) into the static metadata
(``pyproject.toml``/``setup.cfg``/``setup.py``) -- static always wins on a
genuine disagreement (recorded, never silently substituted); installed
only fills gaps the static source left undeclared, or absent (stated
empty). The two are one
statement, so the difference is settled by the order of the sources
(:func:`~pitloom.core.field_conflict.source_order_conflict`).

See :mod:`pitloom.extract.project.installed` for discovery and parsing;
see ``working-docs/implementation/installed-dist-info-source.md`` for the full
design.
"""

from __future__ import annotations

import dataclasses
import logging
from pathlib import Path

from pitloom.core.claim import Claim, ClaimText
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import ConflictSide, source_order_conflict
from pitloom.core.field_origin import project_url_field
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata, provenance_key_for
from pitloom.core.value_strength import Stated, gives_way_to
from pitloom.extract._extract_utils import field_declared
from pitloom.extract.project._field_agreement import (
    CONFLICT_CHECKED_FIELDS,
    GAP_FILL_ONLY_FIELDS,
    add_conflict,
    disagree,
    gives_way,
    stated,
)
from pitloom.messages import emit
from pitloom.messages.metadata import (
    INSTALLED_LINE,
    METADATA_CONFLICT,
    METADATA_NO_EFFECT_EMPTY,
)

log = logging.getLogger(__name__)


def _stated_side(
    metadata: ProjectMetadata, field_name: str, provenance_key: str
) -> Stated[str] | None:
    """*metadata*'s value of *field_name* as its source states it; ``None``
    when the source does not state the field, or states it empty or blank
    (held as ``None`` with its provenance recorded): absent, so it gives
    way to the other source and is no candidate of a conflict (step 8 Q16,
    ruled 2026-12-21)."""
    if not field_declared(metadata.provenance, provenance_key):
        return None
    return stated(field_name, getattr(metadata, field_name))


def _take_installed(
    merged: ProjectMetadata,
    installed: ProjectMetadata,
    field_name: str,
    provenance_key: str,
) -> None:
    """Set *field_name* on *merged* to *installed*'s value, with its entry."""
    setattr(merged, field_name, getattr(installed, field_name))
    merged.provenance[provenance_key] = installed.provenance[provenance_key]


def _say_declared_empty(
    static: ProjectMetadata,
    provenance_key: str,
    installed_side: Stated[str],
    project_dir: Path,
) -> None:
    """One ``INFO:`` (``metadata-no-effect/empty``), once per project and
    field, when *static* declares the field empty and the installed value
    is taken; nothing when *static* does not declare it."""
    if not field_declared(static.provenance, provenance_key):
        return
    emit(
        log,
        METADATA_NO_EFFECT_EMPTY,
        logging.INFO,
        once=f"declared-empty|{project_dir}|{provenance_key}",
        dir=project_dir,
        field=provenance_key,
        license=installed_side.value,
    )


def _reconcile_conflict_checked_field(
    merged: ProjectMetadata,
    static: ProjectMetadata,
    installed: ProjectMetadata,
    field_name: str,
    project_dir: Path,
    *,
    quiet: bool,
) -> None:
    """Reconcile one of ``CONFLICT_CHECKED_FIELDS`` in place on *merged*;
    *project_dir* names the project in the disagreement ``WARNING:``.

    An absent side (:func:`_stated_side`) gives way: installed fills the
    field when static's is absent, and nothing changes when installed's
    is. A placeholder of static gives way to an installed value that is
    no placeholder
    (:func:`~pitloom.extract.project._field_agreement.gives_way`; a
    placeholder version is held as no value, so only a licence meets
    this); an installed placeholder gives way to static's value. Two
    stated values that do not agree
    (:func:`~pitloom.extract.project._field_agreement.disagree`, which
    never counts a placeholder) are a conflict, static kept."""
    provenance_key = provenance_key_for(field_name)
    installed_side = _stated_side(installed, field_name, provenance_key)
    if installed_side is None:
        return
    static_side = _stated_side(static, field_name, provenance_key)
    if static_side is None and not quiet:
        _say_declared_empty(static, provenance_key, installed_side, project_dir)
    if static_side is None or gives_way(
        field_name, static_side.value, installed_side.value
    ):
        _take_installed(merged, installed, field_name, provenance_key)
        return
    if not disagree(field_name, static_side.value, installed_side.value):
        return

    # Keyed by provenance_key, not field_name, so license_name's conflict
    # lands under "license" -- matching deps_license.py's own declared-
    # vs-concluded conflict field label for the same underlying concept,
    # rather than a second, inconsistent "license_name" label for what a
    # consumer would otherwise read as two different fields.
    add_conflict(
        merged,
        provenance_key,
        source_order_conflict(
            provenance_key,
            ConflictSide(static_side.value, static.provenance[provenance_key]),
            ConflictSide(installed_side.value, installed.provenance[provenance_key]),
        ),
    )
    if not quiet:
        emit(
            log,
            METADATA_CONFLICT,
            logging.WARNING,
            line=INSTALLED_LINE,
            dir=project_dir,
            field=provenance_key,
            kept=static_side.value,
            dropped=installed_side.value,
        )


def _reconcile_gap_fill_field(
    merged: ProjectMetadata,
    static: ProjectMetadata,
    installed: ProjectMetadata,
    field_name: str,
) -> None:
    """Reconcile one of ``GAP_FILL_ONLY_FIELDS`` in place on *merged*."""
    provenance_key = provenance_key_for(field_name)
    if field_declared(static.provenance, provenance_key):
        if field_name == "urls":
            _fill_placeholder_urls(merged, static, installed)
        return
    if not field_declared(installed.provenance, provenance_key):
        return
    value = getattr(installed, field_name)
    # keywords/urls are container-valued (list/dict): copy before handing
    # to merged, so merged's later mutations never reach *installed*.
    if isinstance(value, (dict, list)):
        value = value.copy()
    setattr(merged, field_name, value)
    merged.provenance[provenance_key] = installed.provenance[provenance_key]


def _claims(entry: str | None) -> tuple[Claim, ...] | None:
    """The claims of *entry*, a provenance entry; ``None`` when it is not
    in the claim form."""
    return entry_claims(entry) if isinstance(entry, ClaimText) else None


def _fill_placeholder_urls(
    merged: ProjectMetadata, static: ProjectMetadata, installed: ProjectMetadata
) -> None:
    """On *merged*, each URL *static* states only as a placeholder that
    gives way to *installed*'s URL of the same label
    (:func:`~pitloom.core.value_strength.gives_way_to`), that label's claim
    with it; *static*'s other labels and claims stay. Nothing changes
    when either entry does not read as claims, or *installed*'s names no
    such label."""
    filled = {
        label: url
        for label, url in installed.urls.items()
        if gives_way_to("url", static.urls.get(label), url)
    }
    fields = {project_url_field(label) for label in filled}
    static_claims = _claims(static.provenance["urls"])
    installed_claims = _claims(installed.provenance.get("urls"))
    if not fields or static_claims is None or installed_claims is None:
        return
    added = [claim for claim in installed_claims if claim.field in fields]
    if len(added) != len(fields):
        return
    kept = [claim for claim in static_claims if claim.field not in fields]
    merged.urls = {**static.urls, **filled}
    merged.provenance["urls"] = claims_entry(*kept, *added)


def reconcile_installed_metadata(
    static: ProjectMetadata,
    installed: ProjectMetadata,
    project_dir: Path,
    *,
    quiet: bool = False,
) -> ProjectMetadata:
    """Fold *installed* (parsed from an in-tree ``.egg-info``/``.dist-info``)
    into *static* (``pyproject.toml``/``setup.cfg``/``setup.py``). *static*
    stays authoritative on any genuine disagreement; *installed* only fills
    gaps *static* left undeclared (or, for ``CONFLICT_CHECKED_FIELDS``,
    stated empty: absent). A real disagreement is recorded in the
    result's ``field_conflicts`` and logged as a ``WARNING:``, never
    silently substituted.

    *project_dir* only names the project in the ``WARNING:`` line.

    Only ``CONFLICT_CHECKED_FIELDS`` and ``GAP_FILL_ONLY_FIELDS``
    (:mod:`pitloom.extract.project._field_agreement`)
    participate, iterated in :func:`dataclasses.fields`'s declaration order
    (never a ``set``'s), so the result, ``field_conflicts`` insertion order
    included, is deterministic. Every other field (``name``, ``provenance``,
    ``files``, ``locked_dependencies``, ``locked_dependency_hashes``,
    ``authors``, ``dependencies``, ``readme``) is left untouched, and
    ``field_conflicts`` is only added to
    (:func:`~pitloom.extract.project._field_agreement.add_conflict`).
    """
    # replace_with_fresh_containers() (never a bare dataclasses.replace(),
    # which would alias every container field -- including provenance and
    # field_conflicts -- to *static*'s own object) gives every dict/list
    # field a fresh shallow copy up front, since this function writes into
    # both `merged.provenance[key] = ...` and
    # `merged.field_conflicts` (via add_conflict) below and neither write may
    # leak back into the caller's own *static* object (see
    # working-docs/implementation/installed-dist-info-source.md).
    merged = static.replace_with_fresh_containers()
    merged.version_placeholder_files = (
        static.version_placeholder_files + installed.version_placeholder_files
    )
    for f in dataclasses.fields(ProjectMetadata):
        if f.name in CONFLICT_CHECKED_FIELDS:
            _reconcile_conflict_checked_field(
                merged, static, installed, f.name, project_dir, quiet=quiet
            )
        elif f.name in GAP_FILL_ONLY_FIELDS:
            _reconcile_gap_fill_field(merged, static, installed, f.name)
    return merged
