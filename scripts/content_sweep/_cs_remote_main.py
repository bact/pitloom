# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The remote-route mode of the sweep (``--remote``).

Starts the loopback servers (``_cs_remote_fake.py``), runs the remote
corpus (``_cs_remote_corpus.py``) under each of the four provenance
settings through both trees, reads every record of each run
(``_cs_remote_records.py``) and classifies every base -> head difference
(``_cs_remote_classify.py``). No run may connect off ``127.0.0.1``: one
that tries fails the sweep. Stdout: one ``CLASS=`` line for each class
with a count, then one ``UNEXPLAINED=`` line for each difference no class
explains, then one ``LOST=`` line for each run whose head holds no
provenance entry where the base held one. Written to ``OUT``:
``summary.md`` and ``findings.jsonl``, and one folder of the saved files
for each tree.

Exit status: 0 when nothing is unexplained, 1 when something is, 2 when a
run did not end as its case expects.

See also: ``__main__.py`` (the tool), ``_cs_project_main.py`` (the mode
this one follows), ``working-docs/implementation/remote-routes-sweep.md``.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import _cs_constants as k
from _cs_diff import run_statuses
from _cs_project_main import RunTrees, findings_jsonl, stdout_lines
from _cs_project_rules import UNEXPLAINED, Finding
from _cs_remote_classify import classify_run, entry_count
from _cs_remote_corpus import CONFIGS, GIT_SKIPPED, build_corpus
from _cs_remote_fake import serving_corpus
from _cs_remote_records import Key, run_records
from _cs_remote_rules import CLASSES
from _cs_report import markdown_table, status_line
from _cs_run import RunFiles, Setting, plan

__all__ = ["sweep"]

_REFERENCE = "annotation-full"
Records = dict[Key, str]


def _records(runs: Mapping[str, RunFiles]) -> dict[str, Records]:
    return {run: run_records(files) for run, files in sorted(runs.items())}


def _input(run: str) -> str:
    return run.split("/", 1)[0]


def classify(base: dict[str, Records], head: dict[str, Records]) -> list[Finding]:
    """Every classified difference of each run of both sides; a run of
    one side only is unexplained."""
    found: list[Finding] = []
    for run in sorted(set(base) | set(head)):
        if run not in base or run not in head:
            side = "base" if run in base else "head"
            found.append(Finding(UNEXPLAINED, run, "-", f"run on {side} only", "", ""))
            continue
        name = f"{_input(run)}/{_REFERENCE}"
        reference = None if run == name else head.get(name)
        found.extend(classify_run(run, (base[run], head[run]), reference))
    return found


def lost_runs(base: dict[str, Records], head: dict[str, Records]) -> list[str]:
    """The runs whose base holds a provenance entry and whose head holds
    none, sorted."""
    return sorted(
        run
        for run, records in base.items()
        if entry_count(records) and not entry_count(head.get(run, {}))
    )


def data_lines(found: list[Finding], lost: list[str]) -> list[str]:
    """The data lines of stdout."""
    return stdout_lines(found, CLASSES) + [f"LOST={run}" for run in lost]


def _sections(found: list[Finding]) -> list[str]:
    by_class = Counter(f.cls for f in found)
    lines = ["## Differences by class", ""]
    lines += markdown_table(
        ["class", "count"], [[c, str(by_class[c])] for c in CLASSES]
    )
    by_field = Counter((f.cls, f.field) for f in found)
    lines += ["", "## By class and entry", ""]
    lines += markdown_table(
        ["class", "entry", "count"],
        [
            [c, f"`{fld}`", str(n)]
            for (c, fld), n in sorted(
                by_field.items(), key=lambda item: (CLASSES.index(item[0][0]), item)
            )
        ],
    )
    per_input: dict[str, Counter[str]] = {}
    for f in found:
        per_input.setdefault(_input(f.run), Counter())[f.cls] += 1
    used = [c for c in CLASSES if by_class[c] or c == UNEXPLAINED]
    lines += ["", "## By input", ""]
    lines += markdown_table(
        ["input", *used],
        [
            [f"`{name}`", *(str(per_input[name][c]) for c in used)]
            for name in sorted(per_input)
        ],
    )
    lines += ["", f"## {UNEXPLAINED}", ""]
    lines += [
        f"- `{f.run}` `{f.field}` {f.detail}: base `{f.base}`, head `{f.head}`"
        for f in found
        if f.cls == UNEXPLAINED
    ] or ["None."]
    return lines


def summary_markdown(data: dict[str, Any]) -> str:
    """The Markdown summary of a remote-route sweep."""
    found: list[Finding] = data["found"]
    unexplained = sum(1 for f in found if f.cls == UNEXPLAINED)
    lines = ["# Remote-route sweep", "", f"Unexplained: {unexplained}", ""]
    lines += [f"- {label}: `{path}`" for label, path in sorted(data["pitloom"].items())]
    lines += ["", f"Inputs: {data['inputs']}; runs per tree: {data['runs']}", ""]
    lines += ["## Inputs left out", ""]
    lines += [f"- {text}" for text in data["skipped"]] or ["None."]
    lines += ["", "## Runs not clean", ""]
    lines += [f"- {status_line(s)}" for s in data["statuses"]] or ["None."]
    lines += [""] + _sections(found)
    lines += ["", "## Runs that lost every provenance entry", ""]
    lines += [f"- `{run}`" for run in data["lost"]] or ["None."]
    return "\n".join(lines).rstrip("\n") + "\n"


def sweep(args: argparse.Namespace, run_trees: RunTrees) -> int:
    """Run the remote-route sweep of *args* with *run_trees*; return the
    exit status."""
    corpus_root = args.corpus_root.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out.resolve()
    # The servers stop before the folder of their repositories goes.
    with tempfile.TemporaryDirectory(prefix="content-sweep-") as stage:
        with serving_corpus(Path(stage)) as servers:
            cases = build_corpus(servers.git)
            runs = plan(cases, args.only or ["*"], CONFIGS)
            setting = Setting(
                out, out, corpus_root, args.jobs, args.timeout, False, CONFIGS, servers
            )
            pitloom, results = run_trees((args.base, args.head), runs, setting)
    expected = {item[2]: item[0].exit_code for item in runs}
    base, head = _records(results["base"]), _records(results["head"])
    found = classify(base, head)
    data: dict[str, Any] = {
        "found": found,
        "pitloom": pitloom,
        "inputs": len({item[0].id for item in runs}),
        "runs": len(runs),
        "statuses": run_statuses(results, expected),
        "skipped": [] if servers.git else [f"`git-*`: {GIT_SKIPPED}"],
        "lost": lost_runs(base, head),
    }
    (out / "summary.md").write_bytes(summary_markdown(data).encode("utf-8"))
    (out / "findings.jsonl").write_bytes(findings_jsonl(found).encode("ascii"))
    for line in data_lines(found, data["lost"]):
        sys.stdout.write(line + "\n")
    return _verdict(data)


def _verdict(data: dict[str, Any]) -> int:
    for status in data["statuses"]:
        level = "INFO" if status.as_expected else "ERROR"
        sys.stderr.write(f"{level}: {status_line(status)}\n")
    for text in data["skipped"]:
        sys.stderr.write(f"WARNING: left out: {text}\n")
    unexplained = sum(1 for f in data["found"] if f.cls == UNEXPLAINED)
    sys.stderr.write(
        f"INFO: inputs={data['inputs']} runs={data['runs']} "
        f"differences={len(data['found'])} unexplained={unexplained} "
        f"lost={len(data['lost'])}\n"
    )
    if any(not s.as_expected for s in data["statuses"]):
        return k.EXIT_FAILED
    return k.EXIT_DIFFERENT if unexplained else k.EXIT_SAME
