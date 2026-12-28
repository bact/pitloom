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

import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import Any

from _mr_driver import SBOM
from _mr_load import HERE, Scenario, read_yaml
from _mr_read import Facts, Said, claims_of
from _mr_run import Run

__all__ = ["Difference", "against_expectation"]

_KINDS = {
    "files": "software_File",
    "packages": "software_Package",
    "models": "ai_AIPackage",
    "datasets": "dataset_DatasetPackage",
}
_CANDIDATE = ("value", "status", "source", "basis", "asserter")
#: What the build hook names as the source of the project's metadata.
_BACKEND = "Hatchling build backend"
#: The lines of a SHACL report beside those that say what is wrong.
_RELAYED = re.compile("|".join(read_yaml(HERE / "pairs.yaml")["relay_details"]))
#: A line of the build hook that says what it wrote.
_STAGED = "Pitloom build hook: staged SBOM 'demo-"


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
    if wanted.get("optional") and not held:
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


def _others(scenario: Scenario, surface: str, said: list[Said]) -> Iterator[Difference]:
    """The lines with no code: each is one the scenario names (``says``,
    ``relays``), and each it names is said once."""
    wanted = [
        text if isinstance(text, str) else text["text"]
        for text in scenario.says
        if isinstance(text, str) or surface in text["on"]
    ]
    if surface == "hook" and scenario.writes_sbom:
        wanted.append(_STAGED)
    held = {"says": wanted, "relays": scenario.relays}
    lines = {
        "says": [one.text for one in said if one.kind in ("summary", "detail")],
        "relays": [one.text for one in said if one.kind == "relay"],
    }
    for key, texts in held.items():
        for text in texts:
            times = sum(text in line for line in lines[key])
            if times != 1:
                yield Difference(f"{key}:{text}", f"said {times} time(s)")
        for line in lines[key]:
            if not any(text in line for text in texts) and not (
                key == "relays" and texts and _RELAYED.search(line)
            ):
                yield Difference(f"{key}-unexpected", line[:300])


def _package(
    where: str, facts: Facts, wanted: dict[str, Any], held: dict[str, Any]
) -> Iterator[Difference]:
    found: dict[str, Any] = {
        "name": held.get("name"),
        "version": held.get("software_packageVersion"),
        "declared": facts.licences(held["spdxId"], "hasDeclaredLicense"),
        "concluded": facts.licences(held["spdxId"], "hasConcludedLicense"),
        "licence_from": sorted(
            str(one.get("source"))
            for field, claim in claims_of(facts, held["spdxId"])
            if field == "license" and claim.get("asserter") != "sbom-tool"
            for one in (claim, *claim.get("agrees", []))
        ),
        "hashed": bool(held.get("verifiedUsing")),
        "purl": held.get("software_packageUrl"),
        "copyright": held.get("software_copyrightText"),
        "concluded_by": sorted(
            str(claim.get("rule"))
            for field, claim in claims_of(facts, held["spdxId"])
            if field == "license" and claim.get("asserter") == "sbom-tool"
        ),
        "hyperparameters": {
            one.get("key"): one.get("value")
            for one in held.get("ai_hyperparameter", [])
        },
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


def _counts(scenario: Scenario, facts: Facts) -> Iterator[Difference]:
    """How many elements of each kind, a directory left out. A kind that the
    scenario does not name has none."""
    held = Counter(
        str(one["type"])
        for one in facts.elements.values()
        if one.get("software_fileKind") != "directory"
    )
    for name, kind in _KINDS.items():
        wanted = scenario.counts.get(name, 0)
        if held[kind] != wanted:
            yield Difference(f"count:{name}", f"expected {wanted}, holds {held[kind]}")


def _relationships(scenario: Scenario, facts: Facts) -> Iterator[Difference]:
    """How many relationships of each type, all types where any is stated."""
    held = Counter(
        str(one["relationshipType"])
        for one in facts.elements.values()
        if "relationshipType" in one
    )
    for kind in sorted({*held, *scenario.relationships}):
        wanted = scenario.relationships.get(kind, 0)
        if held[kind] != wanted:
            text = f"expected {wanted}, holds {held[kind]}"
            yield Difference(f"relationship:{kind}", text)


def _candidates(record: dict[str, Any]) -> list[tuple[str, ...]]:
    return sorted(
        tuple(str(one.get(key)) for key in _CANDIDATE)
        for one in record.get("candidate", [])
    )


def _conflict(wanted: dict[str, Any], held: dict[str, Any]) -> Iterator[Difference]:
    name = f"conflict:{wanted['field']}"
    for key in ("rule", "no_conclusion"):
        if held.get(key) != wanted.get(key):
            text = f"expected {wanted.get(key)!r}, holds {held.get(key)!r}"
            yield Difference(f"{name}:{key}", text)
    rows = sorted(tuple(map(str, one)) for one in wanted["candidates"])
    if _candidates(held) != rows:
        text = f"expected {rows}, holds {_candidates(held)}"
        yield Difference(f"{name}:candidates", text)


def _conflicts(scenario: Scenario, facts: Facts) -> Iterator[Difference]:
    """Each record is one of the scenario's: the same field of the same
    element (``of``, the root where it is not given; every record of a bare
    fragment is of the one package it is for)."""
    left = [
        ("root" if scenario.is_fragment else _subject(facts, one), one)
        for one in facts.conflicts
    ]
    for wanted in scenario.conflict:
        about = (wanted.get("of", "root"), wanted["field"])
        held = [one for one in left if (one[0], one[1].get("field")) == about]
        if not held:
            text = f"no record of {about[1]} about {about[0]}"
            yield Difference(f"conflict-missing:{wanted['field']}", text)
            continue
        left.remove(held[0])
        yield from _conflict(wanted, held[0][1])
    for subject, one in left:
        text = f"about {subject}: {_candidates(one)}"
        yield Difference(f"conflict-unexpected:{one.get('field')}", text)


def _subject(facts: Facts, record: dict[str, Any]) -> str:
    if record["subject"] == facts.root:
        return "root"
    return str(facts.elements.get(record["subject"], {}).get("name"))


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
    whole = f"{run.sbom or ''}{run.stderr}{run.stdout}{run.raised or ''}"
    for text in scenario.never:
        if text in whole:
            yield Difference(f"text-present:{text}", f"{text!r} is in the output")


def _stdout(scenario: Scenario, run: Run) -> Iterator[Difference]:
    """Standard output is data alone: on the command line the path of the SBOM
    or the lines of ``stdout``, whole and in order; on the others nothing."""
    wanted: list[str] = []
    if run.surface == "cli":
        written = [f"PITLOOM_SBOM_OUTPUT_PATH={SBOM}"] if scenario.writes_sbom else []
        wanted = written + scenario.stdout
    held = run.stdout.splitlines()
    if held != wanted:
        yield Difference("stdout", f"expected {wanted}, was {held}"[:300])


def _by_the_hook(scenario: Scenario) -> Scenario:
    """*scenario* as the build hook sees it, which reads the metadata of
    ``pyproject.toml`` from Hatchling."""

    def named(source: Any) -> Any:
        return _BACKEND if source == "pyproject.toml" else source

    package = dict(scenario.package)
    if "licence_from" in package:
        package["licence_from"] = [*map(named, package["licence_from"])]
    conflict = [
        {
            **one,
            "candidates": [
                [*row[:2], named(row[2]), *row[3:]] for row in one["candidates"]
            ],
        }
        for one in scenario.conflict
    ]
    return replace(scenario, package=package, conflict=conflict)


def against_expectation(
    scenario: Scenario, run: Run, said: list[Said], facts: Facts | None
) -> list[Difference]:
    """Every difference between *run* and the expectation of *scenario*."""
    if run.surface == "hook":
        scenario = _by_the_hook(scenario)
    found = list(_lines(scenario, run.surface, said))
    found += _others(scenario, run.surface, said)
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
        if scenario.counts:
            found += _counts(scenario, facts)
        if scenario.relationships:
            found += _relationships(scenario, facts)
        found += _conflicts(scenario, facts)
        found += _outcomes(scenario, facts)
        found += _held(scenario, run.sbom or "")
    found += _texts(scenario, run)
    found += _stdout(scenario, run)
    return found
