# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The dependency mode of the sweep (``--dependencies``).

Runs the project corpus (``_cs_project_corpus.py``: fixtures, the hook
route, ``loom env``) and the dependency scratch inputs of
``--scratch-inputs`` under the four provenance settings through both
trees, reads every package of each SBOM (``_cs_deps_records.py``) and
classifies every base -> head difference (``_cs_deps_classify.py``).
Stdout: one ``CLASS=`` line for each class with a count, one
``LOST_INPUT=`` line for each run whose base had a dependency entry and
whose head has none, then one ``UNEXPLAINED=`` line for each difference
no class explains. Written to ``OUT``: ``summary.md`` and
``findings.jsonl``, and the saved files of each tree.

Exit status: 0 when nothing is unexplained and no input lost every
record, 1 when something is, 2 when a run did not end as its case
expects.

See also: ``working-docs/implementation/dependencies-sweep.md``.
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
from _cs_deps_classify import classify_run
from _cs_deps_records import SbomView, read_sbom_view
from _cs_deps_rules import (
    CLASSES,
    DROPPED,
    SHORT_FORM,
    UNEXPLAINED,
    VERSION_GONE,
    Finding,
)
from _cs_diff import run_statuses
from _cs_facts import usable_sbom
from _cs_project_corpus import CONFIGS, build_corpus, offline_case
from _cs_report import markdown_table, quote, status_line
from _cs_run import RunFiles, Setting, plan

__all__ = ["sweep"]

RunTrees = Callable[
    [tuple[Path, Path], list[tuple[Case, str, str]], Setting],
    tuple[dict[str, str], dict[str, dict[str, RunFiles]]],
]
#: The scratch inputs of this mode (``s1`` .. ``s4`` of the step 5 plan):
#: projects through ``project``, wheels through ``wheel``.
SCRATCH_PROJECTS = ("s1", "s1b", "s2")
SCRATCH_WHEELS = (
    "s4demo-1.0.0-py3-none-any.whl",
    "s5demo-1.0.0-py3-none-any.whl",
)
_REFERENCE = "annotation-full"


def _cases(root: Path, scratch: Path | None) -> list[Case]:
    cases = [c for c in build_corpus(root, None) if not c.id.startswith("scratch-")]
    if scratch is not None:
        for name in SCRATCH_PROJECTS:
            if (scratch / name).is_dir():
                cases.append(offline_case(f"scratch-{name}", "project", scratch / name))
        for name in SCRATCH_WHEELS:
            if (scratch / name).is_file():
                cases.append(offline_case(f"scratch-{name}", "wheel", scratch / name))
    return sorted(cases, key=lambda case: case.id)


def _views(runs: Mapping[str, RunFiles]) -> dict[str, SbomView]:
    out = {}
    for run, files in sorted(runs.items()):
        document = usable_sbom(files.sbom)
        if document is not None:
            out[run] = read_sbom_view(document)
    return out


def _dependency_entries(view: SbomView) -> int:
    """How many entries the dependency packages of *view* hold, and the
    main package's dependency entries."""
    count = 0
    for package in view.packages.values():
        fields = {f for _, f in package.statement} | {f for _, f in package.comment}
        if package.main:
            fields &= {
                "dependencies",
                "dependency",
                "locked_dependencies",
                "locked_dependency",
            }
        count += len(fields)
    return count


def _classify(base: dict[str, SbomView], head: dict[str, SbomView]) -> list[Finding]:
    found: list[Finding] = []
    for run in sorted(set(base) | set(head)):
        if run not in base or run not in head:
            side = "base" if run in base else "head"
            found.append(Finding(UNEXPLAINED, run, "-", f"SBOM on {side} only", "", ""))
            continue
        reference = head.get(f"{run.split('/', 1)[0]}/{_REFERENCE}")
        found.extend(classify_run(run, (base[run], head[run]), reference))
    return found


#: The classes a ruling stands behind: an input that lost every record by
#: these only is listed as ruled.
_RULED = frozenset({DROPPED, SHORT_FORM, VERSION_GONE})


def _lost(
    base: dict[str, SbomView], head: dict[str, SbomView], found: list[Finding]
) -> tuple[list[str], list[str]]:
    """The runs whose base held a dependency entry and whose head holds
    none: those whose every difference is of a ruled class, and the
    others."""
    ruled, other = [], []
    for run in sorted(set(base) & set(head)):
        if not _dependency_entries(base[run]) or _dependency_entries(head[run]):
            continue
        classes = {f.cls for f in found if f.run == run}
        (ruled if classes <= _RULED else other).append(run)
    return ruled, other


def stdout_lines(found: list[Finding], lost: list[str], ruled: list[str]) -> list[str]:
    counts = Counter(f.cls for f in found)
    lines = [f"CLASS={c} COUNT={counts[c]}" for c in CLASSES if counts[c]]
    lines += [f"LOST_INPUT={run} RULED=yes" for run in ruled]
    lines += [f"LOST_INPUT={run} RULED=no" for run in lost]
    lines += [
        f"UNEXPLAINED={f.run} FIELD={quote(f.field)} DETAIL={quote(f.detail)}"
        for f in found
        if f.cls == UNEXPLAINED
    ]
    return lines


def summary_markdown(data: dict[str, Any]) -> str:
    found: list[Finding] = data["found"]
    unexplained = [f for f in found if f.cls == UNEXPLAINED]
    lines = ["# Dependency sweep", "", f"Unexplained: {len(unexplained)}", ""]
    lines += [f"- {label}: `{path}`" for label, path in sorted(data["pitloom"].items())]
    lines += ["", f"Inputs: {data['inputs']}; runs per tree: {data['runs']}", ""]
    lines += ["## Runs not clean", ""]
    lines += [f"- {status_line(s)}" for s in data["statuses"]] or ["None."]
    lines += ["", "## Inputs that lost every record", ""]
    lines += [f"- `{run}`: not by a ruling" for run in data["lost"]]
    lines += [
        f"- `{run}`: by rulings only (every difference {', '.join(sorted(_RULED))})"
        for run in data["ruled"]
    ] or ["None."]
    by_class = Counter(f.cls for f in found)
    lines += ["", "## Differences by class", ""]
    lines += markdown_table(
        ["class", "count"], [[c, str(by_class[c])] for c in CLASSES]
    )
    by_field = Counter(
        (f.cls, f.field, f.detail) for f in found if f.cls != UNEXPLAINED
    )
    lines += ["", "## By class, field and detail", ""]
    lines += markdown_table(
        ["class", "field", "detail", "count"],
        [[c, f"`{fl}`", d, str(n)] for (c, fl, d), n in sorted(by_field.items())],
    )
    lines += ["", f"## {UNEXPLAINED}", ""]
    lines += [
        f"- `{f.run}` `{f.field}` {f.detail}: base `{f.base}`, head `{f.head}`"
        for f in unexplained
    ] or ["None."]
    return "\n".join(lines).rstrip("\n") + "\n"


def sweep(args: argparse.Namespace, run_trees: RunTrees) -> int:
    """Run the dependency sweep of *args* with *run_trees*; return the exit
    status."""
    corpus_root = args.corpus_root.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out.resolve()
    scratch = args.scratch_inputs.resolve() if args.scratch_inputs else None
    runs = plan(_cases(corpus_root, scratch), args.only or ["*"], CONFIGS)
    setting = Setting(
        out, scratch or out, corpus_root, args.jobs, args.timeout, False, CONFIGS
    )
    pitloom, results = run_trees((args.base, args.head), runs, setting)
    expected = {item[2]: item[0].exit_code for item in runs}
    statuses = run_statuses(results, expected)
    base, head = _views(results["base"]), _views(results["head"])
    found = _classify(base, head)
    ruled, lost = _lost(base, head, found)
    data = {
        "found": found,
        "lost": lost,
        "ruled": ruled,
        "pitloom": pitloom,
        "inputs": len({item[0].id for item in runs}),
        "runs": len(runs),
        "statuses": statuses,
    }
    (out / "summary.md").write_bytes(summary_markdown(data).encode("utf-8"))
    (out / "findings.jsonl").write_bytes(
        "".join(json.dumps(f._asdict(), sort_keys=True) + "\n" for f in found).encode(
            "ascii"
        )
    )
    for line in stdout_lines(found, lost, ruled):
        sys.stdout.write(line + "\n")
    for status in statuses:
        level = "INFO" if status.as_expected else "ERROR"
        sys.stderr.write(f"{level}: {status_line(status)}\n")
    sys.stderr.write(
        f"INFO: inputs={data['inputs']} runs={data['runs']} "
        f"differences={len(found)} unexplained="
        f"{sum(f.cls == UNEXPLAINED for f in found)} lost={len(lost)}"
        f" lost_by_ruling={len(ruled)}\n"
    )
    if any(not s.as_expected for s in statuses):
        return k.EXIT_FAILED
    unexplained = any(f.cls == UNEXPLAINED for f in found)
    return k.EXIT_DIFFERENT if unexplained or lost else k.EXIT_SAME
