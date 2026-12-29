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
from pitloom.core.document import DocumentModel
from pitloom.core.invalid_claim import given_claims, is_no_entry, refuse_text

__all__ = ["with_claims", "with_model_claims"]


def _named(field: str, of: str) -> str:
    """How an error names the entry *field*, of the dataset *of* (``""``: of
    no dataset)."""
    return " ".join(("dataset", f"{of}:", field)) if of else field


def _checked(
    provenance: dict[str, str], file: str = "", of: str = ""
) -> dict[str, str]:
    """*provenance* (of what *file* describes, or of the dataset named *of* it
    names) without the blank entries, which are none, each other one read
    whole as claims. A claim string stays
    the string it is: written again from what it reads as, a character it
    holds escaped would be escaped twice."""
    refuse_text({_named(key, of): one for key, one in provenance.items()}, file)
    for field, entry in provenance.items():
        if isinstance(entry, ClaimText):
            given_claims(entry, _named(field, of), file)
    return {
        field: entry for field, entry in provenance.items() if not is_no_entry(entry)
    }


def with_claims(doc: DocumentModel) -> DocumentModel:
    """A copy of *doc* whose provenance, that of its project and of each
    model, is of claims.

    Raises:
        pitloom.messages.CodedValueError: An entry is text, or a claim string
            that does not read whole (``claim-invalid/entry``).
    """
    provenance = _checked(doc.project.provenance)
    return dataclasses.replace(
        doc,
        project=dataclasses.replace(doc.project, provenance=provenance),
        ai_models=with_model_claims(doc.ai_models),
    )


def with_model_claims(models: Iterable[AiModelMetadata]) -> list[AiModelMetadata]:
    """Copies of *models* whose provenance, and that of each dataset one
    names, is of claims.

    Raises:
        pitloom.messages.CodedValueError: As :func:`with_claims`.
    """
    return [
        dataclasses.replace(
            model,
            provenance=_checked(model.provenance, model.shown_source),
            datasets=[
                dataclasses.replace(
                    held,
                    metadata=dataclasses.replace(
                        held.metadata,
                        provenance=_checked(
                            held.metadata.provenance,
                            model.shown_source,
                            held.metadata.name or "-",
                        ),
                    ),
                )
                for held in model.datasets
            ],
        )
        for model in models
    ]
