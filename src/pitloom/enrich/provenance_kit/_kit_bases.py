# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a run of the Model Provenance Kit is about: those a
model declares, once each, and the one a compare is run with.

See also :mod:`pitloom.enrich.provenance_kit._runner` (the runs) and
:mod:`pitloom.core.base_model_display` (the identity rule).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import (
    statement_hub_id,
    statement_identity,
    statement_is_own,
)
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import stated_bases

if TYPE_CHECKING:
    from typing import TypeAlias

    from pitloom.core.base_model_display import BaseDetail

    #: A base model as stated: its text and the detail its source states.
    Statement: TypeAlias = tuple[str, BaseDetail | None]

__all__ = ["compared_base", "declared_bases", "declared_statements"]


def declared_statements(model: AiModelMetadata) -> list[Statement]:
    """The base models *model* states, each text stripped, with the detail
    its source states beside it, in order, once per model it names (its
    first spelling, or the first that names a Hub model for a GGUF display
    name, :func:`~pitloom.core.base_model_display.statement_identity`); a
    blank one states none, and one naming the model itself
    (:func:`~pitloom.core.base_model_display.statement_is_own`, the rule
    the assembler draws no link by) is none of its bases."""
    own = own_name_key(model)
    kept: list[tuple[frozenset[str], Statement]] = []
    for stated, detail in stated_bases(model):
        text = stated.strip()
        if not text or statement_is_own(own, text, detail):
            continue
        identity = statement_identity(text, detail)
        index = next((i for i, (k, _) in enumerate(kept) if k & identity), None)
        if index is None:
            kept.append((identity, (text, detail)))
        elif statement_hub_id(*kept[index][1]) is None and statement_hub_id(
            text, detail
        ):
            # The id a display name is written from is the one compared.
            kept[index] = (kept[index][0] | identity, (text, detail))
        else:
            kept[index] = (kept[index][0] | identity, kept[index][1])
    return [statement for _, statement in kept]


def declared_bases(model: AiModelMetadata) -> list[str]:
    """The text of each base model of :func:`declared_statements`."""
    return [text for text, _ in declared_statements(model)]


def compared_base(model: AiModelMetadata) -> str:
    """The base model a compare of *model* is run with, as stated: the
    first that names a Hugging Face model
    (:func:`~pitloom.core.base_model_display.statement_hub_id`: an id,
    or a Hub URL of one; a GGUF display name names none), else its first
    (said not compared); ``""`` when it states none."""
    bases = declared_statements(model)
    return next(
        (text for text, detail in bases if statement_hub_id(text, detail)),
        "".join(text for text, _ in bases[:1]),
    )
