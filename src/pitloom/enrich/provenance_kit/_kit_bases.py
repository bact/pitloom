# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a run of the Model Provenance Kit is about: those a
model declares, counted and named as its SBOM draws them, and the one a
compare is run with.

See also :mod:`pitloom.enrich.provenance_kit._runner` (the runs) and
:mod:`pitloom.core.base_model_display` (the identity rule).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import statement_hub_id
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import model_bases

if TYPE_CHECKING:
    from pitloom.core.base_model_display import Statement

__all__ = [
    "AT_REVISION",
    "ENDPOINT_NOT_USED",
    "NOT_CACHED",
    "NOT_HUB_ID",
    "ONE_COMPARED",
    "SCAN_UNATTRIBUTED",
    "compared_base",
    "compared_hub_id",
    "declared_bases",
    "declared_statements",
]


#: Why a base model is not compared.
ENDPOINT_NOT_USED: Final = "HF_ENDPOINT is not used ({why})"
NOT_CACHED: Final = (
    "not in the local Hugging Face cache, and a compare does not download "
    "it; download it first (hf download {base}) to compare with it"
)
SCAN_UNATTRIBUTED: Final = (
    "the scan's report is not tied to this file, so a compare would not be"
)
NOT_HUB_ID: Final = "not a Hugging Face model id"
AT_REVISION: Final = (
    "a Hugging Face model at a revision other than main, which the kit "
    "does not compare with"
)
ONE_COMPARED: Final = "the kit compares with one base model, {base}"


def declared_statements(model: AiModelMetadata) -> list[Statement]:
    """The base models *model* declares, in order, each once, as the
    assembler draws them (:func:`~pitloom.core.base_models.model_bases`:
    two spellings of one model are one, two releases two; a blank one
    states none, and one naming the model itself is none of its bases):
    the text (stripped) its package is named by, with the detail its
    source states beside it."""
    bases = model_bases(model, own_name_key(model))
    return [bases.stated[group.lead][1] for group in bases.fold.groups]


def declared_bases(model: AiModelMetadata) -> list[str]:
    """The text of each base model of :func:`declared_statements`."""
    return [text for text, _ in declared_statements(model)]


def compared_hub_id(bases: list[Statement]) -> tuple[int, str] | None:
    """The base model of *bases* (:func:`declared_statements`) a compare is
    run with: the index of the first that names a Hugging Face model
    (:func:`~pitloom.core.base_model_display.statement_hub_id`: an id, or
    a Hub URL of one; a GGUF display name names none) and that model's id;
    ``None`` when none names one."""
    return next(
        (
            (index, hub_id)
            for index, statement in enumerate(bases)
            if (hub_id := statement_hub_id(*statement)) is not None
        ),
        None,
    )


def compared_base(model: AiModelMetadata) -> str:
    """The base model a compare of *model* is run with, as stated: the
    first that names a Hugging Face model (:func:`compared_hub_id`), else
    its first (said not compared); ``""`` when it states none."""
    bases = declared_statements(model)
    found = compared_hub_id(bases)
    if found is not None:
        return bases[found[0]][0]
    return "".join(text for text, _ in bases[:1])
