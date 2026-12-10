# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Reconciliation of parsed in-tree installed metadata
(:mod:`pitloom.extract.project.installed`) into the static metadata
(``pyproject.toml``/``setup.cfg``/``setup.py``) -- static always wins on a
genuine disagreement (recorded, never silently substituted); installed
only fills gaps the static source left undeclared. The two are one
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

from pitloom.core.field_conflict import ConflictSide, source_order_conflict
from pitloom.core.project import ProjectMetadata, provenance_key_for
from pitloom.extract._extract_utils import field_declared
from pitloom.extract._license import classify_license, is_weak_licence
from pitloom.extract.project._field_agreement import (
    CONFLICT_CHECKED_FIELDS,
    GAP_FILL_ONLY_FIELDS,
    add_conflict,
    values_agree,
)
from pitloom.messages import emit
from pitloom.messages.metadata import INSTALLED_LINE, METADATA_CONFLICT

log = logging.getLogger(__name__)


def _weak_static_licence(static: ProjectMetadata, installed: ProjectMetadata) -> bool:
    """Whether static's licence is only ``NOASSERTION``/``UNKNOWN`` and the
    installed one states a real licence, which then wins."""
    stated = classify_license(installed.license_name, warn=False)
    return (
        is_weak_licence(static.license_name)
        and stated is not None
        and stated.kind != "noassertion"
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
    *project_dir* names the project in the disagreement ``WARNING:``."""
    provenance_key = provenance_key_for(field_name)
    installed_declared = field_declared(installed.provenance, provenance_key)
    if not installed_declared:
        return
    static_declared = field_declared(static.provenance, provenance_key)
    installed_value = getattr(installed, field_name)
    if not static_declared:
        setattr(merged, field_name, installed_value)
        merged.provenance[provenance_key] = installed.provenance[provenance_key]
        return

    static_value = getattr(static, field_name)
    # Either side can be None even though its own *_declared is True: both
    # this module's own parser and every static producer collapse an
    # explicitly-declared-empty source value to None (`str(x) if x else
    # None` -- `requires-python = ""`, PEP 621's "no constraint" convention
    # matching Poetry's `python = "*"`; likewise an empty/undetected
    # `license`). The recorded candidates' ``value`` is typed ``str``, never
    # ``None``, so it takes the empty string None is equivalent to; the
    # warning says it too.
    comparable_static_value = static_value if static_value is not None else ""
    comparable_installed_value = installed_value if installed_value is not None else ""
    if values_agree(field_name, comparable_static_value, comparable_installed_value):
        if field_name == "license_name" and _weak_static_licence(static, installed):
            merged.license_name = installed.license_name
            merged.provenance[provenance_key] = installed.provenance[provenance_key]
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
            ConflictSide(comparable_static_value, static.provenance[provenance_key]),
            ConflictSide(
                comparable_installed_value, installed.provenance[provenance_key]
            ),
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
            kept=comparable_static_value,
            dropped=comparable_installed_value,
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
    gaps *static* left undeclared. A real disagreement is recorded in the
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
