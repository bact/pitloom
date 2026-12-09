# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The public module of the list ``agrees`` names what the code module
defines, and nothing of its own."""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import importlib

from pitloom.core.claim import agrees


def test_each_name_is_the_code_modules_own() -> None:
    code = importlib.import_module("pitloom.core.claim._agrees")
    assert list(agrees.__all__) == sorted(agrees.__all__)
    for name in agrees.__all__:
        assert getattr(agrees, name) is getattr(code, name), name
