# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The checks every run gets, whatever its scenario expects.

They hold the lines, the SBOM's records and the exit status against each
other, by the catalogue and ``pairs.yaml``. Each starts its key with
``rule-``.

See also: ``_mr_check.py`` (the expectation).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from typing import Any

from _mr_check import Difference
from _mr_load import HERE, Scenario, read_yaml
from _mr_read import Facts, Said, read_annotations
from _mr_run import Run

from pitloom.messages import MESSAGES
from pitloom.messages._templates import template_pattern

__all__ = ["across_surfaces", "on_run"]

PAIRS: dict[str, Any] = read_yaml(HERE / "pairs.yaml")
_FINE = {"coded", "summary", "detail"}


def _kinds(scenario: Scenario, said: list[Said]) -> Iterator[Difference]:
    for line in said:
        if line.kind in _FINE or (line.kind == "relay" and scenario.relays):
            continue
        yield Difference(f"rule-{line.kind}-line", line.text[:300])
    for (level, code, text), times in Counter(
        (line.level, line.code, line.text) for line in said if line.code
    ).items():
        if times > 1:
            yield Difference(f"rule-repeated:{code}", f"{times} times {level}: {text}")


def _status(run: Run, said: list[Said]) -> Iterator[Difference]:
    errors = [line for line in said if line.level == "ERROR"]
    if bool(errors) != (run.exit != 0):
        yield Difference(
            "rule-exit", f"exit {run.exit} with {len(errors)} ERROR line(s)"
        )
    if errors and run.sbom is not None:
        yield Difference("rule-error-with-sbom", errors[0].text)


def _outcomes(facts: Facts, codes: set[str]) -> Iterator[Difference]:
    seen: set[str] = set()
    for one in facts.outcomes:
        reason = one.get("Reason", "")
        known = PAIRS["reasons"].get(reason)
        if known is None:
            yield Difference(f"rule-reason-unknown:{reason}", str(one))
            continue
        seen.update(known["codes"])
        if one.get("Reason-Class") != known["class"]:
            text = f"expected {known['class']}, is {one.get('Reason-Class')}"
            yield Difference(f"rule-reason-class:{reason}", text)
        if known["codes"] and not codes & set(known["codes"]):
            text = f"no line of {', '.join(known['codes'])}"
            yield Difference(f"rule-outcome-silent:{reason}", text)
    for code in sorted(codes & set(PAIRS["always_outcome"]) - seen):
        yield Difference(f"rule-line-no-outcome:{code}", "no source outcome for it")


def _fields(line: Said) -> dict[str, str]:
    """The fields of a coded *line*, by the template it was printed in."""
    text = line.text.split(": ", 1)[1].removesuffix(f" [{line.code}]")
    for one in MESSAGES[line.code].lines:
        found = re.search(f"(?:{template_pattern(one.template)})$", text)
        if one.level == line.level and found:
            return {key: value for key, value in found.groupdict().items() if value}
    return {}


def _plain(text: str) -> str:
    return text.strip("'\"")


def _conflicts(facts: Facts, said: list[Said]) -> Iterator[Difference]:
    codes = {line.code for line in said if line.code}
    always = set(PAIRS["always_conflict"])
    if facts.conflicts and not codes & (always | set(PAIRS["may_conflict"])):
        fields = ", ".join(sorted(str(one.get("field")) for one in facts.conflicts))
        yield Difference("rule-conflict-silent", f"a record of {fields} and no line")
    for code in sorted(codes & always):
        if not facts.conflicts:
            yield Difference(f"rule-line-no-conflict:{code}", "no conflict record")
    held = [
        (str(one.get("value")), one.get("status"))
        for record in facts.conflicts
        for one in record.get("candidate", [])
    ]
    for line in said:
        if line.code not in always or not held:
            continue
        kept = _plain(_fields(line).get("kept", ""))
        if kept and (kept, "selected") not in held:
            text = f"the line keeps {kept!r}, the record holds {held}"
            yield Difference(f"rule-kept:{line.code}", text)


def _secret(scenario: Scenario, run: Run) -> Iterator[Difference]:
    if not scenario.secret:
        return
    raised = str(run.raised or "")
    if scenario.secret in run.stderr + run.stdout + raised:
        yield Difference("rule-secret-line", "the made-up secret is printed")
    if not scenario.secret_in_sbom and scenario.secret in (run.sbom or ""):
        yield Difference("rule-secret-sbom", "the made-up secret is in the SBOM")


def _action(run: Run, said: list[Said]) -> Iterator[Difference]:
    shown = read_annotations(run.stderr)
    if run.surface == "action" and shown != [line.text for line in said]:
        text = f"the annotations are not the lines: {shown}"
        yield Difference("rule-annotations", text)


def on_run(
    scenario: Scenario, run: Run, said: list[Said], facts: Facts | None
) -> list[Difference]:
    """Every difference of one run against the rules."""
    found = [*_kinds(scenario, said), *_status(run, said)]
    found += [*_secret(scenario, run), *_action(run, said)]
    found += [Difference("rule-network", name) for name in run.refused]
    if facts is not None:
        found += _outcomes(facts, {line.code for line in said if line.code})
        found += _conflicts(facts, said)
    return found


def across_surfaces(
    scenario: Scenario, said: dict[str, list[Said]]
) -> list[Difference]:
    """What the surfaces of *scenario* (*said*: name -> lines) do not say
    alike: the levels and codes, each compared with the first surface's. A
    line expected on some of them only is left out."""
    some = {line["code"] for line in scenario.lines if "on" in line}
    codes = {
        name: Counter((line.level, line.code) for line in lines if line.code and line.code not in some)
        for name, lines in said.items()
    }
    first, *others = codes
    found = []
    for name in others:
        for level, code in sorted((codes[first] - codes[name]).keys()):
            text = f"{first} says {level} {code}, {name} does not"
            found.append(Difference(f"rule-surface:{name}:{code}", text))
        for level, code in sorted((codes[name] - codes[first]).keys()):
            text = f"{name} says {level} {code}, {first} does not"
            found.append(Difference(f"rule-surface:{name}:{code}", text))
    return found
