# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The report of the release sweep, as Markdown.

See also: ``_rs_rules.py`` (the changes and the change log lines they cite),
``__main__.py``.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

from _rs_diff import Difference
from _rs_rule import Rule
from _rs_rules import RULES, rule_of

__all__ = ["Sweep", "report", "stale_rules", "write_report"]

_BEGIN = "<!-- release-sweep: begin (written by scripts/release_sweep) -->"
_END = "<!-- release-sweep: end -->"
#: The parts whose values are what the SBOM says, not how it was learnt.
_CONTENT = (
    *("conflict", "element", "enrichment", "metadata", "outcome"),
    *("property", "relationship", "sbom", "stand-in"),
)
_PULLS = re.compile(r"\[#(\d+)\]")


class Sweep(NamedTuple):
    """What a sweep found: the *base* and *head* as ``(name, commit)``, the
    ids of the *runs*, the differences by kind and, of a kind of no rule,
    the pull request the bisection gave."""

    base: tuple[str, ...]
    head: tuple[str, ...]
    runs: list[str]
    kinds: dict[str, list[Difference]]
    pulls: dict[str, int]


def _squeezed(text: str) -> str:
    return " ".join(text.split())


def _entries(changelog: str) -> list[str]:
    """The bullets of the ``Unreleased`` section of *changelog*, or of its
    newest version when that one is empty, each on one line."""
    for section in re.split(r"^## ", changelog, flags=re.M)[1:]:
        found = re.findall(r"^- (.*?)(?=^- |^#|^\[|^$|\Z)", section, re.M | re.S)
        if found:
            return [_squeezed(one) for one in found]
    return []


def _found(sweep: Sweep) -> dict[Rule, list[str]]:
    held: defaultdict[Rule, list[str]] = defaultdict(list)
    for kind in sweep.kinds:
        rule = rule_of(kind)
        if rule is not None:
            held[rule].append(kind)
    return {rule: held[rule] for rule in RULES if rule in held}


def _loses(sweep: Sweep, kind: str) -> bool:
    """Whether the SBOM of the head does not say a value the base's says, or
    has no entry for one that had some."""
    entry = kind.startswith(("comment-line", "provenance")) and kind.endswith("gone")
    said = entry or kind.startswith(_CONTENT)
    return said and any(one.lost for one in sweep.kinds[kind])


def stale_rules(sweep: Sweep, changelog: str) -> list[str]:
    """What is wrong with the rules: words no change log line has, a line
    that does not cite one of the rule's pull requests, a rule no kind of
    *sweep* reaches, one that does not say where a value that is gone went."""
    wrong = []
    entries, found = _entries(changelog), _found(sweep)
    for rule in RULES:
        if rule not in found:
            wrong.append(f"no difference reaches the rule: {rule.what}")
        gone = [k for k in found.get(rule, ()) if _loses(sweep, k)]
        if gone and not rule.lost and not rule.instead:
            wrong.append(f"values gone, not said where to: {', '.join(gone)}")
        if not rule.told:
            continue
        line = next((e for e in entries if _squeezed(rule.told) in e), None)
        if line is None:
            wrong.append(f"no change log line says {rule.told!r}")
        elif not {str(n) for n in rule.pulls} & set(_PULLS.findall(line)):
            wrong.append(f"the change log line cites none of the PRs: {rule.told!r}")
    return wrong


def _pulls(rule: Rule) -> str:
    return ", ".join(f"#{n}" for n in rule.pulls)


def _spread(sweep: Sweep, kinds: list[str]) -> str:
    """How many runs show one of *kinds*, of how many."""
    runs = {one.run for kind in kinds for one in sweep.kinds[kind]}
    return str(len(runs))


def _table(sweep: Sweep, found: dict[Rule, list[str]]) -> list[str]:
    lines: list[str] = []
    area = ""
    for rule, kinds in found.items():
        if rule.area != area:
            area = rule.area
            lines += ["", f"### {area}", ""]
            lines += ["| Change | PR | Runs | Kinds | Change log line |"]
            lines += ["| --- | --- | --- | --- | --- |"]
        told = f'"{rule.told}"' if rule.told else "**none**"
        cells = (rule.what, _pulls(rule), _spread(sweep, kinds), str(len(kinds)), told)
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
    return lines


def _unreached(found: dict[Rule, list[str]], entries: list[str]) -> list[str]:
    """The change log lines no difference of the sweep bears out."""
    told = [_squeezed(rule.told) for rule in found if rule.told]
    left = []
    for entry in entries:
        if not any(words in entry for words in told):
            text = re.sub(r"\s*\(\[#.*$", "", entry)
            short = text if len(text) <= 72 else text[:69].rsplit(" ", 1)[0] + " ..."
            # A cut inside a code span would leave it open.
            short = short + "`" if short.count("`") % 2 else short
            cited = ", ".join(f"#{n}" for n in dict.fromkeys(_PULLS.findall(entry)))
            left.append(f"- {short} ({cited})")
    return left


def report(sweep: Sweep, changelog: str) -> str:
    """The body of the report."""
    found, entries = _found(sweep), _entries(changelog)
    unruled = [kind for kind in sweep.kinds if rule_of(kind) is None]
    cases = {run.rsplit("/", 1)[0] for run in sweep.runs}
    lines = [
        f"Base: `{sweep.base[0]}` (`{sweep.base[1][:9]}`). "
        f"Head: `{sweep.head[1][:9]}`. Inputs: {len(cases)}, runs: "
        f"{len(sweep.runs)} on each side, kinds of difference: {len(sweep.kinds)} "
        f"in {len(found)} changes; kinds of no rule: {len(unruled)}.",
        "",
        "## Changes no change log line tells",
        "",
    ]
    lines += [
        f"- {rule.what} ({_pulls(rule)}; {_spread(sweep, kinds)} runs)."
        for rule, kinds in found.items()
        if not rule.told
    ] or ["None."]
    lines += [f"- Not read yet: `{kind}`." for kind in unruled]
    lines += ["", "## Facts lost", ""]
    lines += [
        f"- {rule.lost} ({_pulls(rule)}; "
        + ("told" if rule.told else "**not told**")
        + f"; {_spread(sweep, kinds)} runs)."
        for rule, kinds in found.items()
        if rule.lost
    ] or ["None."]
    lines += ["", "Gone, and not a loss:", ""]
    lines += [
        f"- {rule.what} ({_pulls(rule)}): {rule.instead}."
        for rule in found
        if rule.instead
    ] or ["None."]
    lines += ["", "## Every change, by area"]
    lines += _table(sweep, found)
    left = _unreached(found, entries)
    lines += ["", "## Change log lines the sweep does not show", ""]
    lines += [
        f"{len(left)} of {len(entries)}: no rule cites them, for no input of the "
        "corpus reaches them, the sweep does not read what they change, or the "
        "difference is counted under another line above.",
        "",
        *left,
    ]
    return "\n".join(lines) + "\n"


def write_report(path: Path, body: str) -> None:
    """Put *body* between the marks of the file *path*, which must have
    them; the text around them is written by hand.

    Raises:
        ValueError: the file has no marks.
    """
    text = path.read_text(encoding="utf-8")
    before, begin, rest = text.partition(_BEGIN)
    _, end, after = rest.partition(_END)
    if not begin or not end:
        raise ValueError(f"{path} has no line {_BEGIN!r} and {_END!r}")
    written = f"{before}{_BEGIN}\n\n{body}\n{_END}{after}"
    path.write_bytes(written.encode("utf-8"))
