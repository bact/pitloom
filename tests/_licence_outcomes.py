# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcomes a graph holds of one element.

See also: tests/assemble/test_licence_source_outcomes.py, which uses it.
"""

from __future__ import annotations

import json
from typing import Any


def outcomes_of(graph: list[dict[str, Any]], subject: str) -> list[str]:
    """Each source outcome of *subject* in *graph*, in the order written."""
    found: list[str] = []
    for note in graph:
        if note["type"] != "Annotation" or note["subject"] != subject:
            continue
        if note["statement"].startswith("{"):
            found += json.loads(note["statement"]).get("source_outcome", [])
    return found
