# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``setup()`` calls of a parsed ``setup.py``, found without running it.

See also: :mod:`pitloom.extract.project.setuptools_py` (their keywords).
"""

from __future__ import annotations

import ast
from collections.abc import Iterator

__all__ = ["iter_setup_calls", "setup_calls"]


def _is_setup_call(node: ast.AST) -> bool:
    """Whether *node* calls ``setup()`` or ``x.setup()``, whatever ``x`` is."""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    return (isinstance(func, ast.Name) and func.id == "setup") or (
        isinstance(func, ast.Attribute) and func.attr == "setup"
    )


def iter_setup_calls(tree: ast.AST) -> Iterator[ast.Call]:
    """Yield every ``setup()``/``x.setup()``-named call in *tree*, in
    ``ast.walk`` order -- matched on the callable's own name only (bound
    to any object, e.g. ``setuptools.setup``), not on where it's
    imported from, nor on whether it can run: see :func:`setup_calls`."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _is_setup_call(node):
            yield node


# pylint: disable-next=too-few-public-methods
class _RunningCode:
    """What the code of a module that may run holds: its ``setup()`` calls
    and the names it imports. The body of a function runs only when code
    that runs names it (a call, an attribute, a string for ``getattr``); one
    with a decorator, or of a class, may be called by other code. A function
    of the file named ``setup`` stands for setuptools': its calls count, not
    those in it."""

    def __init__(self, tree: ast.Module) -> None:
        self.calls: list[ast.Call] = []
        self.imported: set[str] = set()
        self._named: set[str] = set()
        #: The functions not named so far, by name.
        self._waiting: dict[str, list[ast.stmt]] = {}
        self._left: list[ast.AST] = [tree]
        while self._left:
            self._visit(self._left.pop())

    def _visit(self, node: ast.AST) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            self._define(node)
            return
        if isinstance(node, ast.ClassDef):
            self._left += [*node.bases, *node.keywords, *node.decorator_list]
            for part in node.body:
                is_method = isinstance(part, (ast.FunctionDef, ast.AsyncFunctionDef))
                self._left += ast.iter_child_nodes(part) if is_method else [part]
            return
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            self.imported |= {
                (alias.asname or alias.name).partition(".")[0] for alias in node.names
            }
        elif isinstance(node, ast.Name):
            self._name(node.id)
        elif isinstance(node, ast.Attribute):
            self._name(node.attr)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            self._name(node.value)
        elif isinstance(node, ast.Call) and _is_setup_call(node):
            self.calls.append(node)
        self._left += ast.iter_child_nodes(node)

    def _define(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        """Take what the ``def`` statement *node* runs itself, and its body
        when it may run."""
        self._left += [node.args, *node.decorator_list]
        if node.name == "setup":
            return
        if node.decorator_list or node.name in self._named:
            self._left += node.body
        else:
            self._waiting.setdefault(node.name, []).extend(node.body)

    def _name(self, name: str) -> None:
        self._named.add(name)
        self._left += self._waiting.pop(name, [])


def _of_a_module(call: ast.Call, imported: set[str]) -> bool:
    """Whether *call* calls plain ``setup``, or that of one of *imported*."""
    if isinstance(call.func, ast.Name):
        return True
    func: ast.expr = call.func
    while isinstance(func, ast.Attribute):
        func = func.value
    return isinstance(func, ast.Name) and func.id in imported


def setup_calls(tree: ast.Module) -> list[ast.Call]:
    """The ``setup()`` calls of *tree*, a ``setup.py``, that may be the
    build's, in the order written: those in code that may run; not the
    ``setup()`` of an object (``logger.setup()``) beside one of a module
    (``setuptools.setup()``). More than one where which of them runs is not
    known: the branches of an ``if``, a ``try`` and its ``except``."""
    code = _RunningCode(tree)
    calls = [call for call in code.calls if _of_a_module(call, code.imported)]
    return sorted(calls or code.calls, key=lambda call: (call.lineno, call.col_offset))
