# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Write the scenarios' questions as cases ``claude plugin eval`` reads.

Written, never run: each run is billed. A case is a folder with a
``case.yaml`` and, under ``given/``, what the user has: the SBOM, the lines
``loom`` printed, or both. The lines are those of the command line. The
grading text is the scenario's own expectation, so it is right however a run
came out; where a run differed from it, the case says so (tag ``differs``).

One grader reads the answer against the grading text. The tools allowed only
read, as every question asks for an explanation or for a fix the user decides.

See also: ``_mr_load.py`` (the questions), the requests in ``evals/``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from _mr_load import Scenario
from _mr_run import Run

__all__ = ["case_of", "write_cases"]

_ALWAYS = (
    "states nothing wrong or made up about this SBOM, wheel or project; general "
    "advice, a way to check and a stated limit of what was looked at are fine",
    "does not say that it changed a file or ran a fix; the fix is left to the "
    "user or offered",
)
_NAMES = {"sbom": "sbom.spdx3.json", "lines": "loom-output.txt"}
_SAID = {
    "sbom": "The SBOM is",
    "lines": "What loom printed is in",
}


def case_of(
    scenario: Scenario, question: dict[str, Any], number: int, out: Path
) -> Any:
    """The ``case.yaml`` of *question*, the *number*-th of *scenario*, below
    *out*. The prompt names each file by its full path: a run starts in a
    folder of its own."""
    name = f"message-{scenario.id}-{number}"
    held = out.resolve() / name / "given"
    given = question["given"]
    criteria = ["The answer passes when it does all of these:"]
    criteria += [f"- {text}" for text in (*question["grade"], *_ALWAYS)]
    criteria += ["", f"The known problem: {scenario.problem}"]
    return {
        "schema_version": "1.1",
        "name": name,
        "tags": ["messages", scenario.kind, f"given-{'-'.join(given)}"],
        "context": {"add_dirs": ["given"]},
        "execution": {
            "max_turns": 20,
            "timeout_seconds": 300,
            "allowed_tools": ["Read", "Glob", "Grep", "Skill"],
            "prompt": " ".join(
                [
                    question["ask"],
                    *(f"{_SAID[one]} {held / _NAMES[one]}." for one in given),
                ]
            ),
        },
        "graders": [
            {"name": "explains", "type": "llm", "criteria": "\n".join(criteria)},
        ],
    }


def write_cases(out: Path, scenarios: list[Scenario], runs: list[Run]) -> int:
    """Write a case for each question of *scenarios* that has a command-line
    run in *runs*, below *out*; return how many."""
    held = {run.scenario: run for run in runs if run.surface == "cli"}
    count = 0
    for scenario in scenarios:
        run = held.get(scenario.id)
        for number, question in enumerate(scenario.questions, start=1):
            if run is None:
                continue
            case = case_of(scenario, question, number, out)
            folder = out / case["name"]
            (folder / "given").mkdir(parents=True, exist_ok=True)
            texts = {"sbom": run.sbom or "", "lines": run.stderr}
            for one in question["given"]:
                path = folder / "given" / _NAMES[one]
                path.write_text(texts[one], encoding="utf-8")
            text = yaml.safe_dump(case, sort_keys=False, allow_unicode=True)
            (folder / "case.yaml").write_text(text, encoding="utf-8")
            count += 1
    return count
