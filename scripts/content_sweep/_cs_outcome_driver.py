# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One outcome case of the content sweep, run in process.

Run as a script by ``_cs_outcome_main.py`` with a tree's ``src`` on
``PYTHONPATH``: it makes the case's input (a fixture, or a file written by
hand in the current folder), lowers the case's limit in the modules as
imported, and runs ``loom model -o sbom.json <file>`` in this process.

Usage: ``_cs_outcome_driver.py CORPUS_ROOT CASE FORMAT DETAIL EPOCH``:
CASE is an id of ``_cs_outcome_cases.CASES``; FORMAT and DETAIL are the
provenance settings, written to ``config.toml``; EPOCH is the creation
time, set as ``SOURCE_DATE_EPOCH``.

See also: ``_cs_outcome_cases.py`` (the cases).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from _cs_outcome_cases import CASES, PlainPatch

_SBOM = "sbom.json"
_CONFIG = "config.toml"


def main(argv: list[str]) -> int:
    """Run the case; return Pitloom's exit status."""
    root, case_id, fmt, detail, epoch = argv
    case = CASES[case_id]
    os.environ["SOURCE_DATE_EPOCH"] = epoch
    Path(_CONFIG).write_text(
        f'[tool.pitloom.provenance]\nformat = "{fmt}"\ndetail = "{detail}"\n',
        encoding="ascii",
        newline="\n",
    )
    model = case.make(Path(root), Path.cwd())
    # pylint: disable-next=import-outside-toplevel
    from pitloom.__main__ import main as pitloom_main

    case.apply(PlainPatch())
    sys.argv = ["loom", "model", "--config", _CONFIG, "-o", _SBOM, str(model)]
    return int(pitloom_main())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
