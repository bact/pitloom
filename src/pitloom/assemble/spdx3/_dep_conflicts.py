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

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._conflict_written import record_to_write
from pitloom.assemble.spdx3._dep_version_record import VERSION_FIELD
from pitloom.assemble.spdx3.provenance import (
    build_conflict_record_annotation,
)
from pitloom.core.annotation_id import annotation_id
from pitloom.core.claim import CONFLICT_KIND
from pitloom.core.field_conflict import FieldConflict, record_of
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

__all__ = ["attach_dependency_conflicts"]


def attach_dependency_conflicts(
    package: spdx3.software_Package,
    conflicts: Iterable[FieldConflict | None],
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
) -> None:
    """Add to *exporter* an Annotation on *package* for each of *conflicts*
    that is not ``None``, in their order: of its version, or of the versions
    a lock gives one package.
    One with no whole record to write (a library caller's) is left out, with a
    ``WARNING:``
    (:func:`~pitloom.assemble.spdx3._conflict_written.record_to_write`).
    *doc* is the creation info, document name and uuid."""
    creation_info, doc_name, doc_uuid = doc
    subject = require_spdx_id(package)
    for conflict in conflicts:
        if conflict is None:
            continue
        held = record_of(conflict)
        # Only a package's version has a conflict with no record.
        field = VERSION_FIELD if held is None else held.field
        record = record_to_write(conflict, field, str(package.name))
        if record is None:
            continue
        spdx_id = annotation_id(CONFLICT_KIND, doc_name, doc_uuid)
        exporter.add_annotation(
            build_conflict_record_annotation(subject, record, creation_info, spdx_id)
        )
