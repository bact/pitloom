# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflicts of a model's base models, for the tests of the producers.

See also: :mod:`pitloom.core.base_model_conflict`.
"""

from __future__ import annotations

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_conflict import base_model_conflicts
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import BASE_MODEL_FIELD
from pitloom.core.field_conflict import ConflictCandidate

__all__ = ["base_candidates"]


def base_candidates(model: AiModelMetadata) -> list[ConflictCandidate]:
    """The ``conflict/1`` candidates of the base models of *model*; none when
    it holds no conflict of them."""
    found = base_model_conflicts(model, own_name_key(model))
    return [c for one in found if one.field == BASE_MODEL_FIELD for c in one.written]
