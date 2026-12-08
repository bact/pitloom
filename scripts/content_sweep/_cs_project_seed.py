# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A seeded copy of a tree for the self-check of ``--project``.

Copies ``TREE/src`` to ``DEST/src`` and makes one known change there, so
that a sweep of TREE (as base) against DEST (as head) must flag it. TREE
itself is never edited.

Usage: ``_cs_project_seed.py TREE DEST MUTANT`` with MUTANT

- ``unheld-empty``: the main package's provenance writes the fields no
  element holds again (``UNHELD_PROJECT_FIELDS`` emptied): the entries of
  ``readme``, ``keywords`` and ``requires_python`` must come back as
  unexplained;
- ``drop-name``: it writes no ``name`` entry: a loss.

See also: ``_cs_project_main.py``,
``working-docs/implementation/project-metadata-sweep.md``.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

_FILE = ("pitloom", "assemble", "spdx3", "_main_package_provenance.py")
MUTANTS = {
    "unheld-empty": (
        'frozenset({"readme", "keywords", "requires_python"})',
        "frozenset()",
    ),
    "drop-name": (
        '        held = {"name": stand_in_mark(mark), **held}\n    return held\n',
        '        held = {"name": stand_in_mark(mark), **held}\n'
        '    held.pop("name", None)\n    return held\n',
    ),
}


def main(argv: list[str]) -> int:
    """Copy and seed; return the exit status."""
    if len(argv) != 3 or argv[2] not in MUTANTS:
        sys.stderr.write(
            f"ERROR: usage: TREE DEST MUTANT ({', '.join(sorted(MUTANTS))})\n"
        )
        return 2
    tree, dest = Path(argv[0]).resolve(), Path(argv[1]).resolve()
    if dest == tree or tree in dest.parents or dest.exists():
        sys.stderr.write(f"ERROR: {dest} exists or lies in {tree}\n")
        return 2
    shutil.copytree(
        tree / "src", dest / "src", ignore=shutil.ignore_patterns("__pycache__")
    )
    target = dest.joinpath("src", *_FILE)
    old, new = MUTANTS[argv[2]]
    text = target.read_bytes().decode("utf-8")
    if text.count(old) != 1:
        sys.stderr.write(f"ERROR: {argv[2]}: the seeded text is not in {target}\n")
        return 2
    target.write_bytes(text.replace(old, new).encode("utf-8"))
    sys.stderr.write(f"INFO: seeded {argv[2]} in {target}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
