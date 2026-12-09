# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Before/after sweep of the content facts Pitloom writes.

A content fact is a digest, a size or a count (a model's parameter
count, the members of an archive) and the provenance entry recorded for
it. The sweep runs a fixed list of Pitloom invocations over the
repository's own fixtures and examples against two source trees, saves
every run (SBOM, stdout, stderr, exit status) and compares them: bytes
first, then the facts as data, one record for each (run, element,
field), classified as value changed, provenance changed only, record
added or record lost. Inputs that lost every record are listed first.

Usage::

    python scripts/content_sweep --base MAIN --head TREE --out OUT
    python scripts/content_sweep --base MAIN --head TREE --out OUT \\
        --only 'model-gguf-*' --only 'merge-*' --expect-kinds digest
    python scripts/content_sweep --base MAIN --head TREE --out OUT --expect-diff

``MAIN`` and ``TREE`` are checkouts holding ``src``; ``--head`` defaults
to the checkout that holds this script, which is also where the corpus
is read from (``--corpus-root``). ``OUT`` must be empty or absent.
Stdout is ``KEY=VALUE`` lines (``LOST_INPUT``, ``CHANGE``, ``BYTES``),
nothing when no file differs; counts go to stderr as ``INFO:``. Written to
``OUT``: ``summary.md``, ``sizes.tsv``, ``records-base.jsonl``,
``records-head.jsonl``, ``changes.jsonl`` and one folder of the saved
files for each tree.

Exit status: 0 when every file is byte-identical (or ``--expect-diff``
was given), 1 when anything differs, 2 on a usage error, a run that
cannot be made, a field kind of ``--expect-kinds`` with no record on the
base side, or a writer of ``--expect-writers`` (default: the ones the
corpus reaches) with no record there that has a provenance entry (a sweep
proves only what it recorded), a ``--only`` pattern that matches no run,
``--base`` and ``--head`` that are one directory (unless ``--same-tree``),
or a run that did not end as its case expects (the exit status, and an SBOM
exactly when it is 0: the corpus lists the failures that are the output),
on either side. With ``--only`` or a smaller corpus, name what is expected
(``--expect-writers ""`` for none).

Other sweeps, each instead of this one, every difference classified:
``--project``, the main package's provenance of the project corpus under
four settings (``_cs_project_main.py``; ``--scratch-inputs`` adds a
folder of scratch projects and wheels); ``--dependencies``, every
package's provenance of the same corpus and the dependency scratch inputs
under the four settings (``_cs_deps_main.py``); ``--outcome``, one case
per fixed limit and read failure of the model readers: the run record,
the source outcomes and stderr by code (``_cs_outcome_main.py``);
``--remote``, the Hugging Face Hub, PyPI address and Git URL routes
against servers of this machine (``127.0.0.1``, ``_cs_remote_main.py``).

``--network`` adds two cases that reach a real Hugging Face Hub model and a
real PyPI wheel (writers W5 and W9; every other run keeps the network
blocked). A fetch that failed is exit 2, to run again.

See also: ``working-docs/implementation/content-facts-sweep.md``,
``scripts/licence_sweep`` (the machinery reused).
"""

from __future__ import annotations

import argparse
import fnmatch
import sys
from collections.abc import Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / "licence_sweep")]

# pylint: disable=wrong-import-position
import _cs_constants as k  # noqa: E402
from _cs_corpus import Case, build_corpus, can_chmod, skipped_cases  # noqa: E402
from _cs_deps_main import sweep as deps_sweep  # noqa: E402
from _cs_diff import (  # noqa: E402
    RunStatus,
    byte_diffs,
    compare,
    lost_inputs,
    run_statuses,
)
from _cs_facts import Fact, facts_of, usable_sbom  # noqa: E402
from _cs_network import (  # noqa: E402
    NETWORK_WRITERS,
    WRITER_CASES,
    failed_runs,
    fetched_objects,
)
from _cs_outcome_main import sweep as outcome_sweep  # noqa: E402
from _cs_project_main import sweep as project_sweep  # noqa: E402
from _cs_report import (  # noqa: E402
    Summary,
    changes_jsonl,
    kind_counts,
    missing_kinds,
    records_jsonl,
    sizes_tsv,
    status_line,
    stdout_lines,
    summary_markdown,
    total_size,
)
from _cs_run import TIMEOUT, RunFiles, Setting, plan, preflight, run_tree  # noqa: E402
from _cs_shapes import (  # noqa: E402
    expected_shapes,
    lost_shapes,
    missing_shapes,
    uncovered_shapes,
)  # noqa: E402
from _cs_writers import (  # noqa: E402
    DEFAULT_EXPECTED,
    UNREACHABLE,
    WRITERS,
    missing_writers,
    writer_counts,
)
from _sweep_run import SweepError, Tree  # noqa: E402

# pylint: enable=wrong-import-position


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="content_sweep", description="Before/after sweep of content facts."
    )
    parser.add_argument("--base", required=True, type=Path, help="checkout with src/")
    parser.add_argument(
        "--head", type=Path, default=REPO_ROOT, help="checkout with src/"
    )
    parser.add_argument(
        "--out", required=True, type=Path, help="empty or absent folder"
    )
    parser.add_argument("--corpus-root", type=Path, default=REPO_ROOT)
    parser.add_argument(
        "--only",
        action="append",
        default=None,
        metavar="GLOB",
        help="run ids to keep (<case>/<config>); repeatable",
    )
    parser.add_argument(
        "--expect-kinds",
        default=",".join(k.DEFAULT_EXPECTED),
        help="kinds that need a base record, comma separated",
    )
    parser.add_argument(
        "--expect-writers",
        default=None,
        help="writers (W1..W9) that need a base record with a provenance entry "
        f"(default: {','.join(DEFAULT_EXPECTED)}; with --network also "
        f"{','.join(NETWORK_WRITERS)})",
    )
    parser.add_argument(
        "--network",
        action="store_true",
        help="also run the cases that reach a real Hub model and PyPI wheel "
        "(W5, W9); not repeatable offline; every other run stays blocked",
    )
    parser.add_argument(
        "--expect-diff",
        action="store_true",
        help="report differences but exit 0 (a flip)",
    )
    parser.add_argument(
        "--expect-shape-loss",
        action="store_true",
        help="a shape of record the head no longer has is expected (a flip)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=TIMEOUT,
        metavar="SECONDS",
        help="the most a run may take (default: %(default)s)",
    )
    parser.add_argument(
        "--same-tree",
        action="store_true",
        help="allow --base and --head to be one directory (a self-check)",
    )
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument(
        "--project",
        action="store_true",
        help="the project-metadata sweep (main package provenance) instead",
    )
    parser.add_argument(
        "--dependencies",
        action="store_true",
        help="the dependency sweep (every package's provenance) instead",
    )
    parser.add_argument(
        "--outcome",
        action="store_true",
        help="the outcome sweep (the model readers' limits and failures) instead",
    )
    parser.add_argument(
        "--scratch-inputs",
        type=Path,
        default=None,
        metavar="DIR",
        help="with --project or --dependencies: a folder of scratch inputs to add",
    )
    parser.add_argument(
        "--remote",
        action="store_true",
        help="the remote-route sweep (loopback Hub, index and Git) instead",
    )
    return parser


def _facts(runs: dict[str, RunFiles]) -> list[Fact]:
    facts: list[Fact] = []
    for run in sorted(runs):
        document = usable_sbom(runs[run].sbom)
        if document is not None:
            facts.extend(facts_of(run, document))
    return facts


def _check_args(args: argparse.Namespace) -> list[str]:
    """What is wrong with the arguments, one message each."""
    problems = []
    for label, root in (("--base", args.base), ("--head", args.head)):
        if not (root / "src" / "pitloom").is_dir():
            problems.append(f"{label}: no src/pitloom under {root}")
    if args.base.resolve() == args.head.resolve() and not args.same_tree:
        problems.append(
            f"--base and --head are the same directory ({args.base}); "
            "name the tree to compare, or give --same-tree"
        )
    if args.remote and (args.project or args.network):
        problems.append("--remote goes with neither --project nor --network")
    if args.dependencies and (args.remote or args.project):
        problems.append("--dependencies goes with neither --remote nor --project")
    if args.outcome and any((args.remote, args.project, args.dependencies)):
        problems.append("--outcome goes with no other sweep mode")
    if args.out.exists() and (not args.out.is_dir() or any(args.out.iterdir())):
        problems.append(f"--out: {args.out} is not an empty folder")
    for flag, known, names in (
        ("kinds", k.KINDS, _names(args.expect_kinds)),
        ("writers", WRITERS, _expected_writers(args)),
    ):
        unknown = [n for n in names if n not in known]
        if unknown:
            problems.append(f"--expect-{flag}: unknown {','.join(unknown)}")
    return problems


def _expected_writers(args: argparse.Namespace) -> list[str]:
    """The writers that need a record: those given, else the ones the corpus
    reaches (W5 and W9 too with ``--network``)."""
    if args.expect_writers is not None:
        return _names(args.expect_writers)
    return [*DEFAULT_EXPECTED, *(NETWORK_WRITERS if args.network else ())]


def _names(text: str) -> list[str]:
    """The comma separated names of an option, none for an empty one."""
    return [name for name in text.split(",") if name]


def _guard(args: argparse.Namespace, base_facts: list[Fact], planned: set[str]) -> None:
    """A sweep proves only what it recorded: fail unless the base side has
    a record of each kind and, with a provenance entry, of each writer
    expected, and of each shape of those writers the planned cases *planned*
    reach.

    Raises:
        SweepError: a kind, a writer or a shape expected has none.
    """
    kinds = missing_kinds(kind_counts(base_facts), _names(args.expect_kinds))
    if kinds:
        raise SweepError(
            f"no base record of kind {', '.join(kinds)}: the sweep proves nothing"
        )
    writers = missing_writers(writer_counts(base_facts), _expected_writers(args))
    if writers:
        raise SweepError(
            f"no base record with a provenance entry for writer "
            f"{', '.join(writers)}: the sweep proves nothing about it"
        )
    shapes = missing_shapes(
        base_facts, expected_shapes(planned, _expected_writers(args))
    )
    if shapes:
        raise SweepError(
            f"no base record of shape {', '.join(shapes)}: the sweep no longer "
            "reaches what its corpus is expected to"
        )


def _write(out: Path, data: Summary, pitloom: dict[str, str]) -> None:
    (out / "summary.md").write_bytes(summary_markdown(data, pitloom).encode("utf-8"))
    (out / "sizes.tsv").write_bytes(sizes_tsv(data.base, data.head).encode("utf-8"))
    (out / "records-base.jsonl").write_bytes(
        records_jsonl(data.base_facts).encode("ascii")
    )
    (out / "records-head.jsonl").write_bytes(
        records_jsonl(data.head_facts).encode("ascii")
    )
    (out / "changes.jsonl").write_bytes(changes_jsonl(data.changes).encode("ascii"))


def _run_trees(
    roots: tuple[Path, Path], runs: list[tuple[Case, str, str]], setting: Setting
) -> tuple[dict[str, str], dict[str, dict[str, RunFiles]]]:
    """Run the plan under the base and the head: the (masked) ``pitloom``
    file each imported and each tree's runs, by label."""
    pitloom: dict[str, str] = {}
    results: dict[str, dict[str, RunFiles]] = {}
    for label, root in zip(("base", "head"), roots, strict=True):
        tree = Tree(label, root.resolve())
        imported = preflight(tree, setting.where)
        pitloom[label] = imported.replace(tree.root.as_posix(), f"<{label}>")
        results[label] = run_tree(tree, runs, setting)
    return pitloom, results


def _skipped(only: list[str], posix: bool) -> dict[str, str]:
    """The cases this platform leaves out that *only* would have run."""
    return {
        case: why
        for case, why in skipped_cases(posix).items()
        if any(fnmatch.fnmatchcase(f"{case}/default", p) for p in only)
    }


def _summary(
    args: argparse.Namespace,
    runs: list[tuple[Case, str, str]],
    results: dict[str, dict[str, RunFiles]],
    cases: tuple[set[str], dict[str, str]],
) -> Summary:
    """What the sweep found: *results* of the planned *runs* by tree, and
    *cases* (the ids planned, the cases this platform skipped)."""
    base, head = results["base"], results["head"]
    base_facts, head_facts = _facts(base), _facts(head)
    planned, skipped = cases
    expected = {item[2]: item[0].exit_code for item in runs}
    return Summary(
        base,
        head,
        base_facts,
        head_facts,
        compare(base_facts, head_facts),
        lost_inputs(base_facts, head_facts),
        byte_diffs(base, head),
        run_statuses({"base": base, "head": head}, expected),
        skipped,
        uncovered_shapes(planned, skipped, _expected_writers(args)),
        lost_shapes(base_facts, head_facts),
        tuple(fetched_objects(results)) if args.network else (),
    )


def _sweep(args: argparse.Namespace) -> int:
    if args.project:
        return project_sweep(args, _run_trees)
    if args.dependencies:
        return deps_sweep(args, _run_trees)
    if args.outcome:
        return outcome_sweep(args)
    if args.remote:
        # Imported here: its servers are the test suite's helpers.
        # pylint: disable-next=import-outside-toplevel
        from _cs_remote_main import sweep as remote_sweep

        return remote_sweep(args, _run_trees)
    corpus_root = args.corpus_root.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out.resolve()
    stage = out / "_corpus"
    posix = can_chmod()
    only = args.only or ["*"]
    runs = plan(build_corpus(corpus_root, stage, posix, args.network), only)
    setting = Setting(out, stage, corpus_root, args.jobs, args.timeout, args.network)
    pitloom, results = _run_trees((args.base, args.head), runs, setting)
    planned = {item[0].id for item in runs}
    data = _summary(args, runs, results, (planned, _skipped(only, posix)))
    _write(out, data, pitloom)
    for line in stdout_lines(data.lost, data.changes, data.byte_diffs):
        sys.stdout.write(line + "\n")
    _info(data, args.network)
    unexpected = [s for s in data.statuses if not s.as_expected]
    failed = failed_runs(
        {c: WRITER_CASES[c] for c in planned if c in WRITER_CASES},
        {"base": results["base"], "head": results["head"]},
    )
    if unexpected or failed[0] or failed[1]:
        for status in unexpected:
            sys.stderr.write(f"ERROR: {status_line(status)}\n")
        _network_hint(runs, unexpected, failed)
        return k.EXIT_FAILED
    _guard(args, data.base_facts, planned)
    return _verdict(args, data)


def _network_hint(
    runs: list[tuple[Case, str, str]],
    unexpected: list[RunStatus],
    failed: tuple[list[str], list[str]],
) -> None:
    """Say, for a network run that failed, which way: the fetch failed (the
    hint is to run again), or it ended well without a record of its writer
    (the tree's doing: no hint)."""
    fetch, writer = failed
    for entry in fetch:
        sys.stderr.write(f"ERROR: network run {entry}: the fetch failed\n")
    for entry in writer:
        sys.stderr.write(
            f"ERROR: network run {entry}: ended well, but its SBOM has no "
            "record of its writer; the tree no longer writes it\n"
        )
    over = {item[2] for item in runs if item[0].network}
    if fetch or any(status.run in over for status in unexpected):
        sys.stderr.write(
            "INFO: a network case failed: the Hub or PyPI may not have answered; "
            "run the sweep again (a failed fetch is not a result)\n"
        )


def _verdict(args: argparse.Namespace, data: Summary) -> int:
    """The exit status of a sweep whose runs ended as expected."""
    differs = bool(data.changes or data.byte_diffs)
    if differs and not args.expect_diff:
        return k.EXIT_DIFFERENT
    if data.shapes_lost[0] and not args.expect_shape_loss:
        sys.stderr.write(
            "WARNING: shapes of record lost on head; "
            "--expect-shape-loss says that is expected\n"
        )
        return k.EXIT_DIFFERENT
    if not differs and args.expect_diff:
        sys.stderr.write("WARNING: --expect-diff was given but nothing differs\n")
    return k.EXIT_SAME


def _info(data: Summary, network: bool = False) -> None:
    runs = sorted(set(data.base) | set(data.head))
    sys.stderr.write(
        f"INFO: runs={len(runs)} sbom_bytes_base={total_size(data.base)} "
        f"sbom_bytes_head={total_size(data.head)}\n"
    )
    for kind, count in kind_counts(data.base_facts).items():
        head = kind_counts(data.head_facts)[kind]
        sys.stderr.write(
            f"INFO: kind={kind} base_records={count.records} "
            f"head_records={head.records}\n"
        )
    for name, counted in writer_counts(data.base_facts).items():
        if name in UNREACHABLE and not (network and name in NETWORK_WRITERS):
            sys.stderr.write(f"INFO: writer={name} not reached: {UNREACHABLE[name]}\n")
        else:
            sys.stderr.write(
                f"INFO: writer={name} base_records={counted.records} "
                f"base_with_entry={counted.with_entry}\n"
            )
    for line in data.network:
        sys.stderr.write(f"INFO: network used; fetched {line.replace('`', '')}\n")
    for case, why in data.skipped.items():
        sys.stderr.write(f"INFO: case={case} skipped: {why}\n")
    if data.uncovered:
        sys.stderr.write(
            f"INFO: shapes not covered on this platform: {', '.join(data.uncovered)}\n"
        )
    for shape in data.shapes_lost[0]:
        sys.stderr.write(f"INFO: shape lost on head: {shape}\n")
    for writer in data.shapes_lost[1]:
        sys.stderr.write(f"INFO: writer lost on head: {writer}\n")
    for status in data.statuses:
        sys.stderr.write(f"INFO: {status_line(status)}\n")
    sys.stderr.write(
        f"INFO: changes={len(data.changes)} lost_inputs={len(data.lost)} "
        f"files_different={len(data.byte_diffs)}\n"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the sweep; return the exit status."""
    args = _parser().parse_args(argv)
    problems = _check_args(args)
    if problems:
        for problem in problems:
            sys.stderr.write(f"ERROR: {problem}\n")
        return k.EXIT_FAILED
    try:
        status = _sweep(args)
    except SweepError as error:
        sys.stderr.write(f"ERROR: {error}\n")
        return k.EXIT_FAILED
    return status


if __name__ == "__main__":
    sys.exit(main())
