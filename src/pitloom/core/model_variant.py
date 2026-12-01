# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Model files Pitloom reads that are serialisations of one model, each its
own entry: which entry is the primary of the set and which are its variants,
and why they are one model (:class:`VariantSet`).

The record is what the scan decided, as precise as the scan knows it: each
file by its distribution path and its stable physical path (the scan's key,
never embedded in an SBOM: an ``--allow-build`` file's physical path is
absolute) and the format its header confirmed. Nothing is measured about the
set itself: it is inferred from where the files lie and what the folder's
``config.json`` is. Assembly decides how a format says it
(:mod:`pitloom.assemble.spdx3._ai_variants`).

See also: :attr:`pitloom.core.ai_metadata.AiModelMetadata.variant_set`,
:mod:`pitloom.extract._model_variants` (the rule) and
:mod:`pitloom.core.model_companion` (files of a model that are no entry).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

__all__ = ["VARIANTS_GROUPED_BY", "VariantFile", "VariantSet"]

#: Why read model files are serialisations of one model, the one rule
#: (:func:`pitloom.extract._model_variants.variant_sets`).
VARIANTS_GROUPED_BY: Final = (
    "same directory, whose config.json is a Hugging Face model config, "
    "each format met once there, and file names alike (one stem, or both "
    "Hugging Face conventional weight file names)"
)


@dataclass(frozen=True)
class VariantFile:
    """A model file of a :class:`VariantSet`.

    Attributes:
        distribution_path: Its path in the distribution (POSIX).
        physical_path: Its stable physical path, the scan's tie-break.
        model_format: The format its header confirmed (an
            :class:`~pitloom.core.ai_metadata.AiModelFormat` value).
    """

    distribution_path: str
    physical_path: str
    model_format: str


@dataclass(frozen=True)
class VariantSet:
    """Read model files that are serialisations of one model.

    Attributes:
        primary: The set's primary, by the one primary order
            (:func:`pitloom.extract._model_grouping.primary_rank`, then
            path).
        variants: Every other file of the set, in path order; never empty.
        grouped_by: Why they are one model: :data:`VARIANTS_GROUPED_BY`.
    """

    primary: VariantFile
    variants: tuple[VariantFile, ...]
    grouped_by: str = VARIANTS_GROUPED_BY

    def is_primary(
        self, distribution_path: str | None, physical_path: str | None
    ) -> bool:
        """Whether the file at *distribution_path* and *physical_path* is
        :attr:`primary`."""
        return (distribution_path, physical_path) == (
            self.primary.distribution_path,
            self.primary.physical_path,
        )
