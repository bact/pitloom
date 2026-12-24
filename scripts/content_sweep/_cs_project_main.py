# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The project-metadata mode of the sweep (``--project``).

Runs the project corpus (``_cs_project_corpus.py``) under each of the
four provenance settings through both trees, reads each SBOM's main
package (``_cs_project_records.py``) and classifies every base -> head
difference (``_cs_project_classify.py``). Stdout: one ``CLASS=`` line for
each class with a count, then one ``UNEXPLAINED=`` line for each
difference no class explains. Written to ``OUT``: ``summary.md`` and
``findings.jsonl`` (every classified difference with both values), and
one folder of the saved files for each tree.

Exit status: 0 when nothing is unexplained, 1 when something is, 2 when a
run did not end as its case expects or the base side lacks an entry of a
project field the classes are about (unless ``--only`` narrowed the
plan: then the gap is only said).

See also: ``__main__.py`` (the tool), ``working-docs/implementation/
project-metadata-sweep.md`` (the classes and the self-checks).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import _cs_constants as k
from _cs_corpus import Case
from _cs_diff import run_statuses
from _cs_facts import usable_sbom
from _cs_project_classify import classify_run
from _cs_project_corpus import CONFIGS, build_corpus
from _cs_project_records import CLAIMS_MAP, LEGACY_MAP, View, read_view
from _cs_project_rules import CLAIM_KEYS, CLASSES, DROPPED, UNEXPLAINED, Finding
from _cs_report import markdown_table, quote, status_line
from _cs_run import RunFiles, Setting, plan

__all__ = ["findings_jsonl", "stdout_lines", "sweep"]

RunTrees = Callable[
    [tuple[Path, Path], list[tuple[Case, str, str]], Setting],
    tuple[dict[str, str], dict[str, dict[str, RunFiles]]],
]
#: The stand-in values a main package's property may hold.
STAND_INS = {
    "name": ('"unknown"', '"deployed-environment"', '""'),
    "software_packageVersion": ('"unknown"', '"0.0.0"'),
    "description": ('"Deployed Python environment"',),
    "software_copyrightText": ('"NOASSERTION"',),
    "software_downloadLocation": ('"NOASSERTION"',),
}
_REFERENCE = "annotation-full"


def _views(runs: Mapping[str, RunFiles]) -> dict[str, View]:
    out = {}
    for run, files in sorted(runs.items()):
        document = usable_sbom(files.sbom)
        if document is not None:
            out[run] = read_view(document)
    return out


def _classify(base: dict[str, View], head: dict[str, View]) -> list[Finding]:
    """Every classified difference of each run both sides wrote; a run of
    one side only is unexplained."""
    found: list[Finding] = []
    for run in sorted(set(base) | set(head)):
        if run not in base or run not in head:
            side = "base" if run in base else "head"
            found.append(Finding(UNEXPLAINED, run, "-", f"SBOM on {side} only", "", ""))
            continue
        reference = head.get(f"{run.split('/', 1)[0]}/{_REFERENCE}")
        found.extend(classify_run(run, (base[run], head[run]), reference))
    return found


def _coverage(base: dict[str, View]) -> dict[str, int]:
    """How many base runs hold an entry of each project field the classes are
    about and an element holds (in the statement, the comment or a conflict
    record), under the name of either form: ``authors`` or ``author``. A
    field Pitloom writes no entry of (``DROPPED_FIELDS``) is not one."""
    counts: dict[str, int] = dict.fromkeys(CLAIM_KEYS, 0)
    for view in base.values():
        keys = {key for name, key in view.statement if name in (LEGACY_MAP, CLAIMS_MAP)}
        keys |= {key for _, key in view.comment} | set(view.conflicts)
        for fld, claim_key in CLAIM_KEYS.items():
            counts[fld] += fld in keys or any(
                key.startswith(claim_key) if claim_key[-1] == "." else key == claim_key
                for key in keys
            )
    return counts


def _stand_ins(views: dict[str, View]) -> Counter[str]:
    """How many runs' main package holds each stand-in value."""
    counted: Counter[str] = Counter()
    for view in views.values():
        for prop, values in STAND_INS.items():
            if view.props.get(prop) in values:
                counted[f"{prop}={view.props[prop]}"] += 1
    return counted


def _input(run: str) -> str:
    return run.split("/", 1)[0]


def stdout_lines(found: list[Finding], classes: tuple[str, ...] = CLASSES) -> list[str]:
    """The data lines: a count for each of *classes* with any, then each
    unexplained difference (both values in ``findings.jsonl``)."""
    counts = Counter(f.cls for f in found)
    lines = [f"CLASS={c} COUNT={counts[c]}" for c in classes if counts[c]]
    lines += [
        f"UNEXPLAINED={f.run} FIELD={quote(f.field)} DETAIL={quote(f.detail)}"
        for f in found
        if f.cls == UNEXPLAINED
    ]
    return lines


def _sections(found: list[Finding]) -> list[str]:
    by_class = Counter(f.cls for f in found)
    lines = ["## Differences by class", ""]
    lines += markdown_table(
        ["class", "count"], [[c, str(by_class[c])] for c in CLASSES]
    )
    by_field = Counter((f.cls, f.field) for f in found)
    lines += ["", "## By class and field", ""]
    lines += markdown_table(
        ["class", "field", "count"],
        [[c, f"`{fld}`", str(n)] for (c, fld), n in sorted(by_field.items())],
    )
    lines += ["", f"## {DROPPED} by field", ""]
    lines += markdown_table(
        ["field", "count"],
        [
            [f"`{fld}`", str(n)]
            for (c, fld), n in sorted(by_field.items())
            if c == DROPPED
        ],
    )
    per_input: dict[str, Counter[str]] = {}
    for f in found:
        per_input.setdefault(_input(f.run), Counter())[f.cls] += 1
    lines += ["", "## By input", ""]
    lines += markdown_table(
        ["input", *CLASSES],
        [
            [f"`{name}`", *(str(per_input[name][c]) for c in CLASSES)]
            for name in sorted(per_input)
        ],
    )
    lines += ["", f"## {UNEXPLAINED}", ""]
    unexplained = [f for f in found if f.cls == UNEXPLAINED]
    lines += [
        f"- `{f.run}` `{f.field}` {f.detail}: base `{f.base}`, head `{f.head}`"
        for f in unexplained
    ] or ["None."]
    return lines + [""]


def summary_markdown(data: dict[str, Any]) -> str:
    """The Markdown summary of a project sweep."""
    found: list[Finding] = data["found"]
    unexplained = sum(1 for f in found if f.cls == UNEXPLAINED)
    lines = ["# Project-metadata sweep", "", f"Unexplained: {unexplained}", ""]
    lines += [f"- {label}: `{path}`" for label, path in sorted(data["pitloom"].items())]
    lines += ["", f"Inputs: {data['inputs']}; runs per tree: {data['runs']}", ""]
    lines += ["## Runs not clean", ""]
    lines += [f"- {status_line(s)}" for s in data["statuses"]] or ["None."]
    lines += ["", "## Base runs with an entry of each field", ""]
    lines += markdown_table(
        ["field", "runs"], [[f"`{f}`", str(n)] for f, n in data["coverage"].items()]
    )
    lines += ["", "## Stand-in values (runs)", ""]
    stand = data["stand_ins"]
    keys = sorted(set(stand["base"]) | set(stand["head"]))
    lines += markdown_table(
        ["property=value", "base", "head"],
        [
            [f"`{key}`", str(stand["base"][key]), str(stand["head"][key])]
            for key in keys
        ],
    )
    lines += [""] + _sections(found)
    return "\n".join(lines).rstrip("\n") + "\n"


def findings_jsonl(found: list[Finding]) -> str:
    """The findings as JSON lines (keys sorted, ASCII)."""
    return "".join(json.dumps(f._asdict(), sort_keys=True) + "\n" for f in found)


def sweep(args: argparse.Namespace, run_trees: RunTrees) -> int:
    """Run the project sweep of *args* with *run_trees*; return the exit
    status."""
    corpus_root = args.corpus_root.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out.resolve()
    scratch = args.scratch_inputs.resolve() if args.scratch_inputs else None
    cases = build_corpus(corpus_root, scratch)
    runs = plan(cases, args.only or ["*"], CONFIGS)
    setting = Setting(
        out, scratch or out, corpus_root, args.jobs, args.timeout, False, CONFIGS
    )
    pitloom, results = run_trees((args.base, args.head), runs, setting)
    expected = {item[2]: item[0].exit_code for item in runs}
    statuses = run_statuses(results, expected)
    base, head = _views(results["base"]), _views(results["head"])
    found = _classify(base, head)
    data = {
        "found": found,
        "pitloom": pitloom,
        "inputs": len({item[0].id for item in runs}),
        "runs": len(runs),
        "statuses": statuses,
        "coverage": _coverage(base),
        "stand_ins": {"base": _stand_ins(base), "head": _stand_ins(head)},
    }
    (out / "summary.md").write_bytes(summary_markdown(data).encode("utf-8"))
    (out / "findings.jsonl").write_bytes(findings_jsonl(found).encode("ascii"))
    for line in stdout_lines(found):
        sys.stdout.write(line + "\n")
    return _verdict(args, data)


def _verdict(args: argparse.Namespace, data: dict[str, Any]) -> int:
    for status in data["statuses"]:
        level = "INFO" if status.as_expected else "ERROR"
        sys.stderr.write(f"{level}: {status_line(status)}\n")
    gaps = [fld for fld, n in data["coverage"].items() if not n]
    for fld in gaps:
        sys.stderr.write(f"WARNING: no base run has an entry of {fld}\n")
    unexplained = sum(1 for f in data["found"] if f.cls == UNEXPLAINED)
    sys.stderr.write(
        f"INFO: inputs={data['inputs']} runs={data['runs']} "
        f"differences={len(data['found'])} unexplained={unexplained}\n"
    )
    if any(not s.as_expected for s in data["statuses"]) or (gaps and not args.only):
        return k.EXIT_FAILED
    return k.EXIT_DIFFERENT if unexplained else k.EXIT_SAME
