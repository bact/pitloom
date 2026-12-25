# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The kind, the outcome and the reason of a source outcome are open in
its generated schema: a word registered later is accepted by the schema
and refused by Pitloom's own check, a misspelt one is refused by both.

See also: ``scripts/claim_schemas/outcome.py`` (the schema) and
``tests/scripts/test_claim_schemas_later_words.py`` (the other records).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import itertools
import re
from typing import Final

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import OUTCOME_UNAVAILABLE, OUTCOME_USED
from tests.scripts import _claim_schemas as cs

pytestmark = pytest.mark.platform  # it loads a script by its path

_OUTCOME: Final = (
    "Source: a | Kind: card | Outcome: refused | Reason: lfs-pointer"
    " | Reason-Class: reference"
)
_REASONS: Final = (*cm.VOCABULARIES["reason"], *cm.NO_CONCLUSION_REASONS)


def test_a_later_word_may_start_with_a_known_one() -> None:
    assert not cs.meets(cs.OUTCOME, _OUTCOME.replace("lfs-pointer", "no-match"))
    start = "Source: a | Kind: card-file | Outcome: "
    for note in ("", " | Note: n"):
        for outcome in cm.OUTCOMES:
            assert cs.meets(cs.OUTCOME, f"{start}{outcome}-later{note}")
            if outcome in (OUTCOME_USED, OUTCOME_UNAVAILABLE):
                continue
            for reason in _REASONS:
                text = f"{start}{outcome} | Reason: {reason}-found{note}"
                assert cs.meets(cs.OUTCOME, text), text


def test_an_outcome_string_accepts_a_later_word_and_refuses_a_misspelt_one() -> None:
    words = ("card", "refused", "lfs-pointer")
    assert cs.meets(cs.OUTCOME, _OUTCOME) and not cm.outcome_text_problems(_OUTCOME)
    for size in (1, 2, 3):
        for replaced in itertools.combinations(words, size):
            text = _OUTCOME
            for word in replaced:
                text = text.replace(word, cs.LATER)
            assert cs.meets(cs.OUTCOME, text) and cs.meets(
                cs.OUTCOME, f"{text} | Note: n"
            )
            assert cm.outcome_text_problems(text), text
    for word, wrong in itertools.product(words, cs.MISSPELT):
        text = _OUTCOME.replace(word, wrong)
        assert not cs.meets(cs.OUTCOME, text) and cm.outcome_text_problems(text), text
    # A final line feed has a pattern of its own, for Python's ``$``.
    patterns = [found["pattern"] for found in cs.schema(cs.OUTCOME)["not"]["anyOf"]]
    assert not any(re.search(pattern, _OUTCOME) for pattern in patterns)
    assert any(re.search(pattern, _OUTCOME + "\n") for pattern in patterns)
    assert cs.meets(cs.OUTCOME, "Source: a | Kind: card | Outcome: word-of-later")
    assert not cs.meets(
        cs.OUTCOME, "Source: a | Kind: card | Outcome: used | Reason: x"
    )
