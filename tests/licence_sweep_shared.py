# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Records of the licence sweep harness, as its tests write them.

See also: ``tests/scripts/test_licence_sweep_records.py`` and
``test_licence_sweep_trials.py``, ``test_licence_sweep_wheels.py``,
``test_licence_sweep_search.py`` and ``test_licence_sweep_stated.py``
(the tests).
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


def element(target: str, name: str = "p 1.0", **changes: Any) -> dict[str, Any]:
    record = {
        "record": "element",
        "id": f"{target} :: software_Package {name}",
        "target": target,
        "root": False,
        "declared": [],
        "concluded": [],
        "conflicts": [],
        "provenance": [],
    }
    return {**record, **changes}


def dist(
    name: str, path: str, expression: str = "", version: str = "1.0", **changes: Any
) -> dict[str, Any]:
    """The record of an installed distribution's file that reads as
    *expression* (as nothing without one); *changes* set its fields."""
    shown = f"site-packages/{name}-{version}.dist-info/{path}"
    rows = [row(expression, 1.0, 1.0)] if expression else []
    reading = {"expression": expression} if expression else {}
    record = read(shown, rows, **reading)
    return {**record, "kind": "dist", "dist": name, "version": version, **changes}
