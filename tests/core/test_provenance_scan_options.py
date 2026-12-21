# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The options of a Model Provenance Kit scan, and the library argument
that asks for one: checked as they are made, a wrong one refused with
``option-invalid``.

See also: :mod:`tests.enrich.provenance_kit.test_runner` (the runs).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.provenance_scan_options import (
    DEFAULT_SCAN_TIMEOUT_SECONDS,
    MAX_SCAN_TIMEOUT_SECONDS,
    ProvenanceScanOptions,
    provenance_scan_argument,
)
from pitloom.messages import code_of

# A command is a path: its checks run on every operating system.
pytestmark = pytest.mark.platform


@pytest.mark.parametrize(
    ("value", "error"),
    [
        ("yes", TypeError),
        (1, TypeError),
        (ProvenanceScanOptions, TypeError),
    ],
    ids=["string", "int", "class"],
)
def test_the_library_argument_takes_a_bool_or_the_options(
    value: object, error: type[Exception]
) -> None:
    with pytest.raises(error) as caught:
        provenance_scan_argument(value)
    assert code_of(caught.value) == "option-invalid"
    assert provenance_scan_argument(False) is None
    assert provenance_scan_argument(True) == ProvenanceScanOptions()


@pytest.mark.parametrize(
    ("fields", "error"),
    [
        ({"command": ""}, ValueError),
        ({"command": 3}, TypeError),
        ({"timeout": 0}, ValueError),
        ({"timeout": 604_801}, ValueError),
        ({"timeout": True}, TypeError),
        ({"timeout": 1.5}, TypeError),
    ],
    ids=["empty-command", "int-command", "zero", "over-7-days", "bool", "float"],
)
def test_the_options_are_checked(fields: dict[str, object], error: type) -> None:
    with pytest.raises(error) as caught:
        ProvenanceScanOptions(**fields)  # type: ignore[arg-type]
    assert code_of(caught.value) == "option-invalid"


def test_the_defaults_and_the_bounds() -> None:
    options = ProvenanceScanOptions()
    assert (options.command, options.timeout) == (None, None)
    assert options.seconds == DEFAULT_SCAN_TIMEOUT_SECONDS == 600
    bound = ProvenanceScanOptions(command=Path("kit"), timeout=MAX_SCAN_TIMEOUT_SECONDS)
    assert bound.seconds == MAX_SCAN_TIMEOUT_SECONDS == 7 * 24 * 3600
    assert ProvenanceScanOptions(timeout=1).seconds == 1
    assert provenance_scan_argument(bound) is bound
    assert provenance_scan_argument(None) is None
