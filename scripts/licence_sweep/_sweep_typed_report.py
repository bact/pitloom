# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the typed licence modules conclude over the elements of one
tree, counted, and beside a second tree.

From the ``typed`` records (``_sweep_typed.py``), for the installed
distributions and for the sdist roots apart: how many elements, how
many conclude a licence and by which rule, how many conclude nothing
and for which reason, the elements whose conclusion leaves a value
out, and those a statement blocks. With two trees, every element whose
conclusion or statements moved, with its statements on both sides.

See also: ``_sweep_typed.py`` (the records), ``__main__.py`` (writes
``typed.json`` and ``typed.txt``).
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from typing import Any

Record = dict[str, Any]

#: The kinds of element, with the words a heading names them by.
KINDS = {"dist": "installed distributions", "sdist": "sdist roots"}
BLOCKS = "statement-blocks"
VARIANT = "variant"
_SUFFIXES = ("-only", "-or-later", "+")


def _base_id(licence: str) -> str:
    """*licence* without one trailing ``-only``, ``-or-later`` or ``+``."""
    for suffix in _SUFFIXES:
        if licence.endswith(suffix):
            return licence[: -len(suffix)]
    return licence


def _operands(expression: str) -> set[str]:
    """The licence ids of *expression*: a plain split on whitespace and
    parentheses, dropping ``AND``, ``OR`` and ``WITH`` (no parser; an
    exception id after ``WITH`` is an operand too)."""
    tokens = expression.replace("(", " ").replace(")", " ").split()
    return {t for t in tokens if t not in ("AND", "OR", "WITH")}


def is_variant_near_miss(record: Record) -> bool:
    """Whether the element concludes a licence beside a statement that
    declares none and names a candidate that is another variant of it:
    operand by operand (:func:`_operands`), some operand of a candidate
    has the same id as some operand of the concluded expression once
    a trailing ``-only``, ``-or-later`` or ``+`` is removed, and is not
    the identical id (``GPL-2.0-only`` and a near miss of
    ``GPL-2.0-or-later``; ``MIT OR GPL-2.0-only`` likewise)."""
    concluded = record["conclusion"]["expression"]
    if not concluded:
        return False
    mine = _operands(concluded)
    return any(
        not s["expression"]
        and any(
            c != m and _base_id(c) == _base_id(m)
            for candidate in s["candidates"]
            for c in _operands(candidate)
            for m in mine
        )
        for s in record["statements"]
    )


def _said(statement: Record) -> str:
    """One statement in a line: its label, its outcome, and the licence
    it declares or, in brackets, the ones it names; its similarity
    after ``@``."""
    shown = f"{statement['label']}={statement['outcome']}"
    if statement["expression"]:
        shown += f":{statement['expression']}"
    elif statement["candidates"]:
        shown += f":[{'+'.join(statement['candidates'])}]"
    if statement["similarity"] is not None:
        shown += f"@{statement['similarity']}"
    return shown


def _ends(conclusion: Record) -> str:
    """A conclusion in a line: the licence and its rule, or ``-`` and
    the reason; then what blocked it and what was left out."""
    if conclusion["expression"]:
        shown = f"{conclusion['expression']} ({conclusion['rule']})"
    else:
        shown = f"- ({conclusion['reason']})"
    if conclusion["blocked_by"]:
        shown += f" blocked_by={conclusion['blocked_by']}"
    if conclusion["left_out"]:
        shown += f" left_out={'+'.join(conclusion['left_out'])}"
    return shown


def element_line(record: Record) -> str:
    """One element in a line: its name, each statement, then what is
    concluded."""
    said = " ".join(_said(s) for s in record["statements"]) or "(no statement)"
    lost = "".join(f" no_text={name}" for name in record["no_text"])
    return f"{record['name']}: {said}{lost} -> {_ends(record['conclusion'])}"


def _of(records: Iterable[Record], kind: str) -> list[Record]:
    found = [r for r in records if r["record"] == "typed" and r["kind"] == kind]
    return sorted(found, key=lambda r: r["id"])


def skipped_lines(records: Iterable[Record], kind: str) -> list[str]:
    """The elements of *kind* that were not read, each with its reason:
    ``<id>: <reason>``, sorted."""
    return sorted(
        f"{r['id']}: {r['reason']}"
        for r in records
        if r["record"] == "typed-skipped" and r["kind"] == kind
    )


def unread_warnings(report: dict[str, Any]) -> list[str]:
    """One ``WARNING: not read, <id>: <reason>`` line for each element
    of *report* (:func:`typed_report`) that was not read, in either
    tree, sorted and each once."""
    unread = {line for found in report.values() for line in found["skipped"]}
    return [f"WARNING: not read, {line}" for line in sorted(unread)]


def typed_summary(records: Iterable[Record], kind: str) -> dict[str, Any]:
    """The counts of the elements of *kind* (:data:`KINDS`): how many,
    how many conclude a licence, the rules of those, the reasons of
    the others, and the lines of the elements with a value left out,
    of those a statement blocks and of those with a statement that
    declares none and names another variant of the concluded licence
    (:func:`is_variant_near_miss`)."""
    found = _of(records, kind)
    ends = [r["conclusion"] for r in found]
    concluded = [c for c in ends if c["expression"]]
    rules = Counter(str(c["rule"]) for c in concluded)
    reasons = Counter(str(c["reason"]) for c in ends if not c["expression"])
    return {
        "elements": len(found),
        "concluded": len(concluded),
        "rules": dict(sorted(rules.items())),
        "nothing": dict(sorted(reasons.items())),
        "skipped": skipped_lines(records, kind),
        "left out": [element_line(r) for r in found if r["conclusion"]["left_out"]],
        BLOCKS: [element_line(r) for r in found if r["conclusion"]["reason"] == BLOCKS],
        VARIANT: [element_line(r) for r in found if is_variant_near_miss(r)],
    }


def typed_trials(records: Iterable[Record]) -> dict[str, dict[str, list[str]]]:
    """The elements of each kind as a trial of the counters: one line
    an element, under ``concluded by <rule>`` or ``nothing: <reason>``;
    then those with a value left out and those a statement blocks
    (listed a second time)."""
    records = list(records)
    trials = {}
    for kind, words in KINDS.items():
        found = _of(records, kind)
        out: dict[str, list[str]] = {}
        for record in found:
            end = record["conclusion"]
            name = (
                f"concluded by {end['rule']}"
                if end["expression"]
                else f"nothing: {end['reason']}"
            )
            out.setdefault(name, []).append(element_line(record))
        summary = typed_summary(records, kind)
        trials[f"the typed modules over the {words}"] = {
            **dict(sorted(out.items())),
            "a value left out": summary["left out"],
            "a statement blocks": summary[BLOCKS],
            "a variant of the licence concluded": summary[VARIANT],
            "not read": summary["skipped"],
        }
    return trials


def typed_moves(base: Iterable[Record], head: Iterable[Record], kind: str) -> Record:
    """The elements of *kind* that differ between two trees, by what
    moved: ``gained`` and ``lost`` (a licence concluded on one side
    only), ``changed`` (another licence), ``rule`` (the same licence by
    another rule), ``reason`` (nothing on both sides, another reason or
    what blocks), ``statements`` (the conclusion as it was, a statement
    or what is left out read otherwise) and ``elements`` (an element on
    one side only). Each a list of ``{id, before, after}`` with the
    element's line on each side (``None``: not there)."""
    old = {r["id"]: r for r in _of(base, kind)}
    new = {r["id"]: r for r in _of(head, kind)}
    moves: dict[str, list[Record]] = {
        name: []
        for name in (
            "gained",
            "lost",
            "changed",
            "rule",
            "reason",
            "statements",
            "elements",
        )
    }
    for key in sorted(set(old) | set(new)):
        before, after = old.get(key), new.get(key)
        name = _move(before, after)
        if name:
            moves[name].append(
                {
                    "id": key,
                    "before": None if before is None else element_line(before),
                    "after": None if after is None else element_line(after),
                }
            )
    return moves


def _move(before: Record | None, after: Record | None) -> str:
    """Which list of :func:`typed_moves` a pair belongs to; empty for
    no move."""
    if before is None or after is None:
        return "elements"
    was, now = before["conclusion"], after["conclusion"]
    if was["expression"] != now["expression"]:
        if not was["expression"]:
            return "gained"
        return "changed" if now["expression"] else "lost"
    if was["rule"] != now["rule"]:
        return "rule"
    if (was["reason"], was["blocked_by"]) != (now["reason"], now["blocked_by"]):
        return "reason"
    return "" if before == after else "statements"


def typed_report(trees: dict[str, list[Record]]) -> dict[str, Any]:
    """Everything ``typed.json`` holds: for each kind of element the
    summary of each tree of *trees* (``base``, and ``head`` when two
    were swept), the moves between the two, and the elements that
    conclude nothing in the last tree."""
    last = trees[list(trees)[-1]]
    report: dict[str, Any] = {}
    for kind in KINDS:
        report[kind] = {
            "summary": {
                label: typed_summary(records, kind) for label, records in trees.items()
            },
            "nothing": [
                element_line(r)
                for r in _of(last, kind)
                if not r["conclusion"]["expression"]
            ],
            "skipped": skipped_lines(last, kind),
        }
        if "head" in trees:
            report[kind]["moves"] = typed_moves(trees["base"], trees["head"], kind)
    return report


def _table(summaries: dict[str, dict[str, Any]]) -> list[str]:
    """The counts of each tree side by side, one row a count."""
    rows = ["elements", "concluded"]
    for key, word in (("nothing", "nothing"), ("rules", "rule")):
        names = sorted({name for s in summaries.values() for name in s[key]})
        rows.extend(f"{word}: {name}" for name in names)
    rows.extend(
        ["a value left out", "a statement blocks", "a variant near miss", "not read"]
    )

    def count(summary: dict[str, Any], row: str) -> int:
        if row in ("elements", "concluded"):
            return int(summary[row])
        if row == "a value left out":
            return len(summary["left out"])
        if row == "a statement blocks":
            return len(summary[BLOCKS])
        if row == "not read":
            return len(summary["skipped"])
        if row == "a variant near miss":
            return len(summary[VARIANT])
        key, _, name = row.partition(": ")
        return int(summary["rules" if key == "rule" else key].get(name, 0))

    lines = [f"{'':32s}" + "".join(f"{label:>8s}" for label in summaries)]
    for row in rows:
        counts = "".join(f"{count(s, row):8d}" for s in summaries.values())
        lines.append(f"{row:32s}{counts}")
    return lines


def render_typed(report: dict[str, Any], metas: dict[str, Record]) -> str:
    """The report of :func:`typed_report` as text: the trees (*metas*:
    each tree's ``meta`` record), then for each kind of element the
    counts, the moves and the elements that conclude nothing."""
    lines = ["# Licence sweep: the typed modules over real elements", ""]
    lines.extend(
        f"{label}: {json.dumps(meta, sort_keys=True)}" for label, meta in metas.items()
    )
    for kind, words in KINDS.items():
        found = report[kind]
        lines.extend(["", f"## The {words}", ""])
        lines.extend(_table(found["summary"]))
        for name, moved in found.get("moves", {}).items():
            lines.extend(["", f"### Moved, {name} ({len(moved)})", ""])
            for move in moved:
                lines.append(f"- {move['id']}")
                lines.append(f"    before: {move['before']}")
                lines.append(f"    after:  {move['after']}")
        lines.extend(["", f"### Not read ({len(found['skipped'])})", ""])
        lines.extend(f"- {line}" for line in found["skipped"])
        lines.extend(["", f"### Concludes nothing ({len(found['nothing'])})", ""])
        lines.extend(f"- {line}" for line in found["nothing"])
        last = found["summary"][list(found["summary"])[-1]]
        for name, heading in (
            ("left out", "Left out"),
            (BLOCKS, "Statement-blocks"),
            (VARIANT, "Variant near miss"),
        ):
            lines.extend(["", f"### {heading} ({len(last[name])})", ""])
            lines.extend(f"- {line}" for line in last[name])
    return "\n".join(lines) + "\n"
