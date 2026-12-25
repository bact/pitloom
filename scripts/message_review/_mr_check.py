# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Compare a run with the expectation of its scenario.

A difference is a short key (``line-missing:metadata-conflict``) and a
sentence. ``findings.yaml`` names known ones by the key, so a key holds
nothing that changes from run to run.

See also: ``_mr_rules.py`` (the checks every run gets).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from _mr_load import Scenario
from _mr_read import Facts, Said
from _mr_run import Run

__all__ = ["Difference", "against_expectation"]

_STATUSES = ("selected", "passed-over", "coexisting")


@dataclass(frozen=True, order=True)
class Difference:
    """One difference of a run."""

    key: str
    text: str


def _fits(line: Said, wanted: dict[str, Any]) -> bool:
    if wanted.get("any_code"):
        return bool(line.code) and line.level == wanted["level"]
    return (line.code, line.level) == (wanted["code"], wanted["level"])


def _one_line(wanted: dict[str, Any], held: list[Said]) -> Iterator[Difference]:
    name = "any" if wanted.get("any_code") else f"{wanted['level']}:{wanted['code']}"
    times = wanted.get("times", 1)
    if wanted.get("optional"):
        return
    if len(held) != times:
        kind = "line-missing" if not held else "line-count"
        text = f"expected {times} time(s), said {len(held)}"
        yield Difference(f"{kind}:{name}", text)
    for text in wanted.get("has", []):
        if held and not any(str(text) in line.text for line in held):
            yield Difference(
                f"line-text:{name}:{text}", f"{text!r} is not in: {held[0].text}"
            )


def _lines(scenario: Scenario, surface: str, said: list[Said]) -> Iterator[Difference]:
    left = [line for line in said if line.code]
    for wanted in scenario.lines:
        if surface not in wanted.get("on", [surface]):
            continue
        held = [line for line in left if _fits(line, wanted)]
        left = [line for line in left if line not in held]
        yield from _one_line(wanted, held)
    for line in left:
        key = f"line-unexpected:{line.level}:{line.code}"
        yield Difference(key, line.text)


def _package(
    where: str, facts: Facts, wanted: dict[str, Any], held: dict[str, Any]
) -> Iterator[Difference]:
    found: dict[str, Any] = {
        "name": held.get("name"),
        "version": held.get("software_packageVersion"),
        "declared": facts.licences(held["spdxId"], "hasDeclaredLicense"),
        "concluded": facts.licences(held["spdxId"], "hasConcludedLicense"),
        "hashed": bool(held.get("verifiedUsing")),
    }
    for key, value in wanted.items():
        value = sorted(value) if isinstance(value, list) else value
        if found[key] != value:
            text = f"expected {value!r}, states {found[key]!r}"
            yield Difference(f"value:{where}:{key}", text)


def _packages(scenario: Scenario, facts: Facts) -> Iterator[Difference]:
    if scenario.package:
        root = facts.elements.get(facts.root)
        if root is None:
            yield Difference("value:root", "the SBOM has no root package")
        else:
            yield from _package("root", facts, scenario.package, root)
    for name, wanted in scenario.packages.items():
        held = facts.named(name)
        if len(held) != 1:
            yield Difference(f"value:{name}", f"{len(held)} packages of that name")
        else:
            yield from _package(name, facts, wanted, held[0])
    if scenario.models is not None:
        kinds = Counter(str(one["type"]) for one in facts.elements.values())
        if kinds["ai_AIPackage"] != scenario.models:
            text = f"expected {scenario.models}, holds {kinds['ai_AIPackage']}"
            yield Difference("value:models", text)


def _values(record: dict[str, Any], status: str = "") -> list[str]:
    return sorted(
        str(one.get("value"))
        for one in record.get("candidate", [])
        if not status or one.get("status") == status
    )


def _conflict(wanted: dict[str, Any], held: dict[str, Any]) -> Iterator[Difference]:
    name = f"conflict:{wanted['field']}"
    for key in ("rule", "no_conclusion"):
        if held.get(key) != wanted.get(key):
            text = f"expected {wanted.get(key)!r}, holds {held.get(key)!r}"
            yield Difference(f"{name}:{key}", text)
    missing = [one for one in wanted.get("holds", []) if one not in _values(held)]
    if missing:
        yield Difference(f"{name}:holds", f"no candidate {', '.join(missing)}")
    if not any(status in wanted for status in _STATUSES):
        return
    for status in _STATUSES:
        value = sorted(str(one) for one in wanted.get(status, []))
        if _values(held, status) != value:
            text = f"expected {value}, holds {_values(held, status)}"
            yield Difference(f"{name}:{status}", text)


def _conflicts(scenario: Scenario, facts: Facts) -> Iterator[Difference]:
    left = list(facts.conflicts)
    for wanted in scenario.conflict:
        held = [one for one in left if one.get("field") == wanted["field"]]
        if not held:
            yield Difference(f"conflict-missing:{wanted['field']}", "no such record")
            continue
        left.remove(held[0])
        yield from _conflict(wanted, held[0])
    for one in left:
        text = f"{one.get('field')}: {', '.join(_values(one))}"
        yield Difference(f"conflict-unexpected:{one.get('field')}", text)


def _outcome_key(one: dict[str, Any]) -> tuple[str, ...]:
    keys = ("source", "outcome", "reason", "class", "note")
    return tuple(str(one.get(key) or "") for key in keys)


def _outcomes(scenario: Scenario, facts: Facts) -> Iterator[Difference]:
    held = [
        {
            "source": one.get("Source"),
            "outcome": one.get("Outcome"),
            "reason": one.get("Reason"),
            "class": one.get("Reason-Class"),
            "note": one.get("Note"),
        }
        for one in facts.outcomes
    ]
    left = list(held)
    for wanted in scenario.outcome:
        same = [one for one in left if all(one[k] == v for k, v in wanted.items())]
        if same:
            left.remove(same[0])
            continue
        text = f"expected {_outcome_key(wanted)}, holds {[*map(_outcome_key, held)]}"
        yield Difference(f"outcome-missing:{wanted['reason']}", text)
    for one in left:
        yield Difference(f"outcome-unexpected:{one['reason']}", str(_outcome_key(one)))


def _held(scenario: Scenario, sbom: str) -> Iterator[Difference]:
    for text in scenario.holds:
        if text not in sbom:
            yield Difference(f"text-missing:{text}", f"{text!r} is not in the SBOM")


def _texts(scenario: Scenario, run: Run) -> Iterator[Difference]:
    sbom = run.sbom or ""
    for text in scenario.never:
        if text in sbom + run.stderr:
            yield Difference(f"text-present:{text}", f"{text!r} is in the output")
    for text in scenario.stdout:
        if run.surface == "cli" and text not in run.stdout:
            yield Difference(f"stdout:{text}", f"not on standard output: {run.stdout}")


def against_expectation(
    scenario: Scenario, run: Run, said: list[Said], facts: Facts | None
) -> list[Difference]:
    """Every difference between *run* and the expectation of *scenario*."""
    found = list(_lines(scenario, run.surface, said))
    if run.exit != scenario.exit:
        text = f"expected exit {scenario.exit}, was {run.exit}"
        found.append(Difference("exit", text))
    if (facts is not None) != scenario.writes_sbom:
        text = "an SBOM was written" if facts else "no SBOM was written"
        found.append(Difference("sbom", text))
    if scenario.embeds is not None and run.embedded != scenario.embeds:
        text = f"expected {scenario.embeds}, is {run.embedded}"
        found.append(Difference("embedded", text))
    found += [Difference(f"changed:{name}", "was changed") for name in run.changed]
    if facts is not None and scenario.writes_sbom:
        found += _packages(scenario, facts)
        found += _conflicts(scenario, facts)
        found += _outcomes(scenario, facts)
        found += _held(scenario, run.sbom or "")
    found += _texts(scenario, run)
    return found
