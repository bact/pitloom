# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a release changes for its users: every kind of difference in SBOM
content, exit status and message between a released version and a commit.

Usage, from the repository's root::

    python scripts/release_sweep --base v0.25.2 --head HEAD --out OUT \\
        --report working-docs/implementation/release-0-26-0-sweep.md

``--base`` and ``--head`` are commits: their ``src`` is taken from Git, never
from the working tree. The corpus, the rules (``_rs_rules.py``: the pull
request and the change log line of each kind) and the change log are those of
the checkout of this script. ``--trace`` also finds, by bisection, the pull
request of each kind no rule names. ``--report`` rewrites the part of the
file between its two marks. ``--again`` runs nothing: it reports on what a
run before it left in ``--out``, after a change of the rules.

Stdout: a line ``PR=<n or -> KIND=<kind>`` for each kind no rule names.
``OUT`` (empty or absent): ``kinds.jsonl``, ``differences.jsonl``,
``sweep.json``, ``report.md`` and the files of every run. Exit status: 0 every
kind has a rule and no rule is stale (``WARNING:`` lines say which are); 1 not
so; 2 the sweep could not be made.

See also: ``_rs_corpus.py`` (what is run), ``_rs_read.py`` (what is read),
``scripts/content_sweep`` (the machinery reused).
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess  # nosec B404
import sys
import tarfile
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path[:0] = [
    str(HERE),
    str(HERE.parent / "content_sweep"),
    str(HERE.parent / "licence_sweep"),
    str(REPO_ROOT),
]

# pylint: disable=wrong-import-position
from _rs_corpus import Corpus, serving  # noqa: E402
from _rs_diff import Difference, differences  # noqa: E402
from _rs_report import Sweep, report, stale_rules, write_report  # noqa: E402
from _rs_rules import rule_of  # noqa: E402
from _rs_trace import Tracer  # noqa: E402
from _sweep_run import SweepError  # noqa: E402

# pylint: enable=wrong-import-position


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="release_sweep", description="What a release changes, by kind."
    )
    parser.add_argument("--base", default="", metavar="COMMIT")
    parser.add_argument("--head", default="HEAD", metavar="COMMIT")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--report", type=Path, default=None, metavar="FILE")
    parser.add_argument("--only", action="append", default=None, metavar="GLOB")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument(
        "--again",
        action="store_true",
        help="run nothing: report on the differences saved in --out",
    )
    return parser


def _source(commit: str, folder: Path) -> str:
    """Put the ``src`` of *commit* in *folder*; return its full id."""
    name = f"{commit}^{{commit}}"
    git = ["git", "-C", str(REPO_ROOT)]
    said = subprocess.run(  # nosec B603
        [*git, "rev-parse", name], check=True, capture_output=True
    )
    raw = subprocess.run(  # nosec B603
        [*git, "archive", "--format=tar", name, "src"], check=True, capture_output=True
    )
    with tarfile.open(fileobj=io.BytesIO(raw.stdout)) as archive:
        archive.extractall(folder, filter="data")  # nosec B202
    return said.stdout.decode().strip()


def _chosen(kinds: dict[str, list[Difference]]) -> dict[str, Difference]:
    """One difference a kind: of the run that shows the most kinds, so that
    few runs are bisected."""
    weight: defaultdict[str, int] = defaultdict(int)
    for found in kinds.values():
        for run in {one.run for one in found}:
            weight[run] += 1
    return {
        kind: min(found, key=lambda one: (-weight[one.run], one.run))
        for kind, found in kinds.items()
    }


def _sweep(corpus: Corpus, args: argparse.Namespace, out: Path) -> Sweep:
    commits = tuple(
        _source(c, out / n) for n, c in (("b", args.base), ("h", args.head))
    )
    base = corpus.run("base", out / "b")
    head = corpus.run("head", out / "h")
    kinds: defaultdict[str, list[Difference]] = defaultdict(list)
    for run in corpus.ids:
        for one in differences(run, base[run], head[run]):
            kinds[one.kind].append(one)
    crashed = sorted(
        f"{side} {run}"
        for side, runs in (("base", base), ("head", head))
        for run, gave in runs.items()
        if "\nTraceback (most recent call last):" in f"\n{gave.stderr}"
    )
    if crashed:
        raise SweepError(f"runs that ended in a traceback: {', '.join(crashed)}")
    found = dict(sorted(kinds.items()))
    pulls: dict[str, int] = {}
    if args.trace:
        open_ = {k: v for k, v in found.items() if rule_of(k) is None}
        if open_:
            tracer = Tracer(REPO_ROOT, (args.base, args.head), corpus, base)
            pulls = tracer.trace(_chosen(open_))
    return Sweep(
        (args.base, commits[0]), (args.head, commits[1]), corpus.ids, found, pulls
    )


def _saved(out: Path) -> Sweep:
    """The sweep a run before this one saved in *out*."""
    said = json.loads((out / "sweep.json").read_text(encoding="utf-8"))
    kinds: defaultdict[str, list[Difference]] = defaultdict(list)
    for line in (out / "differences.jsonl").read_text(encoding="utf-8").splitlines():
        one = Difference(**json.loads(line))
        kinds[one.kind].append(one)
    return Sweep(
        tuple(said["base"]),
        tuple(said["head"]),
        said["runs"],
        dict(sorted(kinds.items())),
        said["pulls"],
    )


def _write(out: Path, sweep: Sweep) -> None:
    held = {n: getattr(sweep, n) for n in ("base", "head", "runs", "pulls")}
    (out / "sweep.json").write_bytes((json.dumps(held, indent=1) + "\n").encode())
    with (out / "kinds.jsonl").open("w", encoding="utf-8", newline="\n") as file:
        for kind, found in sweep.kinds.items():
            lost = sum(one.lost for one in found)
            said = {"kind": kind, "pull": sweep.pulls.get(kind), "count": len(found)}
            file.write(json.dumps({**said, "lost": lost}) + "\n")
    with (out / "differences.jsonl").open("w", encoding="utf-8", newline="\n") as file:
        for found in sweep.kinds.values():
            for one in found:
                file.write(json.dumps(asdict(one)) + "\n")


def main() -> int:
    """Run the sweep; return the exit status."""
    parser = _parser()
    args = parser.parse_args()
    if not args.base and not args.again:
        parser.error("--base is required")
    out = args.out.resolve()
    if not args.again and out.exists() and any(out.iterdir()):
        sys.stderr.write(f"ERROR: --out: {out} is not an empty folder\n")
        return 2
    out.mkdir(parents=True, exist_ok=True)
    try:
        if args.again:
            sweep = _saved(out)
        else:
            with serving(REPO_ROOT, out, args.only or ["*"], args.jobs) as corpus:
                sweep = _sweep(corpus, args, out)
            _write(out, sweep)
    except (OSError, SweepError, subprocess.CalledProcessError) as error:
        sys.stderr.write(f"ERROR: {error}\n")
        return 2
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    text = report(sweep, changelog)
    (out / "report.md").write_bytes(text.encode("utf-8"))
    if args.report:
        write_report(args.report, text)
    unruled = [kind for kind in sweep.kinds if rule_of(kind) is None]
    for kind in unruled:
        pull = sweep.pulls.get(kind)
        sys.stdout.write(f"PR={pull or '-'} KIND={kind}\n")
    stale = stale_rules(sweep, changelog)
    for line in stale:
        sys.stderr.write(f"WARNING: {line}\n")
    sys.stderr.write(
        f"INFO: runs={len(sweep.runs)} kinds={len(sweep.kinds)} "
        f"unruled={len(unruled)} stale_rules={len(stale)}\n"
    )
    return 1 if unruled or stale else 0


if __name__ == "__main__":
    sys.exit(main())
