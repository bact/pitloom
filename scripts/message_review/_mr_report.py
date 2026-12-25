# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Judge the runs, sort the differences into new, known and gone, and write
the report.

See also: ``findings.yaml`` (the known ones), ``_mr_coverage.py``.
"""

from __future__ import annotations

import fnmatch
import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from _mr_check import Difference, against_expectation
from _mr_load import HERE, Scenario, read_yaml
from _mr_read import Said, facts_of, read_lines
from _mr_rules import across_surfaces, on_run
from _mr_run import Run

__all__ = ["Judged", "findings", "judge", "write"]

FINDINGS = HERE / "findings.yaml"


@dataclass
class Judged:
    """The differences: ``(scenario, surface)`` -> a list, and which finding
    each known one belongs to."""

    found: dict[tuple[str, str], list[Difference]]
    said: dict[tuple[str, str], list[Said]]
    new: list[tuple[str, str, Difference]] = field(default_factory=list)
    known: dict[str, list[tuple[str, str, Difference]]] = field(default_factory=dict)
    gone: list[str] = field(default_factory=list)


def findings(path: Path = FINDINGS) -> list[dict[str, Any]]:
    """The findings recorded: each an ``id``, a ``title`` and, for one a run
    can show, ``seen`` (``scenario`` and ``key``, both patterns)."""
    return list(read_yaml(path) or []) if path.is_file() else []


def _judge_runs(scenarios: list[Scenario], runs: list[Run]) -> Judged:
    by_id = {one.id: one for one in scenarios}
    judged = Judged({}, {})
    surfaces: dict[str, dict[str, list[Said]]] = defaultdict(dict)
    for run in runs:
        scenario = by_id[run.scenario]
        said = read_lines(run.stderr, run.raised)
        facts = None if run.sbom is None else facts_of(run.sbom)
        found = against_expectation(scenario, run, said, facts)
        judged.found[run.scenario, run.surface] = sorted(
            {*found, *on_run(scenario, run, said, facts)}
        )
        judged.said[run.scenario, run.surface] = said
        surfaces[run.scenario][run.surface] = said
    for name, held in surfaces.items():
        unlike = across_surfaces(by_id[name], held)
        if unlike:
            judged.found[name, "all"] = unlike
    return judged


def _belongs(scenario: str, key: str, seen: dict[str, str]) -> bool:
    return fnmatch.fnmatchcase(scenario, seen["scenario"]) and fnmatch.fnmatchcase(
        key, seen["key"]
    )


def judge(
    scenarios: list[Scenario], runs: list[Run], known: list[dict[str, Any]]
) -> Judged:
    """Every difference of *runs*, each a new one or one of the findings
    *known*. A finding whose scenario ran and that no run shows is gone."""
    judged = _judge_runs(scenarios, runs)
    for (scenario, surface), found in sorted(judged.found.items()):
        for one in found:
            owner = next(
                (
                    entry["id"]
                    for entry in known
                    for seen in entry.get("seen", [])
                    if _belongs(scenario, one.key, seen)
                ),
                None,
            )
            if owner is None:
                judged.new.append((scenario, surface, one))
            else:
                judged.known.setdefault(owner, []).append((scenario, surface, one))
    ran = {run.scenario for run in runs}
    for entry in known:
        wanted = [seen["scenario"] for seen in entry.get("seen", [])]
        reached = any(fnmatch.filter(ran, pattern) for pattern in wanted)
        if reached and entry["id"] not in judged.known:
            judged.gone.append(entry["id"])
    return judged


def _unsettled(scenarios: list[Scenario]) -> list[str]:
    out = ["", "## Not settled by the docs", ""]
    for one in scenarios:
        out += [f"- `{one.id}`: {' '.join(text.split())}" for text in one.unsettled]
    return out


def _report(
    scenarios: list[Scenario], judged: Judged, known: list[dict[str, Any]]
) -> str:
    out = ["# Message review", "", f"Runs: {len(judged.said)}", "", "## New", ""]
    for scenario, surface, new in judged.new:
        out.append(f"- `{scenario}` ({surface}) `{new.key}`: {new.text}")
    if not judged.new:
        out.append("None.")
    out += ["", "## Known", ""]
    for entry in known:
        held = judged.known.get(entry["id"], [])
        if held:
            names = sorted({f"{scenario} ({surface})" for scenario, surface, _ in held})
            out.append(f"- `{entry['id']}` {entry['title']}: {', '.join(names)}")
    out += ["", "## Known and not seen: take them out", ""]
    out += [f"- `{name}`" for name in judged.gone] or ["None."]
    out += ["", "## Not run: the code is not in this catalogue yet", ""]
    out += [f"- `{one.id}`: `{one.needs}`" for one in scenarios if one.waits] or [
        "None."
    ]
    out += _unsettled(scenarios)
    out += ["", "## Lines and records, by scenario", ""]
    for one in scenarios:
        out += [f"### {one.id}", "", one.problem, ""]
        for (name, surface), said in judged.said.items():
            if name == one.id:
                lines = [f"    {line.text}" for line in said] or ["    (no line)"]
                out += [f"{surface}:", "", *lines, ""]
    return "\n".join(out) + "\n"


def write(
    out: Path,
    scenarios: list[Scenario],
    runs: list[Run],
    judged: Judged,
    known: list[dict[str, Any]],
) -> None:
    """Write ``report.md`` and, for each run, its lines, its records and its
    SBOM below *out*."""
    for run in runs:
        folder = out / "runs" / run.scenario
        folder.mkdir(parents=True, exist_ok=True)
        stem = folder / run.surface
        stem.with_suffix(".stderr.txt").write_text(run.stderr, encoding="utf-8")
        if run.raised is not None:
            text = json.dumps(run.raised, indent=1)
            stem.with_suffix(".raised.json").write_text(text, encoding="utf-8")
        if run.sbom is not None:
            facts = facts_of(run.sbom)
            held = {"conflict": facts.conflicts, "source_outcome": facts.outcomes}
            text = json.dumps(held, indent=1, sort_keys=True)
            stem.with_suffix(".records.json").write_text(text, encoding="utf-8")
            stem.with_suffix(".sbom.json").write_text(run.sbom, encoding="utf-8")
    text = _report(scenarios, judged, known)
    (out / "report.md").write_text(text, encoding="utf-8")
