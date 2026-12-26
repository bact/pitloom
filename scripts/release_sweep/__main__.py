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
file between its two marks. ``--again`` runs nothing: it compares what a run
before it left in ``--out``, after a change of the rules or the reading.
``--accept`` records the differences as read, in ``seen.jsonl`` here: a kind
whose differences are others than those is told by a ``WARNING:``.

Stdout: a line ``PR=<n or -> RUNS=<n> RUN=<one> KIND=<kind>`` for each kind
that no rule names in these runs.
``OUT`` (empty or absent): ``kinds.jsonl``, ``differences.jsonl``,
``sweep.json``, ``report.md``, ``unshown.txt`` (the change log lines no run
shows) and the files of every run. Exit status: 0 every
kind has a rule, no rule is stale and the differences are those read
(``WARNING:`` lines say which are not); 1 not so; 2 the sweep could not be made.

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
from _rs_diff import Difference, Outcome, differences  # noqa: E402
from _rs_report import (  # noqa: E402
    Sweep,
    check_page,
    report,
    stale_rules,
    unruled,
    unshown,
    write_report,
)  # noqa: E402
from _rs_seen import changed, write_seen  # noqa: E402
from _rs_trace import Tracer  # noqa: E402
from _sweep_run import SweepError  # noqa: E402

# pylint: enable=wrong-import-position


SEEN = Path(__file__).resolve().parent / "seen.jsonl"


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
        help="run nothing: compare the runs saved in --out",
    )
    parser.add_argument(
        "--accept",
        action="store_true",
        help="record the differences as read (seen.jsonl), once they are",
    )
    parser.add_argument(
        "--unread",
        action="store_true",
        help="use no rule: tell every difference, for a base the rules were "
        "not written against",
    )
    return parser


def _source(commit: str, folder: Path) -> str:
    """Put the ``src`` of *commit* in *folder*; return its full id."""
    name = f"{commit}^{{commit}}"
    git = ["git", "-C", str(REPO_ROOT)]
    given = []
    for args in (["rev-parse", name], ["archive", "--format=tar", name, "src"]):
        done = subprocess.run([*git, *args], check=False, capture_output=True)  # nosec
        if done.returncode:
            raise SweepError(done.stderr.decode("utf-8", "replace").strip())
        given.append(done.stdout)
    with tarfile.open(fileobj=io.BytesIO(given[1])) as archive:
        archive.extractall(folder, filter="data")  # nosec B202
    return given[0].decode().strip()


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


def _compared(
    runs: list[str], base: dict[str, Outcome], head: dict[str, Outcome]
) -> dict[str, list[Difference]]:
    """The differences of *runs*, by kind."""
    kinds: defaultdict[str, list[Difference]] = defaultdict(list)
    for run in runs:
        for one in differences(run, base[run], head[run]):
            kinds[one.kind].append(one)
    return dict(sorted(kinds.items()))


def _sweep(corpus: Corpus, args: argparse.Namespace, out: Path) -> Sweep:
    commits = tuple(
        _source(c, out / n) for n, c in (("b", args.base), ("h", args.head))
    )
    base = corpus.run("base", out / "b")
    head = corpus.run("head", out / "h")
    found = _compared(corpus.ids, base, head)
    pulls: dict[str, int] = {}
    if args.trace:
        open_ = unruled(found)
        if args.unread:
            open_ = found
        if open_:
            tracer = Tracer(REPO_ROOT, (args.base, args.head), corpus, base)
            pulls = tracer.trace(_chosen(open_))
    return Sweep(
        (args.base, commits[0]), (args.head, commits[1]), corpus.ids, found, pulls
    )


def _gave(folder: Path) -> Outcome:
    """The outcome of the run saved in *folder*."""
    out, err = (
        (folder / name).read_bytes().decode("utf-8", "replace")
        for name in ("stdout.txt", "stderr.txt")
    )
    sbom = folder / "sbom.json"
    code = int((folder / "exit.txt").read_bytes())
    return Outcome(code, err, sbom.read_bytes() if sbom.is_file() else None, out)


def _saved(out: Path) -> Sweep:
    """The sweep a run before this one saved in *out*, compared anew."""
    said = json.loads((out / "sweep.json").read_bytes())
    base, head = (
        {run: _gave(out / side / run) for run in said["runs"]}
        for side in ("base", "head")
    )
    found = _compared(said["runs"], base, head)
    ends = tuple(said["base"]), tuple(said["head"])
    return Sweep(*ends, said["runs"], found, said["pulls"])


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


def _write_report(out: Path, page: Path | None, sweep: Sweep, changelog: str) -> None:
    text = report(sweep, changelog)
    (out / "report.md").write_bytes(text.encode("utf-8"))
    lines = "".join(f"{one}\n" for one in unshown(sweep, changelog))
    (out / "unshown.txt").write_bytes(lines.encode("utf-8"))
    if page:
        write_report(page, text)


def main() -> int:
    """Run the sweep; return the exit status."""
    parser = _parser()
    args = parser.parse_args()
    if not args.base and not args.again:
        parser.error("--base is required")
    if args.unread and (args.report or args.accept):
        parser.error("--unread goes with no --report and no --accept")
    if args.accept and args.only:
        parser.error("--accept records a whole sweep: not with --only")
    out = args.out.resolve()
    if not args.again and out.exists() and any(out.iterdir()):
        sys.stderr.write(f"ERROR: --out: {out} is not an empty folder\n")
        return 2
    try:
        if args.report:
            check_page(args.report)
        out.mkdir(parents=True, exist_ok=True)
        if args.again:
            sweep = _saved(out)
        else:
            with serving(REPO_ROOT, out, args.only or ["*"], args.jobs) as corpus:
                sweep = _sweep(corpus, args, out)
        _write(out, sweep)
        if args.accept:
            write_seen(SEEN, sweep.kinds)
        others = [] if args.unread else changed(SEEN, sweep.kinds)
    except (OSError, SweepError, ValueError) as error:
        sys.stderr.write(f"ERROR: {error}\n")
        return 2
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    if not args.unread:
        _write_report(out, args.report, sweep, changelog)
    left = sweep.kinds if args.unread else unruled(sweep.kinds)
    for kind, found in left.items():
        pull = sweep.pulls.get(kind)
        runs = len({one.run for one in found})
        said = f"PR={pull or '-'} RUNS={runs} RUN={found[0].run} KIND={kind}\n"
        sys.stdout.write(said)
    stale = [] if args.unread else stale_rules(sweep, changelog)
    for line in stale + others:
        sys.stderr.write(f"WARNING: {line}\n")
    sys.stderr.write(
        f"INFO: runs={len(sweep.runs)} kinds={len(sweep.kinds)} "
        f"unruled={len(left)} stale_rules={len(stale)} not_as_read={len(others)}\n"
    )
    return 1 if left or stale or others else 0


if __name__ == "__main__":
    sys.exit(main())
