# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Judge the runs, sort the differences into new, known and gone, and write
the report.

See also: ``findings.yaml`` (the known ones), ``_mr_coverage.py``.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from _mr_check import Difference, against_expectation
from _mr_load import HERE, Scenario, ScenarioError, checked, read_yaml
from _mr_read import Said, facts_of, read_lines
from _mr_rules import across_surfaces, on_run
from _mr_run import Run
from _mr_spdx import spdx_problems

__all__ = ["Judged", "findings", "judge", "write"]

FINDINGS = HERE / "findings.yaml"
#: The keys no finding can name.
ALWAYS_NEW = ("crash", "secret")
#: A difference, whole: the scenario, the surface, the key and the text.
Pin = tuple[str, str, str, str]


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
    can show, ``seen``: each difference, whole.

    Raises:
        ScenarioError: an entry does not follow ``format.yaml``, or an id or
            a difference is named twice.
    """
    made = [checked(path.name, "finding", one) for one in read_yaml(path) or []]
    names = [one["id"] for one in made]
    twice = sorted({name for name in names if names.count(name) > 1})
    pins = Counter(pin for entry in made for pin, _ in _pinned(entry))
    twice += [" ".join(pin[:3]) for pin, times in pins.items() if times > 1]
    if twice:
        raise ScenarioError(f"{path.name}: named twice: {'; '.join(twice)}")
    return made


def _judge_runs(scenarios: list[Scenario], runs: list[Run], jobs: int) -> Judged:
    by_id = {one.id: one for one in scenarios}
    judged = Judged({}, {})
    surfaces: dict[str, dict[str, list[Said]]] = defaultdict(dict)
    spdx = spdx_problems((run.sbom for run in runs if run.sbom is not None), jobs)
    for run in runs:
        scenario = by_id[run.scenario]
        said = read_lines(run.stderr, run.raised)
        facts = None if run.sbom is None else facts_of(run.sbom)
        found = [] if run.broken else against_expectation(scenario, run, said, facts)
        found += [
            Difference("rule-spdx", one)
            for one in spdx.get(run.sbom or "", [])
            # what a fragment is about lies in another document
            if not (scenario.is_fragment and "ClassConstraintComponent" in one)
        ]
        judged.found[run.scenario, run.surface] = sorted(
            {*found, *on_run(scenario, run, said, facts)}
        )
        judged.said[run.scenario, run.surface] = said
        if not run.broken:
            surfaces[run.scenario][run.surface] = said
    for name, held in surfaces.items():
        judged.found[name, "all"] = across_surfaces(by_id[name], held)
    return judged


def _pinned(entry: dict[str, Any]) -> list[tuple[Pin, str]]:
    return [
        ((seen["scenario"], surface, seen["key"], seen["text"]), entry["id"])
        for seen in entry.get("seen", [])
        for surface in seen["on"]
    ]


def _pins(known: list[dict[str, Any]]) -> dict[Pin, str]:
    """Each difference the findings *known* name -> its finding."""
    return dict(pin for entry in known for pin in _pinned(entry))


def idle_pins(scenarios: list[Scenario], known: list[dict[str, Any]]) -> list[str]:
    """Each difference *known* names of a scenario, or of a surface of it,
    that no run can show."""
    can = {(one.id, name) for one in scenarios for name in (*one.on, "all")}
    return [
        f"{owner}: {pin[0]} ({pin[1]})"
        for pin, owner in _pins(known).items()
        if pin[:2] not in can
    ]


def _ran(scenarios: list[Scenario], runs: list[Run]) -> set[tuple[str, str]]:
    """What was run: each surface of a scenario, and ``all`` where none of
    its surfaces was left out."""
    made = {(run.scenario, run.surface) for run in runs}
    whole = {
        (one.id, "all")
        for one in scenarios
        if all((one.id, surface) in made for surface in one.on)
    }
    return made | whole


def judge(
    scenarios: list[Scenario],
    runs: list[Run],
    known: list[dict[str, Any]],
    jobs: int = 1,
) -> Judged:
    """Every difference of *runs*, each a new one or one that the findings
    *known* name: the same scenario, surface, key and text. A crash and a
    secret are always new. What a finding names and its run does not show is
    gone."""
    judged = _judge_runs(scenarios, runs, jobs)
    pins = _pins(known)
    shown = set()
    for (scenario, surface), found in sorted(judged.found.items()):
        for one in found:
            pin = (scenario, surface, one.key, one.text)
            owner = None if one.key.startswith(ALWAYS_NEW) else pins.get(pin)
            if owner is None:
                judged.new.append((scenario, surface, one))
            else:
                shown.add(pin)
                judged.known.setdefault(owner, []).append((scenario, surface, one))
    ran = _ran(scenarios, runs)
    judged.gone = [
        f"{owner}: {pin[0]} ({pin[1]}) {pin[2]}: {pin[3]}"
        for pin, owner in pins.items()
        if pin[:2] in ran and pin not in shown
    ]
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
        stem.with_suffix(".stdout.txt").write_text(run.stdout, encoding="utf-8")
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
