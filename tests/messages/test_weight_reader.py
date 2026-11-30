# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``weight-reader-missing`` entry: its closed facts, its line read back
as its entry, a hostile file name kept on one line, and the code equal to
the evidence reason of the fact it leaves out.

See also: tests/extract/ai_model/test_coreml.py (the reader that says it).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging

import pytest

from pitloom.core.evidence import REASON_CODES, WEIGHT_READER_MISSING
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import emit, trusted_message
from pitloom.messages.model_formats import (
    WEIGHT_READER_MISSING as MESSAGE,
)
from pitloom.messages.model_formats import WEIGHT_READER_MISSING_LINE
from tests._message_drift import TEST_LOGGER_PREFIX

_LOG = logging.getLogger(f"{TEST_LOGGER_PREFIX}weight_reader")


def test_the_entry_and_the_evidence_reason_share_the_code() -> None:
    assert MESSAGE.code == WEIGHT_READER_MISSING == "weight-reader-missing"
    assert WEIGHT_READER_MISSING in REASON_CODES
    assert (MESSAGE.condition, MESSAGE.effect, MESSAGE.actor) == (
        "missing",
        "none",
        "none",
    )
    assert MESSAGE.since == "0.26.0" and MESSAGE.levels == {"INFO"}


def test_the_line_reads_back_as_its_entry() -> None:
    line = (
        "INFO: FORMAT=coreml FILE=m/a.mlmodel: no reader for the weights of this "
        "model type; parameter count not measured [weight-reader-missing]"
    )
    assert trusted_message(line) is MESSAGE


@pytest.mark.parametrize(
    "line",
    [
        "WARNING: FORMAT=coreml FILE=a.mlmodel: no reader for the weights of this "
        "model type; parameter count not measured [weight-reader-missing]",
        "INFO: FORMAT=coreml FILE=a.mlmodel: no reader for the weights of this "
        "model type; parameter count not measured [reader-missing]",
    ],
    ids=["other-level", "other-code"],
)
def test_another_level_or_code_is_not_the_entry(line: str) -> None:
    assert trusted_message(line) is not MESSAGE


def test_a_hostile_file_name_stays_on_one_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger=_LOG.name):
        emit(
            _LOG,
            MESSAGE,
            logging.INFO,
            line=WEIGHT_READER_MISSING_LINE,
            format="coreml",
            file="x\n::error::\x1b.mlmodel",
        )
    (record,) = caplog.records
    assert "\n" not in record.getMessage() and "\x1b" not in record.getMessage()
    assert getattr(record, CODE_ATTR) == "weight-reader-missing"
