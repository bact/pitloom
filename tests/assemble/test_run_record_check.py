# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The public module of the run record's rules names what the code
module defines, and nothing of its own."""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import importlib

from pitloom.assemble.spdx3 import run_record_check


def test_each_name_is_the_code_modules_own() -> None:
    code = importlib.import_module("pitloom.assemble.spdx3._run_record_check")
    assert list(run_record_check.__all__) == sorted(run_record_check.__all__)
    assert run_record_check.__all__ == code.__all__
    for name in run_record_check.__all__:
        assert getattr(run_record_check, name) is getattr(code, name), name
