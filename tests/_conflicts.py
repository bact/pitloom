# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflicts of a model's base models, for the tests of the producers.

See also: :mod:`tests._base_model_steps` (the records made of them).
"""

from __future__ import annotations

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.field_conflict import ConflictCandidate, candidate_role

__all__ = ["base_candidates"]


def base_candidates(model: AiModelMetadata) -> list[ConflictCandidate]:
    """The statements held for the conflict of the base models of *model*,
    each once: its text, the role of its claim and the claim; none when it
    holds no conflict of them."""
    found: list[ConflictCandidate] = []
    for one in model.base_model_conflicts:
        role = candidate_role(one.claim.asserter)
        source = cm.claim_string(one.claim)
        stated = ConflictCandidate(value=one.text, role=role, source=source)
        if stated not in found:
            found.append(stated)
    return found
