# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``installed-metadata-unusable/package``: the line of each problem, and none
for a text that is no problem of the closed table.

See also: tests/extract/test_env_left_out.py (when each is said).
"""

from __future__ import annotations

import logging

import pytest

from pitloom.core.internal_error import InternalError
from pitloom.messages._installed_package import PACKAGE_PROBLEMS
from pitloom.messages.metadata import warn_package_left_out

_LOG = logging.getLogger("pitloom.test_installed_package")
_FILE = "acme-1.0.dist-info/METADATA"


@pytest.mark.parametrize("problem", sorted(PACKAGE_PROBLEMS))
def test_each_problem_is_said_with_the_file(
    caplog: pytest.LogCaptureFixture, problem: str
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        warn_package_left_out(_LOG, file=_FILE, problem=problem)
    (record,) = caplog.records
    assert record.levelno == logging.WARNING
    assert record.getMessage().startswith(f"FILE={_FILE}: ")
    assert problem in record.getMessage()


def test_another_text_is_a_programming_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with pytest.raises(InternalError, match="not a package metadata problem: 'x'"):
        warn_package_left_out(_LOG, file=_FILE, problem="x")
    assert not caplog.records
