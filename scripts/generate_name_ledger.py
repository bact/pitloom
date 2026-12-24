# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Generate the ledger of names: every name the provenance records write,
with the page and the date that rule it.

The names come from the code (``scripts/name_ledger/names.py``); what was
ruled comes from the rows kept by hand in
``scripts/name_ledger/rulings.tsv``. The script writes one page per group
of names and ``README.md``, the index with the counts, under
``working-docs/design/provenance-taxonomy/name-ledger/``.

Every file is ASCII with LF line ends, one final newline and no date of
its own, so it is byte-for-byte reproducible. A file over
:data:`MAX_BYTES` or :data:`MAX_LINES` is refused, and so is a file in
the folder that the script does not produce (it never deletes a file).

    python scripts/generate_name_ledger.py            # update (--write)
    python scripts/generate_name_ledger.py --check   # exit 1 if stale

Both print one ``ERROR:`` line to stderr, and exit 1, for each row of a
name the code no longer has, each citation that is not on its page and
each name that breaks the ruled spelling with no row that says so;
``--check`` also for each stale page. A name with no row is no error: the
page lists it as taken, not ruled. Exit status 2: a place of the code the
script reads has moved, the rows cannot be read, or a text holds a
character outside ASCII.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
# The helpers are found from the script, from ``python -m`` and from a
# loader that runs this file by its path.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# pylint: disable-next=wrong-import-position
from scripts.generate_claim_schemas import orphans  # noqa: E402

# pylint: disable-next=wrong-import-position
from scripts.name_ledger.names import Ledger, collect  # noqa: E402

# pylint: disable-next=wrong-import-position
from scripts.name_ledger.pages import pages  # noqa: E402

# pylint: disable-next=wrong-import-position
from scripts.name_ledger.rulings import parse, problems  # noqa: E402

#: The folder a row's page is a path from; the pages are in its
#: ``name-ledger``.
TAXONOMY: Final = ROOT / "working-docs" / "design" / "provenance-taxonomy"
OUTPUT_NAME: Final = "name-ledger"
RULINGS: Final = ROOT / "scripts" / "name_ledger" / "rulings.tsv"
SOURCE: Final = ROOT / "src"
#: A generated file may not pass these (AGENTS.md: the soft limits).
MAX_BYTES: Final = 30_720
MAX_LINES: Final = 500
_COMMAND: Final = "python scripts/generate_name_ledger.py"


def _bytes_of(texts: Mapping[str, str]) -> dict[str, bytes]:
    """The bytes of each page.

    Raises:
        ValueError: A page holds a character outside ASCII.
    """
    try:
        return {name: text.encode("ascii") for name, text in texts.items()}
    except UnicodeEncodeError as exc:
        raise ValueError(
            f"a character outside ASCII in '{exc.object[: exc.end][-40:]!a}'"
        ) from exc


def too_big(name: str, data: bytes) -> str | None:
    """Why *data*, the file *name*, is over the size limits, or ``None``."""
    lines = data.count(b"\n")
    if len(data) <= MAX_BYTES and lines <= MAX_LINES:
        return None
    return (
        f"{name}: {len(data)} bytes, {lines} lines; over {MAX_BYTES} bytes "
        f"or {MAX_LINES} lines; split it in scripts/name_ledger/kinds.py"
    )


def _file_problem(path: Path, wanted: bytes, *, check: bool) -> str | None:
    """Update the file at *path* to *wanted*, or with *check* only
    compare; why it cannot stand, or ``None``."""
    big = too_big(path.name, wanted)
    if big or (path.is_file() and path.read_bytes() == wanted):
        return big
    if check:
        return f"{path.name}: stale; run '{_COMMAND}'"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(wanted)
    print(f"INFO: {path.name}: updated", file=sys.stderr)
    return None


def run(ledger: Ledger, rulings: Path, taxonomy: Path, *, check: bool) -> int:
    """Check the *ledger* against the rows of the file *rulings*, and
    update (or with *check*, only compare) the pages under *taxonomy*; the
    exit status, 0 or 1."""
    rows = parse(rulings.read_text(encoding="utf-8"))
    texts = pages(ledger, rows)
    files = _bytes_of(texts)
    output = taxonomy / OUTPUT_NAME
    written = {f"{OUTPUT_NAME}/{name}": text for name, text in texts.items()}
    found = list(problems(ledger.names, rows, taxonomy, written))
    for name, wanted in files.items():
        problem = _file_problem(output / name, wanted, check=check)
        found += [problem] if problem else []
    for name in orphans(output, files):
        found.append(f"{name}: the script does not produce it; remove it")
    for problem in found:
        print(f"ERROR: {problem}", file=sys.stderr)
    return 1 if found else 0


def main(argv: Sequence[str] | None = None) -> int:
    """The command line."""
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").split("\n\n", maxsplit=1)[0]
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check", action="store_true", help="exit 1 if a page is stale; write none"
    )
    mode.add_argument(
        "--write", action="store_true", help="update the pages (the default)"
    )
    args = parser.parse_args(argv)
    try:
        return run(collect(SOURCE), RULINGS, TAXONOMY, check=args.check)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
