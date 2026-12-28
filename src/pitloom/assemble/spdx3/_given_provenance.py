# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance a document is built from, checked before anything is built:
every entry is a claim, so that no writer meets another. Pitloom's readers
make no other, so one that is text is a library caller's, also in a field no
element gets.

See also: :mod:`pitloom.core.invalid_claim` (the error).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import ClaimText
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.invalid_claim import given_claims, refuse_text
from pitloom.core.project import ProjectMetadata

__all__ = ["with_claims", "with_model_claims"]


def _typed(provenance: dict[str, str], file: str = "") -> dict[str, str]:
    """*provenance* (of what *file* describes) with each claim a library
    caller gives as its string (:func:`~pitloom.core.claim.claim_text`) as an
    entry that keeps it, as a reader's does; without the blank entries, which
    are none."""
    refuse_text(provenance, file)
    return {
        field: ClaimEntry.of(given_claims(entry, field))
        if isinstance(entry, ClaimText) and not isinstance(entry, ClaimEntry)
        else entry
        for field, entry in provenance.items()
        if entry
    }


def with_claims(project: ProjectMetadata) -> ProjectMetadata:
    """A copy of *project* whose provenance is of claims.

    Raises:
        pitloom.messages.CodedValueError: An entry is text, or a claim string
            that does not read whole (``claim-invalid/entry``).
    """
    return dataclasses.replace(project, provenance=_typed(project.provenance))


def with_model_claims(models: Iterable[AiModelMetadata]) -> list[AiModelMetadata]:
    """Copies of *models* whose provenance, and that of each dataset one
    names, is of claims.

    Raises:
        pitloom.messages.CodedValueError: As :func:`with_claims`.
    """
    return [
        dataclasses.replace(
            model,
            provenance=_typed(model.provenance, model.shown_source),
            datasets=[
                dataclasses.replace(
                    held,
                    metadata=dataclasses.replace(
                        held.metadata, provenance=_typed(held.metadata.provenance)
                    ),
                )
                for held in model.datasets
            ],
        )
        for model in models
    ]
