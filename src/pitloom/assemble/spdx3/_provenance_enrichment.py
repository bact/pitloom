# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Adding an enrichment Annotation to a document.

See also: :func:`pitloom.assemble.spdx3.provenance.build_enrichment_annotation`.
"""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_encoders import display_escaped
from pitloom.assemble.spdx3.provenance import (
    EnrichedFieldEntry,
    build_enrichment_annotation,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter


def emit_enrichment_annotation(
    exporter: Spdx3JsonExporter,
    subject_spdx_id: str,
    changes: list[EnrichedFieldEntry],
    creation_info: spdx3.CreationInfo,
    annotation_spdx_id: str,
) -> None:
    """Add the enrichment Annotation of :func:`build_enrichment_annotation` to
    *exporter*, noting whether its ``changes`` had a display control
    escaped."""
    exporter.add_annotation(
        build_enrichment_annotation(
            subject_spdx_id, changes, creation_info, annotation_spdx_id
        ),
        display_escaped=display_escaped(changes) != changes,
    )
