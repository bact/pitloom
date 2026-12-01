# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The refusal of a kit report said as a warning is for an error the report
reader raised only: any other is a programming error, nothing logged.

See also: :mod:`tests.enrich.provenance_kit.test_report` (the reader).
"""

from __future__ import annotations

import logging

import pytest

from pitloom.core.internal_error import InternalError
from pitloom.enrich.provenance_kit import read_report
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import CodedValueError
from pitloom.messages.provenance_kit import warn_report_refused
from pitloom.messages.targets import PROJECT_NOT_FOUND, PROJECT_NOT_FOUND_LINE

_LOG = logging.getLogger("pitloom.test_scan_say")


def test_a_refused_report_is_said_once_with_its_code(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with pytest.raises(ValueError) as caught:
        read_report(b"{}", "bad.json")
    with caplog.at_level(logging.WARNING):
        warn_report_refused(_LOG, caught.value)
    (record,) = caplog.records
    assert record.levelno == logging.WARNING
    assert getattr(record, CODE_ATTR) == "provenance-report-malformed"
    assert "FILE=bad.json" in record.getMessage()


@pytest.mark.parametrize(
    "exc",
    [
        CodedValueError(PROJECT_NOT_FOUND, line=PROJECT_NOT_FOUND_LINE, path="p"),
        RuntimeError("not coded"),
    ],
    ids=["coded-without-a-twin", "uncoded"],
)
def test_an_error_the_reader_did_not_raise_is_a_programming_error(
    exc: BaseException, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG), pytest.raises(InternalError) as caught:
        warn_report_refused(_LOG, exc)
    assert type(exc).__name__ in str(caught.value)
    assert "refused kit report" in str(caught.value)
    assert caught.value.__cause__ is exc
    assert not caplog.records
