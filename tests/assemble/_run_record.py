# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read and set aside the run record of a serialised SPDX 3 document: the
one Annotation (statement kind ``run``) every document Pitloom builds
carries, listing the settings the run had.

Two routes that must give the same SBOM differ in it where a setting differs
(the model readers a remote clone allows), so such a test compares the
graphs without it and the record apart.

See also: tests/provenance_helpers.py (the ``fields`` statements).
"""

from __future__ import annotations

import json
from typing import Any

RUN_KIND = "run"


def _is_run_record(element: dict[str, Any]) -> bool:
    if element.get("type") != "Annotation":
        return False
    try:
        statement = json.loads(element.get("statement", "null"))
    except ValueError:
        return False
    return isinstance(statement, dict) and statement.get("kind") == RUN_KIND


def run_records(sbom: str) -> list[dict[str, Any]]:
    """The statement of each run record Annotation of *sbom*."""
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return [json.loads(e["statement"]) for e in graph if _is_run_record(e)]


def run_settings(sbom: str) -> dict[str, str]:
    """The ``settings`` of the one run record of *sbom*."""
    (record,) = run_records(sbom)
    settings: dict[str, str] = record["setting"]
    return settings


def without_run_record(sbom: str) -> list[dict[str, Any]]:
    """The ``@graph`` of *sbom* without its run record Annotation."""
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return [e for e in graph if not _is_run_record(e)]
