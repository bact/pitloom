# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each index keeps room for many more codes, and lists each code once.

See also: tests/messages/test_generated_reference.py (the rest of the
generator).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pitloom.messages import MESSAGES

pytestmark = pytest.mark.platform  # paths: the indexes are files

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "generate_message_reference", _SCRIPT / "generate_message_reference.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gen = _load()


@pytest.mark.parametrize("site", gen.SITES, ids=lambda s: s.index.parts[-3])
def test_an_index_has_room_for_100_more_codes(site: Any) -> None:
    """A new code takes its name in backticks, a comma and the indent of a
    wrapped line: under twice the longest name of today."""
    per_code = 2 * max(map(len, MESSAGES))
    size = len(site.index.read_bytes())
    assert size + 100 * per_code < gen.MAX_BYTES, site.index.name


@pytest.mark.parametrize("site", gen.SITES, ids=lambda s: s.index.parts[-3])
def test_an_index_names_each_code_once(site: Any) -> None:
    body = gen.render(site).split("\n- [", 1)[1].split("\nA line may", 1)[0]
    assert [c for c in sorted(MESSAGES) if body.count(f"`{c}`") != 1] == []
