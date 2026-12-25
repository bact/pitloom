# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which code of the catalogue has a scenario, and why another has none.

``coverage.yaml`` holds the reasons: a pattern of codes -> why. A code with
neither a scenario nor a reason is listed as ``no reason given``. The page
also lists the entries whose level a person should read again.

See also: ``_mr_load.py`` (the scenarios).
"""

from __future__ import annotations

import fnmatch
from collections import defaultdict

from _mr_load import HERE, Scenario, read_yaml

from pitloom.messages import MESSAGES

__all__ = ["coverage_table", "idle_reasons", "uncovered"]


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


def idle_reasons(scenarios: list[Scenario]) -> list[str]:
    """The patterns of ``coverage.yaml`` that explain no code: a scenario
    covers it now, the code is gone or an earlier pattern takes it."""
    reasons: dict[str, str] = read_yaml(HERE / "coverage.yaml")
    left = dict.fromkeys(uncovered(scenarios))
    idle = []
    for name in reasons:
        held = [code for code in left if fnmatch.fnmatchcase(code, name)]
        if not held:
            idle.append(name)
        for code in held:
            del left[code]
    return idle


def _odd_levels() -> list[str]:
    """The rows of the entries whose level does not follow from the effect:
    an ``INFO:`` though the SBOM says less or is less sure, a ``WARNING:``
    with no effect and nobody to act."""
    rows = []
    for code, message in sorted(MESSAGES.items()):
        levels = {line.level for line in message.lines}
        effect, actor = str(message.effect), str(message.actor)
        if (levels == {"INFO"} and effect != "none") or (
            levels == {"WARNING"} and effect == actor == "none"
        ):
            rows.append(f"| `{code}` | {levels.pop()} | {effect} | {actor} |")
    return rows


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
        *(
            f"| `{code}` | {why or 'no reason given'} |"
            for code, why in missing.items()
        ),
        "",
        "| Level to read again | Level | Effect on the SBOM | Who acts |",
        "| --- | --- | --- | --- |",
        *_odd_levels(),
    ]
    return "\n".join(out) + "\n"
