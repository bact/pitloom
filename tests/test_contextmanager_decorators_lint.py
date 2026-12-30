# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: no function of ``src/pitloom`` is decorated with a call of one
of our ``contextmanager`` functions (``@block()``).

That decorator leaves a frame of ``contextlib`` on the stack while the function
runs, and :func:`pitloom.core.invocation.find_caller_file` takes the nearest
frame outside the package for the code that called Pitloom: a fact of a
library caller's script was given the source ``contextlib.py``. Use
``@run_within(block)`` (:func:`pitloom.core.invocation.run_within`).

See also: tests/core/test_invocation.py (the look-up itself).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

_SRC = Path(__file__).parent.parent / "src" / "pitloom"


def _name(node: ast.AST) -> str:
    """The last name of ``a`` or ``a.b``; ``""`` for anything else."""
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def _decorated(trees: dict[str, ast.Module]) -> tuple[set[str], list[tuple[str, str]]]:
    """The names of the ``contextmanager`` functions of *trees*, and each
    function decorated with a call of one, as file and function."""
    functions = [
        (file, node)
        for file, tree in trees.items()
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    managers = {
        node.name
        for _, node in functions
        if "contextmanager" in {_name(item) for item in node.decorator_list}
    }
    return managers, [
        (file, node.name)
        for file, node in functions
        for item in node.decorator_list
        if isinstance(item, ast.Call) and _name(item.func) in managers
    ]


def test_no_function_is_decorated_with_a_block() -> None:
    trees = {
        path.relative_to(_SRC).as_posix(): ast.parse(path.read_bytes())
        for path in sorted(_SRC.rglob("*.py"))
    }
    managers, found = _decorated(trees)
    assert {"one_authors_run", "overrides_route"} <= managers
    assert not found, "use @run_within(block), not @block()"


@pytest.mark.parametrize(
    ("decorator", "found"),
    [
        ("@block()", [("b.py", "build")]),
        ("@a.block()", [("b.py", "build")]),
        ("@run_within(block)", []),
        ("@other()", []),
    ],
)
def test_the_guard_tells_a_block_from_another_decorator(
    decorator: str, found: list[tuple[str, str]]
) -> None:
    trees = {
        "a.py": ast.parse("@contextlib.contextmanager\ndef block(): yield"),
        "b.py": ast.parse(f"{decorator}\ndef build(): ..."),
    }
    assert _decorated(trees) == ({"block"}, found)
