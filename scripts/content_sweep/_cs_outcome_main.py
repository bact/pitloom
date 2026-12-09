# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The outcome sweep (``python scripts/content_sweep --outcome``): every
case of ``_cs_outcome_cases.py`` run under the base and the head, in both
provenance formats, and each record that differs put in a class.

A run is one case in one format (``<case>/<format>``), in a process of its
own, in the same folder for both trees (moved aside between them), the
network blocked. Written to ``OUT``: ``summary.md``, ``findings.jsonl``
and, under ``base`` and ``head``, each run's ``sbom.json`` and
``stderr.txt``. Stdout is one ``CHANGE=<class> RUN= KEY= BASE= HEAD=`` line
per record that differs (the two texts are JSON, last); counts go to
stderr as ``INFO:``.

Exit status: 0 when no difference is ``unexplained`` and no input lost
every record; 1 when one is or did; 2 on a run that cannot be made, a
``--only`` pattern that matches no run, or (without ``--only``) a class
with no difference at all or a limit or failure case with no source
outcome on the head: a sweep proves only what it recorded.

What it does not prove is said in the summary (:data:`NOT_PROVED`).

See also: ``_cs_outcome_read.py``, ``_cs_outcome_classes.py``.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import shutil
import subprocess  # nosec B404
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

import _cs_constants as k
from _cs_outcome_cases import CASES
from _cs_outcome_classes import RULINGS, UNEXPLAINED, classify
from _cs_outcome_read import records, stderr_records
from _cs_run import preflight
from _sweep_run import SweepError, Tree, child_env

__all__ = [
    "FORMATS",
    "Finding",
    "NOT_PROVED",
    "compare",
    "flag",
    "lost_inputs",
    "sweep",
]

HERE = Path(__file__).resolve().parent
FORMATS = ("annotation", "comment")
_DETAIL = "full"
_SBOM = "sbom.json"
_OUTCOME_GROUPS = ("M", "F", "E", "other")
#: The record keys that are provenance: an input with none left lost all.
_RECORDS = ("entry/", "outcome/")

NOT_PROVED = (
    "a limit reached at its real value (each limit case lowers the limit in "
    "process and reads a small file; the Note it prints is the lowered one)",
    "the limits and failures with no case: the two decimal limits of M7, "
    "the nesting bound of F10, a missing or unusable library, an I/O error "
    "during the read",
    "the routes that are not `loom model` on one local file (a project "
    "scan, a wheel, a Git URL, the Hub, the hook, the library): the unit "
    "tests hold them",
    "Windows and macOS: the sweep was run on Linux only",
    "any record of a field no case reaches",
)


class Finding(NamedTuple):
    """One record that differs between the trees: the *run* and the
    *group* of its case, the record's *key*, its class *cls* and its text
    on each side (``None``: no such record)."""

    run: str
    group: str
    key: str
    cls: str
    base: str | None
    head: str | None


def plan(only: list[str]) -> list[tuple[str, str, str]]:
    """The runs whose name matches one of *only*: (case, format, run).

    Raises:
        SweepError: a pattern matches no run.
    """
    every = [(case, fmt, f"{case}/{fmt}") for case in CASES for fmt in FORMATS]
    dead = [p for p in only if not any(fnmatch.fnmatchcase(r[2], p) for r in every)]
    if dead:
        raise SweepError("--only: no run matches " + ", ".join(map(repr, dead)))
    return [r for r in every if any(fnmatch.fnmatchcase(r[2], p) for p in only)]


def flag(parser: argparse.ArgumentParser) -> None:
    """Add ``--outcome``, the flag of this mode, to the sweep's *parser*."""
    parser.add_argument(
        "--outcome",
        action="store_true",
        help="the outcome sweep (the model readers' limits and failures) instead",
    )


def _child(
    command: list[str], env: dict[str, str], work: Path, timeout: float
) -> tuple[int | None, bytes]:
    """Run *command* in *work*; its exit status (``None``: it did not end
    in *timeout* seconds) and what it wrote to stderr."""
    try:
        done = subprocess.run(  # nosec B603
            command,
            env=env,
            cwd=work,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, b""
    return done.returncode, done.stderr


def run_one(
    tree: Tree, item: tuple[str, str, str], out: Path, setting: tuple[Path, float]
) -> dict[str, str]:
    """Run one *item* under *tree*; return its records. *setting*: the
    corpus root and the seconds a run may take."""
    case, fmt, run = item
    corpus_root, timeout = setting
    work = out / "work" / run.replace("/", ".")
    work.mkdir(parents=True)
    command = [sys.executable, str(HERE / "_cs_outcome_driver.py")]
    command += [str(corpus_root), case, fmt, _DETAIL, k.EPOCH]
    exit_code, stderr = _child(
        command, child_env(tree, work / "net.log"), work, timeout
    )
    (work / "stderr.txt").write_bytes(stderr)
    sbom = work / _SBOM
    found = records(sbom.read_bytes() if sbom.is_file() else None, exit_code)
    masks = [
        (spelling, name)
        for folder, name in ((work, "<work>"), (corpus_root, "<corpus>"))
        for spelling in (str(folder), folder.as_posix())
    ]
    found.update(stderr_records(stderr.decode("utf-8", "replace"), masks))
    net = work / "net.log"
    if net.is_file() and net.stat().st_size:
        found["network"] = net.read_text(encoding="utf-8", errors="replace")
    (out / tree.label).mkdir(parents=True, exist_ok=True)
    shutil.move(str(work), str(out / tree.label / work.name))
    return found


def compare(
    run: str, group: str, base: dict[str, str], head: dict[str, str]
) -> list[Finding]:
    """Every record of *run* that differs, classified, by key; a limit or
    failure case with no source outcome on the head is one more, keyed
    ``outcome/none``."""
    found = [
        Finding(
            run,
            group,
            key,
            classify(group, key, base.get(key), head.get(key)),
            base.get(key),
            head.get(key),
        )
        for key in sorted(set(base) | set(head))
        if base.get(key) != head.get(key)
    ]
    recorded = any(key.startswith("outcome/") for key in head)
    if group in _OUTCOME_GROUPS and not recorded:
        found.append(Finding(run, group, "outcome/none", UNEXPLAINED, None, None))
    return found


def lost_inputs(
    base: dict[str, dict[str, str]], head: dict[str, dict[str, str]]
) -> list[str]:
    """The runs that had a provenance record on the base and have none on
    the head."""

    def count(found: dict[str, str]) -> int:
        return sum(1 for key in found if key.startswith(_RECORDS))

    return sorted(run for run in base if count(base[run]) and not count(head[run]))


def _text(value: str | None) -> str:
    return json.dumps(value, ensure_ascii=True)


def stdout_lines(findings: list[Finding]) -> list[str]:
    """The data lines: one per finding."""
    return [
        f"CHANGE={f.cls} RUN={f.run} KEY={json.dumps(f.key)} "
        f"BASE={_text(f.base)} HEAD={_text(f.head)}"
        for f in findings
    ]


def summary_markdown(
    findings: list[Finding], lost: list[str], groups: dict[str, int]
) -> str:
    """The summary page: the classes, the runs by group of their case
    (*groups*: the runs of each), what is not proved."""
    lines = ["# Outcome sweep", ""]
    lines.append(
        f"{sum(groups.values())} runs on each tree; "
        f"{len(findings)} records differ; {len(lost)} inputs lost every record."
    )
    lines += ["", "| Class | Records | Runs | Ruling |", "| --- | --- | --- | --- |"]
    for cls in (*RULINGS, UNEXPLAINED):
        mine = [f for f in findings if f.cls == cls]
        runs = len({f.run for f in mine})
        lines.append(f"| `{cls}` | {len(mine)} | {runs} | {RULINGS.get(cls, '')} |")
    lines += ["", "| Group | Runs | Records that differ | Unexplained |"]
    lines.append("| --- | --- | --- | --- |")
    for group, count in sorted(groups.items()):
        mine = [f for f in findings if f.group == group]
        odd = sum(1 for f in mine if f.cls == UNEXPLAINED)
        lines.append(f"| {group} | {count} | {len(mine)} | {odd} |")
    lines += ["", "## Inputs that lost every record", ""]
    lines += [f"- `{run}`" for run in lost] or ["None."]
    lines += ["", "## Unexplained", ""]
    odd_lines = [
        f"- `{f.run}` `{f.key}`: {_text(f.base)} -> {_text(f.head)}"
        for f in findings
        if f.cls == UNEXPLAINED
    ]
    lines += odd_lines or ["None."]
    lines += ["", "## Not proved by this sweep", ""]
    lines += [f"- {text}" for text in NOT_PROVED]
    return "\n".join(lines) + "\n"


def _run_tree(
    label: str, root: Path, runs: list[tuple[str, str, str]], args: argparse.Namespace
) -> dict[str, dict[str, str]]:
    out = args.out.resolve()
    tree = Tree(label, root.resolve())
    preflight(tree, out)
    setting = (args.corpus_root.resolve(), float(args.timeout))
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        found = pool.map(lambda item: run_one(tree, item, out, setting), runs)
        return {item[2]: result for item, result in zip(runs, found, strict=True)}


def _vacuous(findings: list[Finding], whole: bool) -> list[str]:
    """What the sweep did not record, so cannot prove: with the whole
    corpus, each class with no difference."""
    if not whole:
        return []
    seen = {f.cls for f in findings}
    return [cls for cls in RULINGS if cls not in seen]


def _write_report(
    out: Path,
    runs: list[tuple[str, str, str]],
    findings: list[Finding],
    lost: list[str],
) -> None:
    """Write the summary page and the findings of *runs* under *out*."""
    groups: dict[str, int] = {}
    for case, _fmt, _run in runs:
        groups[CASES[case].group] = groups.get(CASES[case].group, 0) + 1
    page = summary_markdown(findings, lost, groups)
    (out / "summary.md").write_bytes(page.encode("utf-8"))
    rows = "".join(json.dumps(f._asdict(), sort_keys=True) + "\n" for f in findings)
    (out / "findings.jsonl").write_bytes(rows.encode("ascii"))


def sweep(args: argparse.Namespace, _run_trees: object = None) -> int:
    """Run the outcome sweep of *args*; return the exit status. The second
    argument, the other modes' runner, is not used: this mode runs its own."""
    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out.resolve()
    runs = plan(args.only or ["*"])
    base = _run_tree("base", args.base, runs, args)
    head = _run_tree("head", args.head, runs, args)
    findings = [
        finding
        for case, _fmt, run in runs
        for finding in compare(run, CASES[case].group, base[run], head[run])
    ]
    lost = lost_inputs(base, head)
    _write_report(out, runs, findings, lost)
    for line in stdout_lines(findings):
        sys.stdout.write(line + "\n")
    odd = sum(1 for f in findings if f.cls == UNEXPLAINED)
    sys.stderr.write(
        f"INFO: {len(runs)} runs, {len(findings)} records differ, "
        f"{odd} unexplained, {len(lost)} inputs lost every record\n"
    )
    for run in lost:
        sys.stderr.write(f"ERROR: {run}: lost every record\n")
    empty = _vacuous(findings, not args.only)
    for cls in empty:
        sys.stderr.write(f"ERROR: no difference of the class {cls}: not proved\n")
    if empty:
        return k.EXIT_FAILED
    return k.EXIT_DIFFERENT if odd or lost else k.EXIT_SAME
