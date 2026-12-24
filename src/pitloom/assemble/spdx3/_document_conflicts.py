# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Emit a conflict Annotation per :attr:`ProjectMetadata.field_conflicts`
entry on the main project package.

See also: :mod:`pitloom.assemble.spdx3._license_conclusion`'s
:func:`~pitloom.assemble.spdx3._license_conclusion.attach_package_licenses`,
whose licence conflict wiring this generalises to any
:class:`~pitloom.core.project.ProjectMetadata` field (e.g. a field an
in-tree ``.egg-info``/``.dist-info`` disagreed with, see
:mod:`pitloom.extract.project.installed`).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.provenance import build_conflict_annotation
from pitloom.core.field_conflict import FieldConflict, conflict_candidates
from pitloom.core.models import generate_spdx_id
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id


def attach_metadata_field_conflicts(
    metadata: ProjectMetadata,
    main_package: spdx3.software_Package,
    creation_info: spdx3.CreationInfo,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
) -> None:
    """Emit one conflict Annotation per ``metadata.field_conflicts``
    entry on the main project package, its candidates printed from what
    the entry holds (:func:`~pitloom.core.field_conflict.conflict_candidates`).

    Iterates ``metadata.field_conflicts.items()`` in the dict's own
    insertion order -- deterministic because each producer
    (:func:`pitloom.extract.project._installed_reconcile.reconcile_installed_metadata`,
    :func:`pitloom.extract.project._setuptools_conflicts.record_setuptools_conflicts`)
    adds in a fixed field order, never a ``set``'s iteration order.
    """
    attach_field_conflicts(
        metadata.field_conflicts,
        main_package,
        (creation_info, metadata.name, doc_uuid),
        exporter,
    )


def attach_field_conflicts(
    field_conflicts: Mapping[str, Iterable[FieldConflict]],
    package: spdx3.software_Package,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
) -> None:
    """Emit one conflict Annotation on *package* for each field of
    *field_conflicts*, in their order. *doc* is the creation info, document
    name and uuid."""
    creation_info, doc_name, doc_uuid = doc
    for field_name, conflicts in field_conflicts.items():
        exporter.add_annotation(
            build_conflict_annotation(
                subject_spdx_id=require_spdx_id(package),
                field=field_name,
                candidates=conflict_candidates(conflicts),
                creation_info=creation_info,
                annotation_spdx_id=generate_spdx_id(
                    "Annotation", doc_name=doc_name, doc_uuid=doc_uuid
                ),
            )
        )


__all__ = ["attach_field_conflicts", "attach_metadata_field_conflicts"]
