# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict Annotations of a project's dependencies: a dependency's
version, on its package, and each package the project's lock pins at several
versions, on the main package. ``conflict/2``, in every provenance format
and at every detail level (ruled 2026-12-09, step 8 Q10).

See also: :mod:`pitloom.assemble.spdx3._dep_version_record` and
:mod:`pitloom.core.locked_conflict` (the records),
:mod:`pitloom.assemble.spdx3._document_conflicts` (the project's metadata),
:mod:`pitloom.assemble.spdx3._license_record` (a licence) and
:mod:`pitloom.assemble.spdx3._conflict_written`.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._conflict_written import written_record
from pitloom.assemble.spdx3.provenance import (
    CONFLICT_ID_PREFIX,
    build_conflict_annotation,
    build_conflict_record_annotation,
)
from pitloom.core.field_conflict import FieldConflict, conflict_candidates, record_of
from pitloom.core.models import generate_spdx_id
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

__all__ = ["attach_dependency_conflicts"]

#: What ``conflict/1`` calls the field of a dependency's version.
_CONFLICT_1_VERSION: Final = "dependency_version"


def attach_dependency_conflicts(
    package: spdx3.software_Package,
    conflicts: Iterable[FieldConflict | None],
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
) -> None:
    """Add to *exporter* an Annotation on *package* for each of *conflicts*
    that is not ``None``, in their order. A dependency's version with no
    typed record is written as ``conflict/1``, so it is not lost. *doc* is
    the creation info, document name and uuid."""
    creation_info, doc_name, doc_uuid = doc
    subject = require_spdx_id(package)
    for conflict in conflicts:
        if conflict is None:
            continue
        annotation_id = generate_spdx_id(
            CONFLICT_ID_PREFIX, doc_name=doc_name, doc_uuid=doc_uuid
        )
        held = record_of(conflict)
        record = None if held is None else written_record(conflict, held.field)
        if record is not None:
            annotation = build_conflict_record_annotation(
                subject, record, creation_info, annotation_id
            )
        else:
            annotation = build_conflict_annotation(
                subject_spdx_id=subject,
                field=_CONFLICT_1_VERSION,
                candidates=conflict_candidates([conflict]),
                creation_info=creation_info,
                annotation_spdx_id=annotation_id,
            )
        exporter.add_annotation(annotation)
