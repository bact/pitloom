# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Model Provenance Kit report says of one candidate: when the
weights confirm it, and whether the model it names is a declared base
model (never a guess: a short name another owner may hold is undecided).

See also: :mod:`tests.enrich.provenance_kit.test_report` (the reader).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.core.kit_report import KitCandidate, reference_verdict

_FAMILY = "openaicommunity--gpt"


def _candidate(
    model_id: str = "gpt2",
    family_id: str | None = _FAMILY,
    *,
    verification: str | None = "weights_agree",
    decision: str | None = "Confirmed Match",
    mfi_match: str | None = "exact",
) -> KitCandidate:
    return KitCandidate(
        model_id,
        {},
        family_id=family_id,
        mfi_match=mfi_match,
        verification=verification,
        decision=decision,
    )


@pytest.mark.parametrize(
    ("verification", "decision", "confirmed", "not_matched"),
    [
        ("weights_agree", "Confirmed Match", True, False),
        ("weights_only", "Confirmed Match", False, False),  # only the verification
        ("weights_agree", "High-Confidence Match", False, False),  # only the decision
        ("unverified", "Metadata Match (unverified)", False, False),
        ("weights_agree", "Not Matched", False, True),
        ("weights_agree", "confirmed match", False, False),  # exactly, or not
        (None, None, False, False),
    ],
)
def test_confirmed_needs_both(
    verification: str | None, decision: str | None, confirmed: bool, not_matched: bool
) -> None:
    candidate = _candidate(verification=verification, decision=decision)
    assert (candidate.confirmed, candidate.not_matched) == (confirmed, not_matched)


@pytest.mark.parametrize(
    ("mfi_match", "same"),
    [("exact", True), ("soft_match", False), ("Exact", False), (None, False)],
)
def test_the_same_architecture_is_an_exact_fingerprint(
    mfi_match: str | None, same: bool
) -> None:
    assert _candidate(mfi_match=mfi_match).same_architecture is same


@pytest.mark.parametrize(
    ("model_id", "family_id", "declared", "verdict"),
    [
        ("distilbert/distilgpt2", None, "DistilBERT/DistilGPT2", "same"),
        ("distilbert/distilgpt2", None, "openai-community/gpt2", "different"),
        ("gpt2", _FAMILY, "openai-community/gpt2", "same"),
        ("GPT2", _FAMILY, "OpenAI-Community/gpt2", "same"),
        (" gpt2 ", _FAMILY, "gpt2", "same"),  # no owner declared
        ("gpt2", _FAMILY, "someone/gpt2", "undecided"),  # another owner's family
        ("gpt2", None, "openai-community/gpt2", "undecided"),  # no family id
        ("gpt2", "gpt", "openai-community/gpt2", "undecided"),  # no namespace
        ("gpt2", _FAMILY, "distilbert/distilgpt2", "different"),
        ("hf/hub/models--a--b/snapshots/c", None, "a/b", "undecided"),  # a path
        ("gpt2", _FAMILY, "https://huggingface.co/openai-community/gpt2", "undecided"),
        ("--trust-remote-code", None, "a/b", "undecided"),
    ],
)
def test_reference_verdict(
    model_id: str, family_id: str | None, declared: str, verdict: str
) -> None:
    assert reference_verdict(_candidate(model_id, family_id), declared) == verdict
