# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The checks every run gets, whatever its scenario expects.

They hold the lines, the SBOM's records and the exit status against each
other, by ``pairs.yaml``. Each starts its key with
``rule-``.

See also: ``_mr_check.py`` (the expectation).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterator
from typing import Any

from _mr_check import Difference
from _mr_graph import names_outside, on_disk, on_graph
from _mr_load import HERE, Scenario, checked, read_yaml
from _mr_read import Facts, Said, read_annotations, stray_text
from _mr_run import Run
from _mr_secret import copies_in, places

__all__ = ["across_surfaces", "on_run"]

PAIRS: dict[str, Any] = checked("pairs.yaml", "pairs", read_yaml(HERE / "pairs.yaml"))
_KEPT = re.compile(r"\bkept (?:.*?\s)??(['\"])(.+?)\1(?=,| of |$)")
#: Kinds of line whose text the scenario names (``_mr_check.py``).
_NAMED = {"coded", "summary", "detail", "relay"}
#: Said of a pin file refused whole: nothing of it was read, so no outcome.
_REFUSED = "; no pins read from it"
_TRACE = "Traceback (most recent call last)"


def _kinds(said: list[Said]) -> Iterator[Difference]:
    for line in said:
        if line.kind in _NAMED:
            continue
        yield Difference(f"rule-{line.kind}-line", line.text[:300])
    for (level, code, text), times in Counter(
        (line.level, line.code or line.kind, line.text) for line in said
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


def _outcomes(facts: Facts, said: list[Said]) -> Iterator[Difference]:
    codes = {line.code for line in said if line.code}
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
    read = {line.code for line in said if line.code and _REFUSED not in line.text}
    for code in sorted(read & set(PAIRS["always_outcome"]) - seen):
        yield Difference(f"rule-line-no-outcome:{code}", "no source outcome for it")


def _kept(text: str) -> str:
    """The value a line says was kept (``kept setup.py's '2.0', dropped``),
    ``""`` where it names none."""
    found = _KEPT.search(text)
    return found[2] if found else ""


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
        kept = _kept(line.text)
        if kept and (kept, "selected") not in held:
            text = f"the line keeps {kept!r}, the record holds {held}"
            yield Difference(f"rule-kept:{line.code}", text)


def _secret(scenario: Scenario, run: Run) -> Iterator[Difference]:
    """The secret is in no text a run prints or raises, and in the SBOM only
    in the places the scenario names. No finding can name it."""
    if not scenario.secret:
        return
    texts = {
        "stderr": run.stderr,
        "stdout": run.stdout,
        "raised": json.dumps(run.raised, ensure_ascii=False),
    }
    for name, text in texts.items():
        for how in copies_in(scenario.secret, text):
            yield Difference(f"secret:{name}", f"the made-up secret, {how}")
    if run.sbom is None:
        return
    held, wanted = places(scenario.secret, run.sbom), set(scenario.secret_in)
    for place in sorted(held - wanted):
        yield Difference(f"secret:sbom:{place}", "holds the made-up secret")
    for place in sorted(wanted - held):
        yield Difference("rule-secret-in", f"{place} does not hold it")


def _crash(scenario: Scenario, run: Run) -> Iterator[Difference]:
    """A run that ended as no command should. No finding can name it."""
    if _TRACE in run.stderr:
        yield Difference("crash:traceback", run.stderr.rsplit(_TRACE, 1)[1][-300:])
    if run.exit not in (0, 1, scenario.exit):
        yield Difference("crash:exit", f"exit {run.exit}")
    if run.raised is not None and not run.raised["code"]:
        yield Difference("crash:exception", f"{run.raised['class']}, with no code")


def _action(run: Run, said: list[Said]) -> Iterator[Difference]:
    shown = read_annotations(run.stderr)
    if run.surface == "action" and shown != [line.text for line in said]:
        text = f"the annotations are not the lines: {shown}"
        yield Difference("rule-annotations", text)
    if run.surface == "action":
        for line in stray_text(run.stderr):
            yield Difference("rule-outside-fence", line[:300])


def on_run(
    scenario: Scenario, run: Run, said: list[Said], facts: Facts | None
) -> list[Difference]:
    """Every difference of one run against the rules."""
    if run.broken:
        return [Difference("crash:setup", run.broken)]
    found = [*_kinds(said), *_status(run, said), *_crash(scenario, run)]
    found += [*_secret(scenario, run), *_action(run, said)]
    found += [Difference("rule-network", name) for name in run.refused]
    if run.same is False:
        text = "a second run, on another day, writes another SBOM"
        found.append(Difference("rule-repeat", text))
    if facts is not None:
        if not scenario.network and scenario.words[0] not in ("merge", "enrich"):
            found += on_disk(facts, run.disk)
        found += _outcomes(facts, said)
        found += _conflicts(facts, said)
        graph = on_graph(facts, PAIRS["claims"], scenario.words[0] == "merge")
        found += [
            one for one in graph if not (scenario.is_fragment and names_outside(one))
        ]
    return found


def across_surfaces(
    scenario: Scenario, said: dict[str, list[Said]]
) -> list[Difference]:
    """What the surfaces of *scenario* (*said*: name -> lines) do not say
    alike: the levels and codes, each compared with the first surface's. A
    line expected on some of them only is left out."""
    some = {line["code"] for line in scenario.lines if "on" in line}
    codes = {
        name: Counter(
            (line.level, line.code)
            for line in lines
            if line.code and line.code not in some
        )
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
