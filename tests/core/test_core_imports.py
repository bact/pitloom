# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``pitloom.core`` is under the other packages: of Pitloom outside it, its
modules import a few low ones only when they are themselves imported.

Read from the source: an import in a function or under ``TYPE_CHECKING`` is not
looked at, nor what an imported module imports in its turn.

See also: tests/test_import_order.py (each module as the first import).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import ast
from collections.abc import Iterator
from importlib.util import resolve_name
from pathlib import Path

import pytest

import pitloom

_ROOT = Path(pitloom.__file__).parent
_CORE = _ROOT / "core"
_BELOW = {"_toml_io", "core", "log_masking", "logging_config", "messages"}
#: Still to be moved: it imports ``export`` and ``id_registry``. Remove an entry
#: once its import is gone; the exact match below asks for it.
_KNOWN = ["core/invocation.py: pitloom._loom_caller"]


def _run_on_import(node: ast.AST) -> Iterator[ast.stmt]:
    """The statements in *node* that run when the module is imported."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        if isinstance(child, ast.If) and ast.unparse(child.test) == "TYPE_CHECKING":
            for other in child.orelse:
                yield other
                yield from _run_on_import(other)
            continue
        if isinstance(child, ast.stmt):
            yield child
        yield from _run_on_import(child)


def _above(source: bytes, package: str) -> set[str]:
    """What *source*, a module of *package*, imports of Pitloom above core."""
    names: list[str] = []
    for statement in _run_on_import(ast.parse(source)):
        if isinstance(statement, ast.Import):
            names += [alias.name for alias in statement.names]
        elif isinstance(statement, ast.ImportFrom):
            written = "." * statement.level + (statement.module or "")
            module = resolve_name(written, package)
            names += [f"{module}.{alias.name}" for alias in statement.names]
    parts = [name.split(".") for name in names]
    return {
        ".".join(part[:2])
        for part in parts
        if part[0] == "pitloom" and len(part) > 1 and part[1] not in _BELOW
    }


def test_no_module_of_core_imports_one_above_it() -> None:
    files = sorted(_CORE.rglob("*.py"))
    assert len(files) > 100
    above = [
        f"{file.relative_to(_ROOT).as_posix()}: {name}"
        for file in files
        for name in sorted(
            _above(
                file.read_bytes(),
                ".".join(("pitloom", *file.parent.relative_to(_ROOT).parts)),
            )
        )
    ]
    assert above == _KNOWN


@pytest.mark.parametrize(
    "source",
    [
        "from pitloom.export.spdx3_json import x",
        "import pitloom.export.hashes as h",
        "from pitloom import export",
        "from ...export import hashes",
        "from ... import export",
        "try:\n    import pitloom.export\nexcept ImportError:\n    pass",
        "try:\n    pass\nexcept ImportError:\n    import pitloom.export",
        "class A:\n    if x:\n        import pitloom.export",
        "if TYPE_CHECKING:\n    pass\nelse:\n    import pitloom.export",
    ],
)
def test_an_import_from_above_is_seen(source: str) -> None:
    assert _above(source.encode(), "pitloom.core.claim") == {"pitloom.export"}


@pytest.mark.parametrize(
    "source",
    [
        "def f():\n    import pitloom.export",
        "class A:\n    async def f(self):\n        import pitloom.export",
        "if TYPE_CHECKING:\n    import pitloom.export",
        "from ..file_names import x\nfrom pitloom.messages import y\nimport os",
    ],
)
def test_what_is_not_from_above_or_not_run_is_left(source: str) -> None:
    assert _above(source.encode(), "pitloom.core.claim") == set()
