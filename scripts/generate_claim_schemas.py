# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Generate the JSON Schema files and the term pages of the claim model
from :mod:`pitloom.core.claim`.

The code is the source of truth. The script writes, under
``working-docs/design/provenance-taxonomy/generated/``:

* one JSON Schema (draft 2020-12) per record kind: the ``fields``
  statement, the run record, the conflict record, the unification
  record, the enrichment record and a source outcome
  (``scripts/claim_schemas/records.py``);
* ``checks.md``: each problem code of the claim model's checks, and
  whether a schema says it (``scripts/claim_schemas/checks.py``);
* ``terms/<vocabulary>.md``, one page per vocabulary, and
  ``terms/README.md``, every term with its vocabulary;
* ``README.md``, the index of these files;

and, under ``docs/provenance/``, what the user site publishes: each
schema and a page at its marker's address, and a page per term
(``scripts/claim_schemas/publish.py``).

Every file is ASCII with LF line ends, one final newline and no date, so
it is byte-for-byte reproducible. A file over :data:`MAX_BYTES` or
:data:`MAX_LINES` is refused, and so is a file in the folder that the
script does not produce (the script never deletes a file).

    python scripts/generate_claim_schemas.py            # update (--write)
    python scripts/generate_claim_schemas.py --check   # exit 1 if stale

``--check`` prints one ``ERROR:`` line per stale, oversize or orphan file
to stderr and exits 1. Exit status 2: the code and the generator
disagree (a key or a problem code the generator does not know, a
character outside ASCII).

See also: ``working-docs/implementation/claim-schema-generator.md``.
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
from scripts.claim_schemas.layout import json_text  # noqa: E402

# pylint: disable-next=wrong-import-position
from scripts.claim_schemas.pages import pages  # noqa: E402

# pylint: disable-next=wrong-import-position
from scripts.claim_schemas.publish import published  # noqa: E402

# pylint: disable-next=wrong-import-position
from scripts.claim_schemas.records import schemas  # noqa: E402

#: Where the files are written.
OUTPUT: Final = ROOT / "working-docs" / "design" / "provenance-taxonomy" / "generated"
#: Where the files of the user site are written.
PUBLISHED: Final = ROOT / "docs" / "provenance"
#: A generated file may not pass these (CLAUDE.md: the soft limits).
MAX_BYTES: Final = 30_720
MAX_LINES: Final = 500
_COMMAND: Final = "python scripts/generate_claim_schemas.py"


def expected_files() -> dict[str, bytes]:
    """Every file the script produces, by its path under the output
    folder (``/`` between its parts), with its bytes.

    Raises:
        ValueError: The code and the generator disagree, or a text holds
            a character outside ASCII.
    """
    found = schemas()
    texts = {name: json_text(schema) for name, schema in found.items()}
    texts.update(pages(found))
    return _encoded(texts)


def published_files() -> dict[str, bytes]:
    """As :func:`expected_files`, for the folder of the user site."""
    return _encoded(published(schemas()))


def _encoded(texts: Mapping[str, str]) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for name, text in sorted(texts.items()):
        try:
            files[name] = text.encode("ascii")
        except UnicodeEncodeError as exc:
            raise ValueError(
                f"{name}: a character outside ASCII at {exc.start}; write it "
                "as an escape in the code"
            ) from exc
    return files


def too_big(name: str, data: bytes) -> str | None:
    """Why *data*, the file *name*, is over the size limits, or ``None``."""
    lines = data.count(b"\n")
    if len(data) > MAX_BYTES or lines > MAX_LINES:
        return (
            f"{name}: {len(data)} bytes, {lines} lines; over {MAX_BYTES} bytes "
            f"or {MAX_LINES} lines; split it in scripts/claim_schemas"
        )
    return None


def orphans(output: Path, files: dict[str, bytes]) -> list[str]:
    """The files under *output* that the script does not produce."""
    if not output.is_dir():
        return []
    found = (
        path.relative_to(output).as_posix()
        for path in output.rglob("*")
        if path.is_file()
    )
    return sorted(name for name in found if name not in files)


def run(
    output: Path,
    *,
    check: bool,
    files: dict[str, bytes] | None = None,
    label: str = "",
) -> int:
    """Update (or with *check*, only compare) *files*
    (:func:`expected_files` when ``None``) under *output*, each named in a
    line with *label* before it; the exit status: 0, or 1 for a stale or
    oversize file or an orphan."""
    files = expected_files() if files is None else files
    status = 0
    for name, wanted in files.items():
        path = output.joinpath(*name.split("/"))
        big = too_big(label + name, wanted)
        current = path.read_bytes() if path.is_file() else None
        if big:
            print(f"ERROR: {big}", file=sys.stderr)
            status = 1
        elif current == wanted:
            continue
        elif check:
            print(
                f"ERROR: {label}{name}: stale; run '{_COMMAND}'", file=sys.stderr
            )
            status = 1
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(wanted)
            print(f"INFO: {label}{name}: updated", file=sys.stderr)
    for name in orphans(output, files):
        print(
            f"ERROR: {label}{name}: the script does not produce it; remove it",
            file=sys.stderr,
        )
        status = 1
    return status


def main(argv: Sequence[str] | None = None) -> int:
    """The command line."""
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").split("\n\n", maxsplit=1)[0]
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check", action="store_true", help="exit 1 if a file is stale; write none"
    )
    mode.add_argument(
        "--write", action="store_true", help="update the files (the default)"
    )
    args = parser.parse_args(argv)
    try:
        internal = run(OUTPUT, check=args.check)
        site = run(
            PUBLISHED,
            check=args.check,
            files=published_files(),
            label="docs/provenance/",
        )
        return max(internal, site)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
