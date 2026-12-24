# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The public module of the list ``agrees`` names what the code modules
define, and nothing of its own."""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import importlib

from pitloom.core.claim import agrees


def test_each_name_is_the_code_modules_own() -> None:
    modules = [
        importlib.import_module(f"pitloom.core.claim.{name}")
        for name in ("_agrees", "_check")
    ]
    assert list(agrees.__all__) == sorted(agrees.__all__)
    for name in agrees.__all__:
        (code,) = [m for m in modules if name in m.__all__]
        assert getattr(agrees, name) is getattr(code, name), name
