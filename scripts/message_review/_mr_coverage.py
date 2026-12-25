# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which code of the catalogue has a scenario, and why another has none.

``coverage.yaml`` holds the reasons: a pattern of codes -> why. A code with
neither a scenario nor a reason is listed as ``no reason given``, and the
tool's test fails on it.

See also: ``_mr_load.py`` (the scenarios).
"""

from __future__ import annotations

import fnmatch
from collections import defaultdict

from _mr_load import HERE, Scenario, read_yaml

from pitloom.messages import MESSAGES

__all__ = ["coverage_table", "uncovered", "without_reason"]


def _covered(scenarios: list[Scenario]) -> dict[str, list[str]]:
    held: dict[str, list[str]] = defaultdict(list)
    for one in scenarios:
        for line in one.lines:
            if "code" in line and not line.get("optional"):
                held[line["code"]].append(one.id)
    return held


def uncovered(scenarios: list[Scenario]) -> dict[str, str]:
    """Each code no scenario expects -> why, ``""`` with no reason given.
    The first pattern that fits is the reason."""
    reasons: dict[str, str] = read_yaml(HERE / "coverage.yaml")
    covered = _covered(scenarios)
    return {
        code: next(
            (why for name, why in reasons.items() if fnmatch.fnmatchcase(code, name)),
            "",
        )
        for code in sorted(MESSAGES)
        if code not in covered
    }


def without_reason(scenarios: list[Scenario]) -> list[str]:
    """The codes with neither a scenario nor a reason."""
    return [code for code, why in uncovered(scenarios).items() if not why]


def coverage_table(scenarios: list[Scenario]) -> str:
    """The table, as Markdown."""
    covered, missing = _covered(scenarios), uncovered(scenarios)
    out = [
        "# Coverage of the message catalogue",
        "",
        f"{len(covered)} of {len(MESSAGES)} codes have a scenario.",
        "",
        "| Code | Scenarios |",
        "| --- | --- |",
        *(f"| `{code}` | {', '.join(covered[code])} |" for code in sorted(covered)),
        "",
        "| Code with none | Why |",
        "| --- | --- |",
        *(f"| `{code}` | {why or 'no reason given'} |" for code, why in missing.items()),
    ]
    return "\n".join(out) + "\n"
