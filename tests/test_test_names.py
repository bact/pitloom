# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: a test function is named ``test_<what>``. A rename that strips
a helper's leading underscore can eat the one after ``test`` as well
(``test_resolve`` -> ``testresolve``); pytest still collects it, so only this
check sees it."""

from __future__ import annotations

import re
from pathlib import Path

TESTS = Path(__file__).resolve().parent
_MANGLED = re.compile(r"^\s*(?:async\s+)?def (test[a-z0-9]\w*)\(", re.MULTILINE)


def mangled(text: str) -> list[str]:
    """The ``def test<letter>...`` names in *text*."""
    return _MANGLED.findall(text)


def test_mangled_finds_only_a_missing_underscore() -> None:
    text = "def testresolve(x):\n    async def test2b():\ndef test_ok():\ndef tester:"
    assert mangled(text) == ["testresolve", "test2b"]


def test_every_test_function_is_named_test_underscore() -> None:
    found = [
        f"{path.relative_to(TESTS).as_posix()}: {name}"
        for path in sorted(TESTS.rglob("*.py"))
        if "fixtures" not in path.relative_to(TESTS).parts
        for name in mangled(path.read_text(encoding="utf-8"))
    ]
    assert not found, "\n".join(found)
