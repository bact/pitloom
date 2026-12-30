# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``pitloom.core`` is under the other packages: no module of it imports one
of them when it is itself imported.

See also: tests/test_import_order.py (each module as the first import).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import ast
from pathlib import Path

import pitloom

_ROOT = Path(pitloom.__file__).parent
_CORE = _ROOT / "core"
_ABOVE = {
    child.name
    for child in _ROOT.iterdir()
    if (child / "__init__.py").is_file() and child.name not in {"core", "messages"}
}


def _imported(statement: ast.stmt) -> list[str]:
    if isinstance(statement, ast.Import):
        return [alias.name for alias in statement.names]
    if isinstance(statement, ast.ImportFrom):
        module = statement.module or ""
        return [f"{module}.{alias.name}" for alias in statement.names]
    return []


def test_no_module_of_core_imports_a_package_above_it() -> None:
    assert {"assemble", "cli", "export", "extract"} <= _ABOVE
    files = sorted(_CORE.rglob("*.py"))
    assert len(files) > 100
    above = [
        f"{file.relative_to(_ROOT).as_posix()}: {name}"
        for file in files
        for statement in ast.parse(file.read_bytes()).body
        for name in _imported(statement)
        if name.startswith("pitloom.") and name.split(".")[1] in _ABOVE
    ]
    assert not above
