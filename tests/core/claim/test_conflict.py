# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The public module of the conflict statement names what the code
modules of the record define, and nothing of its own."""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import importlib

from pitloom.core.claim import conflict


def test_each_name_is_the_code_modules_own() -> None:
    code = importlib.import_module("pitloom.core.claim._conflict_json")
    assert list(conflict.__all__) == sorted(conflict.__all__)
    checks = importlib.import_module("pitloom.core.claim._check_conflict")
    assert len(conflict.__all__) == 9
    for name in conflict.__all__:
        home = checks if name == "LIST_FIELDS" else code
        assert getattr(conflict, name) is getattr(home, name), name
    keys = conflict.CONFLICT_STATEMENT_KEYS
    assert {"schema", "candidate"} <= set(keys)
    assert {"status", "eligibility_rule"} <= set(conflict.CANDIDATE_OWN_KEYS)
