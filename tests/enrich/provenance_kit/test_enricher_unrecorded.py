# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A confirmed Model Provenance Kit match that is not recorded: one named
by no Hugging Face model id, and one named as the scanned model itself.
Each is said by a coded line, and the runs then leave no outcome saying
they matched nothing.

See also: :mod:`tests.enrich.provenance_kit.test_enricher` (what is
recorded).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import REASON_TOOL_FAILED
from pitloom.enrich.provenance_kit._runner import FAILED_EXIT, RunResult
from tests._kit_enrich import SHOWN, enrich_with, kit_claims, kit_model, said
from tests._kit_enrich import scan_result as scan


@pytest.mark.parametrize(
    "stated",
    ["a|b\n\x1b[31m::error::", "--trust-remote-code", "owner/../name", "o/n e"],
    ids=["control", "option", "dot-dot", "space"],
)
def test_a_match_named_by_no_hub_id_is_not_recorded(
    caplog: pytest.LogCaptureFixture, stated: str
) -> None:
    """The kit's text names a package and a relationship: only a Hub id
    may. One line, which does not repeat the name; and no outcome that
    says the runs matched nothing, since one did."""
    model = kit_model()
    enrich_with(model, scan(model_id=stated))
    assert not kit_claims(model) and not model.weight_matches
    ((level, code, text),) = [line for line in said(caplog) if line[1]]
    assert (level, code) == ("WARNING", "base-model-ambiguous")
    assert "no Hugging Face model id; match not recorded" in text
    assert stated not in text and "\n" not in text
    assert not model.source_outcome


@pytest.mark.parametrize(
    ("name", "shown_name"),
    [("gpt2", "gpt2"), ("GPT2", "GPT2"), (None, "model")],
    ids=["same", "other-case", "file-stem"],
)
def test_a_match_naming_the_model_itself_is_said_and_no_no_match(
    caplog: pytest.LogCaptureFixture, name: str | None, shown_name: str
) -> None:
    """The kit confirms a model of the scanned model's own name (stated by
    its files, or only its file's stem): no claim and no relationship to
    itself, one ``INFO:`` saying what was dropped, and no ``no-match``."""
    caplog.set_level(logging.INFO, logger="pitloom")
    model = kit_model(name=name)
    kit_name = "gpt2" if name else "MODEL"
    enrich_with(model, scan(model_id=kit_name))
    assert not kit_claims(model) and not model.weight_matches
    assert [line for line in said(caplog) if line[1]] == [
        (
            "INFO",
            "base-model-ambiguous",
            f"FILE={SHOWN}: model {shown_name} matches {kit_name} of the kit's "
            "reference set, the name it has itself; match not recorded",
        )
    ]
    assert not model.source_outcome


def test_an_unrecorded_match_beside_a_failed_run_still_records_the_failure() -> None:
    model = kit_model(name="gpt2")
    failed = RunResult("compare", "a/b", failure=FAILED_EXIT)
    enrich_with(model, scan(), failed)
    (found,) = model.source_outcome
    assert (found.outcome, found.reason) == (
        cm.OUTCOME_FAILED,
        REASON_TOOL_FAILED,
    )
    assert not kit_claims(model)
