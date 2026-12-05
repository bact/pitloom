# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Records of the licence sweep harness, as its tests write them.

See also: ``tests/scripts/test_licence_sweep_records.py`` and
``test_licence_sweep_trials.py`` (the tests).
"""

from typing import Any


def file_record(**changes: Any) -> dict[str, Any]:
    record = {
        "record": "file",
        "id": "f",
        "kind": "fixture",
        "dist": "",
        "version": "",
        "sha256": "0" * 64,
        "readings": {"": {"expression": "MIT"}, "MIT": {"expression": "MIT"}},
        "rows": [],
        "row_count": 0,
        "best_similarity": None,
        "held": None,
        "tag": None,
        "warnings": [],
        "chars": 5,
    }
    return {**record, **changes}


def row(
    expression: str, score: float, similarity: float, **more: Any
) -> dict[str, Any]:
    return {
        "coverage": 1.0,
        "same_text": None,
        "texts": None,
        "method": "text",
        "expression": expression,
        "score": score,
        "similarity": similarity,
        **more,
    }


def read(name: str, rows: list[dict[str, Any]], **reading: Any) -> dict[str, Any]:
    similar = [r["similarity"] for r in rows]
    more = {"dist": "", "version": "", "kind": "fixture"}
    return file_record(
        id=name,
        sha256=name * 64,
        rows=rows,
        row_count=len(rows),
        chars=500,
        best_similarity=max(similar, default=None),
        readings={"": reading},
        **more,
    )
