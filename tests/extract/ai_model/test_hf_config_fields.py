# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hugging Face config file whose top level is no JSON object
(:func:`pitloom.extract.ai_model.hf_config.config_fields`): left out with one
``DEBUG`` line, never read as absent, and never taking a sibling file down.

See also: tests/extract/test_hf_sidecar.py (the same files beside a model).
"""

from __future__ import annotations

import logging
from typing import Any

import pytest

from pitloom.extract.ai_model.hf_config import (
    CONFIG_FILE,
    GENERATION_CONFIG_FILE,
    TOKENIZER_CONFIG_FILE,
    config_fields,
)

pytestmark = pytest.mark.platform

_FILES = (CONFIG_FILE, GENERATION_CONFIG_FILE, TOKENIZER_CONFIG_FILE)
_GOOD: tuple[object, object, object] = (
    {"model_type": "gpt2", "vocab_size": 7},
    {"temperature": 0.5},
    {"tokenizer_class": "T"},
)


@pytest.mark.parametrize("slot", range(3), ids=[f.split(".")[0] for f in _FILES])
@pytest.mark.parametrize(
    "bad",
    [[1, 2], [], "text", 5, 0, False],
    ids=["list", "empty-list", "str", "int", "zero", "false"],
)
def test_a_top_level_that_is_no_object_is_left_out_and_said_once(
    caplog: pytest.LogCaptureFixture, slot: int, bad: Any
) -> None:
    given = list(_GOOD)
    given[slot] = bad
    with caplog.at_level(logging.DEBUG, logger="pitloom.extract.ai_model.hf_config"):
        fields = config_fields(*given)
    said = [r.getMessage() for r in caplog.records if "top level" in r.getMessage()]
    assert said == [f"{_FILES[slot]} (top level) is not an object; ignored"]
    whole = config_fields(*_GOOD)
    assert whole.type_of_model is not None  # not vacuous: the good files state
    # The other two files are read as before; this one gives nothing.
    assert fields != whole
    assert (fields.type_of_model is None) == (slot == 0)
    assert (not fields.extra_data) == (slot == 2)
    left_out = {0: "vocab_size", 1: "generation.temperature"}.get(slot)
    assert set(fields.hyperparameters) == set(whole.hyperparameters) - {left_out}


@pytest.mark.parametrize("absent", [None, {}], ids=["absent", "empty-object"])
def test_an_absent_or_empty_file_says_nothing(
    caplog: pytest.LogCaptureFixture, absent: object
) -> None:
    with caplog.at_level(logging.DEBUG, logger="pitloom.extract.ai_model.hf_config"):
        fields = config_fields(absent, absent, absent)
    assert (fields.type_of_model, fields.architecture) == (None, None)
    assert fields.hyperparameters == {} and fields.extra_data == {}
    assert not caplog.records
