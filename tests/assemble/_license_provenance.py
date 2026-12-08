# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``license`` provenance of an element in a serialised graph, read from
a ``fields`` statement of either version.

See also: tests/_license_graph.py (the graph builders),
tests/provenance_helpers.py (:func:`statement_entries`).
"""

from __future__ import annotations

import json
from typing import Any

from tests.provenance_helpers import statement_entries


def provenance_fields(graph: list[dict[str, Any]], subject: str) -> list[str]:
    """The ``license`` provenance entry (as sorted JSON text) of every
    ``fields`` Annotation on *subject*; an entry of today's form is kept
    under ``legacy`` in version 2."""
    out: list[str] = []
    for element in graph:
        if element["type"] == "Annotation" and element["subject"] == subject:
            entries = statement_entries(json.loads(element["statement"]))
            if "license" in entries:
                out.append(json.dumps(entries["license"], sort_keys=True))
    return out
