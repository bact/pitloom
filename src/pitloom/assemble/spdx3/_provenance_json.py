# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one ``application/json`` Annotation shape.

See also: :mod:`pitloom.assemble.spdx3.provenance` for the annotations
built on it (it re-exports :func:`build_json_annotation`).
"""

from __future__ import annotations

from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.canonical_json import canonical_json

__all__ = ["build_json_annotation"]


def build_json_annotation(
    subject_spdx_id: str,
    statement_obj: dict[str, Any],
    creation_info: spdx3.CreationInfo,
    annotation_spdx_id: str,
) -> spdx3.Annotation:
    """An ``application/json`` Annotation of *subject_spdx_id*, with the
    given id, whose statement is *statement_obj* as canonical JSON: the one
    shape every JSON annotation of Pitloom's has."""
    return spdx3.Annotation(
        spdxId=annotation_spdx_id,
        creationInfo=creation_info,
        annotationType=spdx3.AnnotationType.other,
        contentType="application/json",
        subject=subject_spdx_id,
        statement=canonical_json(statement_obj),
    )
