# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The checks of the content sweep's arguments, made before any run.

A flag that the chosen mode does not read is refused, never ignored: the
user asked for something the sweep would not do.

See also: ``__main__.py`` (the parser and the sweep).
"""

from __future__ import annotations

import argparse

import _cs_constants as k
from _cs_network import NETWORK_WRITERS
from _cs_writers import DEFAULT_EXPECTED, WRITERS


def names(text: str) -> list[str]:
    """The comma separated names of an option, none for an empty one."""
    return [name for name in text.split(",") if name]


def expected_kinds(args: argparse.Namespace) -> list[str]:
    """The field kinds that need a base record: those given, else the
    default ones."""
    if args.expect_kinds is not None:
        return names(args.expect_kinds)
    return list(k.DEFAULT_EXPECTED)


def expected_writers(args: argparse.Namespace) -> list[str]:
    """The writers that need a record: those given, else the ones the corpus
    reaches (W5 and W9 too with ``--network``)."""
    if args.expect_writers is not None:
        return names(args.expect_writers)
    return [*DEFAULT_EXPECTED, *(NETWORK_WRITERS if args.network else ())]


def _mode_problems(args: argparse.Namespace) -> list[str]:
    """The sweep modes and flags given together that do not go together."""
    problems = []
    if args.remote and (args.project or args.network):
        problems.append("--remote goes with neither --project nor --network")
    if args.dependencies and (args.remote or args.project):
        problems.append("--dependencies goes with neither --remote nor --project")
    if args.outcome and any((args.remote, args.project, args.dependencies)):
        problems.append("--outcome goes with no other sweep mode")
    # Only the content-facts sweep (no mode flag) has network cases.
    if args.network and any((args.project, args.dependencies, args.outcome)):
        problems.append(
            "--network goes with none of --project, --dependencies, --outcome"
        )
    if args.scratch_inputs is not None and not (args.project or args.dependencies):
        problems.append("--scratch-inputs goes only with --project or --dependencies")
    # The guards and verdict of the content-facts sweep: no mode reads them.
    given = [
        flag
        for flag, value in (
            ("--expect-kinds", args.expect_kinds is not None),
            ("--expect-writers", args.expect_writers is not None),
            ("--expect-diff", args.expect_diff),
            ("--expect-shape-loss", args.expect_shape_loss),
        )
        if value
    ]
    if given and any((args.project, args.dependencies, args.outcome, args.remote)):
        problems.append(
            f"{', '.join(given)}: only the content-facts sweep reads it, not "
            "--project, --dependencies, --outcome or --remote"
        )
    return problems


def check_args(args: argparse.Namespace) -> list[str]:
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
    problems.extend(_mode_problems(args))
    if args.out.exists() and (not args.out.is_dir() or any(args.out.iterdir())):
        problems.append(f"--out: {args.out} is not an empty folder")
    for flag, known, given in (
        ("kinds", k.KINDS, expected_kinds(args)),
        ("writers", WRITERS, expected_writers(args)),
    ):
        unknown = [n for n in given if n not in known]
        if unknown:
            problems.append(f"--expect-{flag}: unknown {','.join(unknown)}")
    return problems
