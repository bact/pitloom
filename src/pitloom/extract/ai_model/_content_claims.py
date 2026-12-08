# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of the content facts a model reader derives: a parameter
count (a sum of tensor elements, or one weight per feature), an array's
length and an archive's member count. Each facet is spelt here once;
:func:`~pitloom.core.legacy_entry.record_claim` writes the claim as its
provenance entry, in the claim form.

See also: :mod:`pitloom.core.legacy_entry` and
:mod:`pitloom.extract.ai_model.parameter_count`.
"""

from __future__ import annotations

from pitloom.core import claim as cm
from pitloom.core.model_parameters import PARAMETER_COUNT_PROVENANCE_KEY

__all__ = [
    "ARCHIVE_FIELD",
    "archive_member_count_claim",
    "array_length_claim",
    "content_source",
    "feature_count_claim",
    "tensor_sum_claim",
]

#: The ``Field`` text of the archive's listing (``archive_contents``), an
#: entry of today's form; the member count's claim has no location.
ARCHIVE_FIELD = "ZIP archive structure"


def content_source(label: str, location: str | None = None) -> cm.SourceRef:
    """The file named *label* (as read), and where in it a value was read."""
    return cm.SourceRef(label=label, kind=cm.KIND_ARTIFACT_CONTENT, location=location)


def _measured(field: str, source: cm.SourceRef, technique: str) -> cm.Claim:
    """A claim Pitloom measured: ``sbom-tool``, ``derived``, ``measured``."""
    return cm.Claim(
        field=field,
        source=source,
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=technique,
        basis=cm.MEASURED,
    )


def tensor_sum_claim(source: cm.SourceRef) -> cm.Claim:
    """The parameter count as the sum of the elements of the tensor shapes
    read at *source*."""
    return _measured(
        PARAMETER_COUNT_PROVENANCE_KEY, source, cm.TECHNIQUE_TENSOR_ELEMENT_SUM
    )


def feature_count_claim(source: cm.SourceRef) -> cm.Claim:
    """The parameter count as one weight per feature listed at *source*."""
    return _measured(PARAMETER_COUNT_PROVENANCE_KEY, source, cm.TECHNIQUE_ELEMENT_COUNT)


def array_length_claim(
    length_key: str, source: cm.SourceRef, *, declared: bool
) -> cm.Claim:
    """The length of the array at *source* as the property *length_key*:
    counted when the read reached the array's end, else (*declared*) the
    length its header states."""
    field = f"properties.{length_key}"
    if declared:
        return cm.Claim(
            field=field,
            source=source,
            asserter=cm.ORIGINATOR,
            technique=cm.TECHNIQUE_STATED_LENGTH,
            basis=cm.DECLARED,
        )
    return _measured(field, source, cm.TECHNIQUE_ELEMENT_COUNT)


def archive_member_count_claim(label: str) -> cm.Claim:
    """The count of the members of the archive *label*: no location (what
    was counted is told by the field)."""
    return _measured(
        "properties.archive_member_count",
        content_source(label),
        cm.TECHNIQUE_ELEMENT_COUNT,
    )
