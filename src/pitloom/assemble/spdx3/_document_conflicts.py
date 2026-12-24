# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Write the conflicts of :attr:`ProjectMetadata.field_conflicts` as
Annotations on the main project package: ``conflict/2``, with the value
kept and the rule that kept it; a dependency's licence as ``conflict/1``
(:func:`attach_field_conflicts`).

See also: :mod:`pitloom.assemble.spdx3._conflict_written` (the record as
written), :mod:`pitloom.extract._license_root_conflict` (two licences of the
metadata) and :mod:`pitloom.assemble.spdx3._license_conclusion` (a licence of
the metadata against a file's or a caller's, a record of its own,
``conflict/1``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._conflict_written import written_record
from pitloom.assemble.spdx3._main_package_provenance import SBOM_FIELD_NAMES
from pitloom.assemble.spdx3.provenance import (
    CONFLICT_ID_PREFIX,
    build_conflict_annotation,
    build_conflict_record_annotation,
)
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
    """Add to *exporter* an Annotation on *main_package* for each conflict
    of *metadata*'s ``field_conflicts``: one ``conflict/2`` record for each
    value kept (the two author options are two selections, so two records),
    under the field's name in the SBOM. In every provenance format and at
    every detail level (ruled 2026-12-09, step 8 Q10).

    A conflict with no typed record to write (a full licence text in a
    ``license`` option or a ``License`` header against a classifier; a library
    caller's own) is written as ``conflict/1``, the ones of a field in one
    record, so none is lost. The text of a ``[project]`` table is typed.

    The order is that of the dict, then of the conflicts held, each fixed
    by its producer
    (:func:`pitloom.extract.project._installed_reconcile.reconcile_installed_metadata`,
    :func:`pitloom.extract.project._setuptools_conflicts.record_setuptools_conflicts`),
    never a ``set``'s."""
    subject = require_spdx_id(main_package)

    def next_id() -> str:
        return generate_spdx_id(
            CONFLICT_ID_PREFIX, doc_name=metadata.name, doc_uuid=doc_uuid
        )

    for name, conflicts in metadata.field_conflicts.items():
        untyped: list[FieldConflict] = []
        for conflict in conflicts:
            record = written_record(conflict, SBOM_FIELD_NAMES.get(name, name))
            if record is None:
                untyped.append(conflict)
                continue
            exporter.add_annotation(
                build_conflict_record_annotation(
                    subject, record, creation_info, next_id()
                )
            )
        if untyped:
            exporter.add_annotation(
                build_conflict_annotation(
                    subject_spdx_id=subject,
                    field=name,
                    candidates=conflict_candidates(untyped),
                    creation_info=creation_info,
                    annotation_spdx_id=next_id(),
                )
            )


def attach_field_conflicts(
    field_conflicts: Mapping[str, Iterable[FieldConflict]],
    package: spdx3.software_Package,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
) -> None:
    """Emit one ``conflict/1`` Annotation on *package*, a dependency, for each
    field of *field_conflicts*, in their order. *doc* is the creation info,
    document name and uuid."""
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
