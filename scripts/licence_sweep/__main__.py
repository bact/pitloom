# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Sweep a fixed licence corpus through one or two source trees and list
every licence fact that moves.

The corpus: the licence files of the test fixtures, of the installed
distributions and of the sdist fixtures (file level), and the SBOMs of
the fixture projects, the project folders of ``real-world-extras`` and
``real-world-locks``, the sdists, built cases (each a project and a
wheel), one model folder and the installed environment (element level).
Each tree runs in its own processes, ``PYTHONPATH`` pinned to its
``src``; no network, the creation time pinned.

Usage::

    python scripts/licence_sweep --out OUT                  # this tree
    python scripts/licence_sweep --base MAIN --head TREE --out OUT
    python scripts/licence_sweep --out OUT --manifest OLD/manifest.jsonl
    python scripts/licence_sweep --out OUT --only 'case-*' --files 'probe/*'
    python scripts/licence_sweep --base MAIN --head TREE --out OUT \\
        --only 'typed:*' --files none                # the typed trial alone

Written to ``OUT``: ``manifest.jsonl`` (the corpus), ``base.jsonl`` and
``head.jsonl`` (the records), ``counters.json`` and ``counters.txt``
(the base tree's counters), ``typed.json`` and ``typed.txt`` (what the
typed licence modules conclude over the installed distributions and
the sdist roots, in each tree) and with two trees ``diff.json`` and
``diff.txt`` (every record that moved, by kind of move, counts on top;
``sbom bytes changed`` is any move of a document's bytes, a licence
fact or not).
The same trees and corpus write the same bytes. Stdout is ``KEY=VALUE``
lines. Exit status: 1 when the sweep itself fails, or an element that had
a licence in ``--base`` has none in ``--head`` (``LICENCES_LOST``; the
results are written first), else 0, whatever moved.

It uses the interpreter running it for both trees: use the checkout's
environment (``.venv/bin/python``) with the licence database built
(``licenseid update --source packaged``).

See also: ``working-docs/implementation/licence-sweep.md`` (a baseline
and how to read it), ``tests/scripts/test_licence_sweep.py``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from _sweep_corpus import (
    collect,
    compare_manifests,
    corpus_digest,
    kind_digests,
    manifest_lines,
    read_manifest,
    skipped_lines,
)
from _sweep_counters import counters
from _sweep_diff import diff_records, lost_licences, render_diff
from _sweep_lines import line_trials
from _sweep_probes import PROBES
from _sweep_report import render_counters
from _sweep_run import Plan, SweepError, Tree, sweep_tree, write_records
from _sweep_search import search_trial
from _sweep_stated import stated_trials
from _sweep_typed_report import (
    render_typed,
    typed_report,
    typed_summary,
    typed_trials,
    unread_warnings,
)
from _sweep_wheels import wheel_trials

REPO_ROOT = Path(__file__).resolve().parents[2]


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="licence_sweep",
        description=(__doc__ or "").split("\n\n", maxsplit=1)[0],
    )
    parser.add_argument(
        "--base", type=Path, default=REPO_ROOT, help="the tree to sweep (default: this)"
    )
    parser.add_argument("--head", type=Path, help="a second tree, compared with --base")
    parser.add_argument(
        "--out", type=Path, required=True, help="folder for the results"
    )
    parser.add_argument(
        "--corpus-root",
        type=Path,
        default=REPO_ROOT,
        help="the checkout whose tests/fixtures are the corpus (default: this)",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        help="an earlier manifest.jsonl to compare the corpus to",
    )
    parser.add_argument("-j", "--jobs", type=int, default=4, help="processes at once")
    parser.add_argument(
        "--only",
        action="append",
        help=(
            "sweep only the targets, and the typed elements (typed:dist:<name> "
            "<version>, typed:sdist:<path>), whose label matches this glob "
            "(repeatable)"
        ),
    )
    parser.add_argument(
        "--files", default="*", help="read only the licence files matching this glob"
    )
    return parser.parse_args(argv)


def _write_text(path: Path, text: str) -> None:
    path.write_bytes(text.encode("utf-8"))


def _write_json(path: Path, value: Any) -> None:
    _write_text(path, json.dumps(value, indent=1, sort_keys=True) + "\n")


def _say(**pairs: object) -> None:
    print(" ".join(f"{key.upper()}={value}" for key, value in pairs.items()))


def _corpus(args: argparse.Namespace) -> None:
    found = collect(args.corpus_root.resolve(), PROBES)
    lines = manifest_lines(entry for entry, _ in found)
    _write_text(args.out / "manifest.jsonl", "\n".join(lines) + "\n")
    skipped = skipped_lines(lines)
    _say(
        corpus_files=len(lines),
        corpus_skipped=len(skipped),
        corpus_digest=corpus_digest(lines),
    )
    for line in skipped:
        print(f"WARNING: not read, {line}", file=sys.stderr)
    for kind, (count, digest) in kind_digests(lines).items():
        _say(corpus_kind=kind, files=count, digest=digest)
    if args.manifest is not None:
        moved = compare_manifests(read_manifest(args.manifest), lines)
        _say(
            corpus_same=str(not any(moved.values())).lower(),
            **{key: len(paths) for key, paths in moved.items()},
        )
        _write_json(args.out / "manifest-diff.json", moved)


def _typed(args: argparse.Namespace, swept: dict[str, list[Any]]) -> None:
    """Write what the typed licence modules conclude in each tree."""
    report = typed_report(swept)
    _write_json(args.out / "typed.json", report)
    metas = {label: records[0] for label, records in swept.items()}
    _write_text(args.out / "typed.txt", render_typed(report, metas))
    for label, records in swept.items():
        for kind in report:
            found = typed_summary(records, kind)
            _say(
                tree=label,
                typed=kind,
                elements=found["elements"],
                concluded=found["concluded"],
                skipped=len(found["skipped"]),
            )
    for line in unread_warnings(report):
        print(line, file=sys.stderr)


def _sweep(args: argparse.Namespace, work: Path) -> None:
    trees = [Tree("base", args.base.resolve())]
    if args.head is not None:
        trees.append(Tree("head", args.head.resolve()))
    only = tuple(args.only or ["*"])
    plan = Plan(args.corpus_root.resolve(), only, args.files, args.jobs)
    swept = {}
    for tree in trees:
        if not (tree.root / "src" / "pitloom").is_dir():
            raise SweepError(f"{tree.label}: no src/pitloom under {tree.root}")
        records = sweep_tree(tree, plan, work / tree.label)
        write_records(args.out / f"{tree.label}.jsonl", records)
        swept[tree.label] = records
        _say(
            tree=tree.label, records=len(records), pitloom=records[0]["pitloom_version"]
        )
    base = swept["base"]
    found = counters(base)
    found["trials"].update(wheel_trials(base))
    found["trials"].update(line_trials(base))
    found["trials"].update(stated_trials(base))
    found["trials"].update(typed_trials(base))
    name = "the search for the next licence file (open decision 6)"
    found["trials"][name] = search_trial(r for r in base if r["record"] == "file")
    _write_json(args.out / "counters.json", found)
    _write_text(args.out / "counters.txt", render_counters(found, base[0]))
    for name, rows in found["lists"].items():
        _say(count=len(rows), counter=name)
    _typed(args, swept)
    if "head" in swept:
        moves = diff_records(base, swept["head"])
        _write_json(args.out / "diff.json", moves)
        _write_text(
            args.out / "diff.txt", render_diff(moves, base[0], swept["head"][0])
        )
        for kind, moved in moves.items():
            _say(count=len(moved), move=kind)
        _say(moves=sum(len(moved) for moved in moves.values()))
        lost = lost_licences(base, swept["head"])
        _say(licences_lost=len(lost))
        if lost:
            raise SweepError(f"no licence is left on: {', '.join(lost)}")


def main(argv: list[str] | None = None) -> int:
    """Run the sweep; see the module docstring."""
    args = _parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="licence-sweep-"))
    try:
        _corpus(args)
        _sweep(args, work)
    except SweepError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
