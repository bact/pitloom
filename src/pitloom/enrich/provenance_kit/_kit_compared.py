# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which declared base model a compare of a model is run with, and each
other: said not compared, and returned as a run not made, one per cause.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller) and
:mod:`pitloom.enrich.provenance_kit._kit_bases` (the base models).
"""

from __future__ import annotations

import logging
from typing import Final

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import statement_hub_id
from pitloom.core.base_model_key import names_hub_revision
from pitloom.core.claim import REASON_ADDRESS_REFUSED
from pitloom.core.claim.outcome_names import REASON_TOOL_NOT_APPLICABLE
from pitloom.enrich.provenance_kit._kit_bases import (
    AT_REVISION,
    ENDPOINT_NOT_USED,
    NOT_HUB_ID,
    ONE_COMPARED,
    compared_hub_id,
    declared_statements,
)
from pitloom.enrich.provenance_kit._kit_result import RunResult
from pitloom.messages.provenance_kit import warn_not_compared

__all__ = ["compare_with"]

log = logging.getLogger(__name__)

#: Why a base model is not compared, as a source outcome's ``Note`` says it:
#: no text of the model's.
NOTE_ENDPOINT: Final = "HF_ENDPOINT is not used"
NOTE_NOT_HUB_ID: Final = f"a declared base model is {NOT_HUB_ID}"
NOTE_AT_REVISION: Final = f"a declared base model is {AT_REVISION}"
NOTE_ONE_COMPARED: Final = (
    "the kit compares with one base model; another declared base model is not compared"
)


def compare_with(
    model: AiModelMetadata, shown: str, endpoint_refusal: str | None
) -> tuple[tuple[str, str] | None, list[RunResult]]:
    """The base model a compare of *model* (named *shown*) is run with
    (:func:`._kit_bases.compared_hub_id`), as stated and by its Hub id;
    ``None`` when none is, as with any *endpoint_refusal* (why
    ``HF_ENDPOINT`` is not used). Each other base model it declares is said
    not compared, once per base model
    (:func:`._kit_bases.declared_statements`), and why; second, the
    compares not run, one per cause."""
    bases = declared_statements(model)
    found = compared_hub_id(bases)
    compared = None if endpoint_refusal is not None else found
    skipped: dict[str, RunResult] = {}
    for index, (base, detail) in enumerate(bases):
        if compared is not None and index == compared[0]:
            continue
        reason = REASON_TOOL_NOT_APPLICABLE
        if statement_hub_id(base, detail) is None:
            revision = detail is None and names_hub_revision(base)
            why = AT_REVISION if revision else NOT_HUB_ID
            note = NOTE_AT_REVISION if revision else NOTE_NOT_HUB_ID
        elif compared is None:  # names an id: the endpoint stops it
            why = ENDPOINT_NOT_USED.format(why=endpoint_refusal)
            note, reason = NOTE_ENDPOINT, REASON_ADDRESS_REFUSED
        else:
            why = ONE_COMPARED.format(base=compared[1])
            note = NOTE_ONE_COMPARED
        warn_not_compared(log, shown, base, why)
        skipped[note] = RunResult("compare", not_run=note, reason=reason)
    stated = None if compared is None else (bases[compared[0]][0], compared[1])
    return stated, list(skipped.values())
