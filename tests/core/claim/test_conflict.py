# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The public module of the conflict statement names what the code
module of the statement defines, and nothing of its own."""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import importlib

from pitloom.core.claim import conflict


def test_each_name_is_the_code_modules_own() -> None:
    code = importlib.import_module("pitloom.core.claim._conflict_json")
    assert list(conflict.__all__) == sorted(conflict.__all__)
    assert len(conflict.__all__) == 7
    for name in conflict.__all__:
        assert getattr(conflict, name) is getattr(code, name), name
    keys = conflict.CONFLICT_STATEMENT_KEYS
    assert {"schema", "candidate"} <= set(keys)
    assert not set(conflict.CANDIDATE_OWN_KEYS) & set(conflict.CANDIDATE_CLAIM_KEYS)
