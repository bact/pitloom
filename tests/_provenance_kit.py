# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The captured Model Provenance Kit reports (``tests/fixtures/provenance-kit``)
and copies of them bound to a test's own model.

A copy is written to the test's directory with only its subject changed (a
``scan``'s ``model_info.model_path``, or one side of a ``compare``, and the
``config_inconsistent`` entries that named that side): the fixtures
themselves are never edited.

See also: ``tests/fixtures/provenance-kit/README.md``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

KIT_FIXTURES = Path(__file__).resolve().parent / "fixtures" / "provenance-kit"
#: Every captured report's file name, sorted.
CAPTURES: tuple[str, ...] = tuple(sorted(p.name for p in KIT_FIXTURES.glob("*.json")))


def capture(name: str) -> bytes:
    """The captured report *name*, its bytes as the kit wrote them."""
    return (KIT_FIXTURES / name).read_bytes()


def capture_json(name: str) -> dict[str, Any]:
    """The captured report *name*, parsed."""
    data: dict[str, Any] = json.loads(capture(name))
    return data


def bound_copy(name: str, dest: Path, subject: str, *, side: str = "model_b") -> Path:
    """A copy of the captured report *name* at *dest* whose subject is
    *subject* (a ``compare``'s *side*); returns *dest*."""
    data = capture_json(name)
    if "model_info" in data:
        data["model_info"]["model_path"] = subject
    else:
        replaced = data[side]
        data[side] = subject
        for entry in data.get("config_inconsistent") or []:
            if entry.get("model") == replaced:
                entry["model"] = subject
    dest.write_bytes(json.dumps(data, indent=2).encode("utf-8"))
    return dest
