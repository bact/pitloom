# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Write one tree's counters as text: the counts on top, then the list
behind each, one line a row.

See also: ``_sweep_counters.py`` (what is counted).
"""

from __future__ import annotations

import json
from typing import Any


def _line(row: dict[str, Any]) -> str:
    rest = {k: v for k, v in row.items() if k != "id" and v is not None}
    facts = " ".join(f"{k}={json.dumps(v, sort_keys=True)}" for k, v in rest.items())
    return f"- {row['id']}: {facts}"


def render_counters(found: dict[str, Any], meta: dict[str, Any]) -> str:
    """The counters *found* (``_sweep_counters.counters``) of the tree
    *meta* describes, as text."""
    lists = found["lists"]
    lines = [
        "# Licence sweep: counters of one tree",
        "",
        f"tree: {json.dumps(meta, sort_keys=True)}",
        f"licence files: {found['files']} ({found['distinct files']} distinct)",
        "",
        "## Counts",
        "",
    ]
    for name, rows in lists.items():
        distinct = len({row.get("sha256", row["id"]) for row in rows})
        lines.append(f"{len(rows):6d}  {name} ({distinct} distinct)")
    lines.extend(["", "## Readings, by what is stated", ""])
    for stated, counts in found["readings"].items():
        shown = " ".join(f"{k}={v}" for k, v in counts.items())
        lines.append(f"- {stated or '(nothing)'}: {shown}")
    lines.extend(["", "## SBOM elements", ""])
    lines.extend(f"{v:6d}  {k}" for k, v in found["elements"].items())
    for name, trial in found["trials"].items():
        lines.extend(["", f"## Trial: {name}", ""])
        for value, passing in trial.items():
            lines.append(f"- at {value}: {len(passing)} distinct")
            lines.extend(f"    {line}" for line in passing)
    for name, rows in lists.items():
        lines.extend(["", f"## {name} ({len(rows)})", ""])
        lines.extend(_line(row) for row in rows)
    return "\n".join(lines) + "\n"
