# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ledger of names, loaded for its tests as its command line loads
it, and seeded trees: source modules, a taxonomy's folder, rows.

See also: ``scripts/generate_name_ledger.py``.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Final

__all__ = ["HEAD", "ROOT", "SCRIPT", "gen", "part", "row", "tree"]

ROOT: Final = Path(__file__).resolve().parents[2]
SCRIPT: Final = ROOT / "scripts" / "generate_name_ledger.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("generate_name_ledger", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gen: Final = _load()


def part(name: str) -> ModuleType:
    """The helper module *name* of the generator (it has put the
    repository root on the path)."""
    return importlib.import_module(f"scripts.name_ledger.{name}")


#: The first line of a file of rows.
HEAD: Final = "\t".join(part("rulings").COLUMNS)


def row(kind: str, name: str, standing: str, *rest: str) -> str:
    """One line of a file of rows; the cells not given are empty."""
    return "\t".join([kind, name, standing, *rest, *[""] * (5 - len(rest))])


def tree(root: Path, files: dict[str, str]) -> Path:
    """Write *files*, by path, under *root*."""
    for name, text in files.items():
        path = root.joinpath(*name.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
    return root
