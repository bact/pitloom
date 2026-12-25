# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Command line of the legacy-remainder report (see the package docstring)."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from . import is_fixture_path, python_files, scan_source

REPO_ROOT = Path(__file__).resolve().parents[2]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.legacy_remainder",
        description="Report what still uses the old provenance machinery.",
    )
    parser.add_argument(
        "--root",
        action="append",
        type=Path,
        help="a directory or file to walk (repeatable; default: src)",
    )
    return parser


def _shown(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _bad_roots(roots: list[Path]) -> list[str]:
    problems = []
    for root in roots:
        if not root.exists():
            problems.append(f"no such root: {_shown(root)}")
        elif is_fixture_path(root):
            problems.append(f"a root under tests/fixtures is refused: {_shown(root)}")
    return problems


def _report(path: Path, per_item: Counter[str]) -> list[str]:
    """The data lines of *path*; a warning on stderr when it cannot be read."""
    try:
        source = path.read_bytes().decode("utf-8-sig")
        hits = scan_source(source, path.resolve().as_posix())
    except (
        OSError,
        SyntaxError,
        ValueError,
        RecursionError,
        MemoryError,
    ) as exc:
        print(
            f"WARNING: FILE={_shown(path)}: not scanned ({type(exc).__name__})",
            file=sys.stderr,
        )
        return []
    lines = []
    for hit in hits:
        per_item[hit.item] += 1
        lines.append(
            f"FILE={_shown(path)} ITEM={hit.item} NAME={hit.name} "
            f"USE={hit.use} LINE={hit.line}"
        )
    return lines


def main(argv: list[str] | None = None) -> int:
    """Run the report; the exit status."""
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2
    roots: list[Path] = args.root or [REPO_ROOT / "src"]
    problems = _bad_roots(roots)
    for problem in problems:
        print(f"ERROR: {problem}", file=sys.stderr)
    if problems:
        return 2
    per_item: Counter[str] = Counter()
    files = sorted({path for root in roots for path in python_files(root)})
    for path in files:
        for line in _report(path, per_item):
            print(line)
    total = sum(per_item.values())
    print(f"INFO: {total} references in {len(files)} files scanned", file=sys.stderr)
    for item in sorted(per_item):
        print(f"INFO: ITEM={item} REFERENCES={per_item[item]}", file=sys.stderr)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
