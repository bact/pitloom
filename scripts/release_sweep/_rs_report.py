# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The report of the release sweep, as Markdown.

See also: ``_rs_rules.py`` (the changes and the change log lines they cite),
``__main__.py``.
"""

from __future__ import annotations

import re
from collections import Counter
from fnmatch import fnmatchcase
from pathlib import Path
from typing import NamedTuple

from _rs_diff import Difference
from _rs_rule import Rule
from _rs_rules import RULES, rule_of

__all__ = [
    "Sweep",
    "check_page",
    "report",
    "stale_rules",
    "unruled",
    "unshown",
    "write_report",
]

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


Found = dict[Rule, list[Difference]]


def unruled(kinds: dict[str, list[Difference]]) -> dict[str, list[Difference]]:
    """The differences of *kinds* that no rule names."""
    left = {
        kind: [one for one in found if rule_of(kind, one.run, one.base) is None]
        for kind, found in kinds.items()
    }
    return {kind: found for kind, found in left.items() if found}


def _found(sweep: Sweep) -> Found:
    held: Found = {rule: [] for rule in RULES}
    for kind, found in sweep.kinds.items():
        for one in found:
            rule = rule_of(kind, one.run, one.base)
            if rule is not None:
                held[rule].append(one)
    return {rule: ones for rule, ones in held.items() if ones}


def _loses(one: Difference) -> bool:
    """Whether the SBOM of the head does not say a value the base's says, or
    has no entry for one that had some."""
    entry = one.kind.startswith(("claim", "comment-line", "entry", "provenance"))
    entry = entry and one.kind.endswith("gone")
    return one.lost and (entry or one.kind.startswith(_CONTENT))


def _told_lost(rule: Rule, one: Difference) -> bool:
    """Whether *one* loses what *rule* says is lost."""
    return bool(rule.lost) and any(fnmatchcase(one.kind, g) for g in rule.lost_in)


def _losing(rule: Rule, ones: list[Difference]) -> list[Difference]:
    """Those of *ones*, of *rule*, that lose what it says is lost."""
    return [one for one in ones if one.lost and _told_lost(rule, one)]


def stale_rules(sweep: Sweep, changelog: str) -> list[str]:
    """What is wrong with the rules: words no change log line has, a line
    that does not cite one of the rule's pull requests, a rule no kind of
    *sweep* reaches, one that does not say where a value that is gone went."""
    wrong = []
    entries, found = _entries(changelog), _found(sweep)
    for rule in RULES:
        if rule not in found:
            wrong.append(f"no difference reaches the rule: {rule.what}")
        kinds = {one.kind for one in found.get(rule, ())}
        names = kinds | {k.replace("comment-line ", "provenance ", 1) for k in kinds}
        idle = [p for p in rule.patterns if not any(fnmatchcase(n, p) for n in names)]
        if kinds and idle:
            wrong.append(f"patterns that match no difference: {', '.join(idle)}")
        gone = sorted(
            {
                one.kind
                for one in found.get(rule, ())
                if _loses(one) and not _told_lost(rule, one)
            }
        )
        if gone and not rule.instead:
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


def _spread(found: list[Difference]) -> str:
    """How many runs show one of *found*."""
    return str(len({one.run for one in found}))


def _table(found: Found) -> list[str]:
    lines: list[str] = []
    area = ""
    areas = list(dict.fromkeys(rule.area for rule in found))
    for rule, ones in sorted(found.items(), key=lambda one: areas.index(one[0].area)):
        if rule.area != area:
            area = rule.area
            lines += ["", f"### {area}", ""]
            lines += ["| Change | PR | Runs | Kinds | Change log line |"]
            lines += ["| --- | --- | --- | --- | --- |"]
        told = f'"{rule.told}"' if rule.told else "**none**"
        count = str(len({one.kind for one in ones}))
        cells = (rule.what, _pulls(rule), _spread(ones), count, told)
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
    return lines


def unshown(sweep: Sweep, changelog: str) -> list[str]:
    """The change log lines no difference of *sweep* bears out."""
    told = [_squeezed(rule.told) for rule in _found(sweep) if rule.told]
    return [
        entry
        for entry in _entries(changelog)
        if not any(words in entry for words in told)
    ]


def _by_pulls(entries: list[str]) -> str:
    """The pull requests *entries* cite, with how many cite each if several."""
    cited = Counter(
        pull for entry in entries for pull in dict.fromkeys(_PULLS.findall(entry))
    )
    return ", ".join(
        f"#{pull}" + (f" ({count})" if count > 1 else "")
        for pull, count in sorted(cited.items(), key=lambda one: int(one[0]))
    )


def report(sweep: Sweep, changelog: str) -> str:
    """The body of the report."""
    found, entries = _found(sweep), _entries(changelog)
    left_over = unruled(sweep.kinds)
    cases = {run.rsplit("/", 1)[0] for run in sweep.runs}
    lines = [
        f"Base: `{sweep.base[0]}` (`{sweep.base[1][:9]}`). "
        f"Head: `{sweep.head[1][:9]}`. Inputs: {len(cases)}, runs: "
        f"{len(sweep.runs)} on each side, kinds of difference: {len(sweep.kinds)} "
        f"in {len(found)} changes; kinds of no rule: {len(left_over)}.",
        "",
        "## Changes no change log line tells",
        "",
    ]
    lines += [
        f"- {rule.what} ({_pulls(rule)}; {_spread(ones)} runs)."
        for rule, ones in found.items()
        if not rule.told
    ] or ["None."]
    lines += [
        f"- Not read yet: `{kind}` ({_spread(ones)} runs)."
        for kind, ones in left_over.items()
    ]
    lines += ["", "## Facts lost", ""]
    lines += [
        f"- {rule.lost} ({_pulls(rule)}; "
        + ("told" if rule.told else "**not told**")
        + f"; {_spread(_losing(rule, ones))} runs)."
        for rule, ones in found.items()
        if rule.lost
    ] or ["None."]
    lines += ["", "Gone, and not a loss:", ""]
    lines += [
        f"- {rule.what} ({_pulls(rule)}): {rule.instead}."
        for rule in found
        if rule.instead
    ] or ["None."]
    lines += ["", "## Every change, by area"]
    lines += _table(found)
    left = unshown(sweep, changelog)
    lines += ["", "## Change log lines the sweep does not show", ""]
    lines += [
        f"{len(left)} of {len(entries)}: no rule cites them, for no input of the "
        "corpus reaches them, the sweep does not read what they change, or the "
        "difference is counted under another line above. By pull request with "
        "the number of lines if several (they are in `unshown.txt` of `OUT`):",
        "",
        f"{_by_pulls(left) or 'None'}.",
    ]
    return "\n".join(lines) + "\n"


def check_page(path: Path) -> None:
    """Read the file *path*, to be rewritten.

    Raises:
        OSError: it cannot be read.
        ValueError: it has no marks.
    """
    _, begin, rest = path.read_text(encoding="utf-8").partition(_BEGIN)
    if not begin or _END not in rest:
        raise ValueError(f"{path} has no line {_BEGIN!r} and {_END!r}")


def write_report(path: Path, body: str) -> None:
    """Put *body* between the marks of the file *path*, as
    :func:`check_page` wants it; the text around them is written by hand."""
    check_page(path)
    before, _, rest = path.read_text(encoding="utf-8").partition(_BEGIN)
    after = rest.partition(_END)[2]
    written = f"{before}{_BEGIN}\n\n{body}\n{_END}{after}"
    path.write_bytes(written.encode("utf-8"))
