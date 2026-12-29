# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Write the conflicts of :attr:`ProjectMetadata.field_conflicts` as
Annotations on the main project package: ``conflict/1``, with the value
kept and the rule that kept it.

See also: :mod:`pitloom.assemble.spdx3._conflict_written` (the record as
written), :mod:`pitloom.assemble.spdx3._dep_conflicts` (a dependency's) and
:mod:`pitloom.assemble.spdx3._license_record` (the licence's, of the project
and of a dependency).
"""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._conflict_written import record_to_write
from pitloom.assemble.spdx3._main_package_provenance import SBOM_FIELD_NAMES
from pitloom.assemble.spdx3.provenance import (
    build_conflict_record_annotation,
)
from pitloom.core import claim as cm
from pitloom.core.annotation_id import annotation_id
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id


def attach_metadata_field_conflicts(
    metadata: ProjectMetadata,
    main_package: spdx3.software_Package,
    creation_info: spdx3.CreationInfo,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
) -> None:
    """Add to *exporter* an Annotation on *main_package* for each conflict
    of *metadata*'s ``field_conflicts``: one ``conflict/1`` record for each
    value kept (the two author options are two selections, so two records),
    under the field's name in the SBOM; not of the licence, whose one record
    is of every source of it
    (:mod:`pitloom.assemble.spdx3._license_record`). In every provenance format and at
    every detail level (ruled 2026-12-09, step 8 Q10).

    A conflict with no whole record to write (a library caller's own) is left
    out, with a ``WARNING:``
    (:func:`~pitloom.assemble.spdx3._conflict_written.record_to_write`).

    The order is that of the dict, then of the conflicts held, each fixed
    by its producer
    (:func:`pitloom.extract.project._installed_reconcile.reconcile_installed_metadata`,
    :func:`pitloom.extract.project._setuptools_conflicts.record_setuptools_conflicts`),
    never a ``set``'s."""
    subject = require_spdx_id(main_package)

    def next_id() -> str:
        return annotation_id(cm.CONFLICT_KIND, metadata.name, doc_uuid)

    for name, conflicts in metadata.field_conflicts.items():
        if name == cm.LICENSE_FIELD:
            continue
        for conflict in conflicts:
            field = SBOM_FIELD_NAMES.get(name, name)
            record = record_to_write(conflict, field, metadata.name)
            if record is None:
                continue
            exporter.add_annotation(
                build_conflict_record_annotation(
                    subject, record, creation_info, next_id()
                )
            )


__all__ = ["attach_metadata_field_conflicts"]
