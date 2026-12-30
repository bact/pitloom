# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``setup()`` calls of a parsed ``setup.py``, found without running it.

See also: :mod:`pitloom.extract.project.setuptools_py` (their keywords).
"""

from __future__ import annotations

import ast
from collections.abc import Iterable, Iterator
from typing import Final

from packaging.utils import canonicalize_name

__all__ = [
    "calls_of_one_project",
    "iter_setup_calls",
    "possible_setup_calls",
    "setup_calls",
]

#: The packages whose modules' ``setup()`` builds a distribution.
_SETUP_PACKAGES: Final = ("setuptools", "distutils", "skbuild", "numpy.distutils")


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


def _constant_truth(test: ast.expr) -> bool | None:
    """Whether *test* is true whatever the file is run with: of a constant, or
    ``not`` one; ``None`` for any other."""
    negated = isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not)
    value = test.operand if isinstance(test, ast.UnaryOp) and negated else test
    return bool(value.value) != negated if isinstance(value, ast.Constant) else None


def _running_parts(node: ast.AST) -> Iterable[ast.AST]:
    """The parts of *node* that may run where it stands: not the body of a
    ``lambda``, nor the branch a constant test does not take."""
    if isinstance(node, ast.Lambda):
        return [node.args]
    if isinstance(node, (ast.If, ast.While, ast.IfExp)):
        truth = _constant_truth(node.test)
        if truth is not None:
            taken = node.body if truth else node.orelse
            return taken if isinstance(taken, list) else [taken]
    return ast.iter_child_nodes(node)


# pylint: disable-next=too-few-public-methods
class _RunningCode:
    """The ``setup()`` calls in the code of a module that may run. The body of
    a function runs only when code that runs names it (a call, an attribute, a
    string for ``getattr``); one with a decorator, or of a class, may be called
    by other code. A function of the file named ``setup`` stands for
    setuptools': its calls count, not those in it (*wrapped*)."""

    def __init__(self, tree: ast.Module) -> None:
        self.calls: list[ast.Call] = []
        self.wrapped: list[ast.stmt] = []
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
        if isinstance(node, ast.Name):
            self._name(node.id)
        elif isinstance(node, ast.Attribute):
            self._name(node.attr)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            self._name(node.value)
        elif isinstance(node, ast.Call) and _is_setup_call(node):
            self.calls.append(node)
        self._left += _running_parts(node)

    def _define(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        """Take what the ``def`` statement *node* runs itself, and its body
        when it may run."""
        self._left += [node.args, *node.decorator_list]
        if node.name == "setup":
            self.wrapped += node.body
        elif node.decorator_list or node.name in self._named:
            self._left += node.body
        else:
            self._waiting.setdefault(node.name, []).extend(node.body)

    def _name(self, name: str) -> None:
        self._named.add(name)
        self._left += self._waiting.pop(name, [])


def _setup_origin(dotted: str) -> str | None:
    """The package of :data:`_SETUP_PACKAGES` that *dotted* is, or is in, or
    *dotted* itself when one is in it (``numpy``); ``None`` for any other."""
    for package in _SETUP_PACKAGES:
        if f"{dotted}.".startswith(f"{package}."):
            return package
        if package.startswith(f"{dotted}."):
            return dotted
    return None


def _imported_names(tree: ast.Module) -> dict[str, set[str]]:
    """Each name *tree* imports -> what it stands for, by
    :func:`_setup_origin`: few, however many times it is imported."""
    found: dict[str, set[str]] = {}

    def add(name: str, dotted: str) -> None:
        origin = _setup_origin(dotted)
        if origin is not None:
            found.setdefault(name, set()).add(origin)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.partition(".")[0]
                add(alias.asname or root, alias.name if alias.asname else root)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                add(alias.asname or alias.name, f"{node.module}.{alias.name}")
    return found


def _is_of_a_build(call: ast.Call, imported: dict[str, set[str]]) -> bool:
    """Whether *call* calls plain ``setup``, or that of a module of
    :data:`_SETUP_PACKAGES`, by the names *imported*."""
    func: ast.expr = call.func
    attributes: list[str] = []
    while isinstance(func, ast.Attribute):
        attributes.append(func.attr)
        func = func.value
    if not attributes:
        return True
    roots = imported.get(func.id, ()) if isinstance(func, ast.Name) else ()
    called = (".".join([root, *reversed(attributes)]) for root in roots)
    return any(
        name.startswith(f"{package}.") for name in called for package in _SETUP_PACKAGES
    )


def _stated_name(call: ast.Call) -> str | None:
    """The project name *call* states as a literal, normalised."""
    for keyword in call.keywords:
        if keyword.arg == "name" and isinstance(keyword.value, ast.Constant):
            name = keyword.value.value
            if isinstance(name, str) and name.strip():
                return canonicalize_name(name.strip())
    return None


def _outside_functions(tree: ast.Module) -> set[int]:
    """The ``id()`` of each ``setup()`` call of *tree* in no function."""
    found: set[int] = set()
    left: list[ast.AST] = [tree]
    while left:
        node = left.pop()
        if _is_setup_call(node):
            found.add(id(node))
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            left += ast.iter_child_nodes(node)
    return found


def possible_setup_calls(tree: ast.Module) -> list[ast.Call]:
    """The ``setup()`` calls of *tree*, a ``setup.py``, that may be the
    build's: those in no function first, then in the order written.

    A call is one in code that may run, of plain ``setup`` or of a module of
    :data:`_SETUP_PACKAGES`, not of another object (``django.setup()``). Where
    there is none, the first such call in code nothing is seen to run, else
    the first of any object. More than one where which of them runs is not
    known: the branches of an ``if``, a ``try`` and its ``except``."""
    code = _RunningCode(tree)
    imported = _imported_names(tree)
    calls = [call for call in code.calls if _is_of_a_build(call, imported)]
    every = list(iter_setup_calls(tree))
    if not calls:
        first = [call for call in every if _is_of_a_build(call, imported)][:1]
        return first or every[:1]
    if not any(_stated_name(call) for call in calls):
        # The file's own setup() may state the name its callers do not.
        within = {id(node) for part in code.wrapped for node in ast.walk(part)}
        if id(every[0]) in within and _stated_name(every[0]):
            return every[:1]
    outside = _outside_functions(tree)
    return sorted(
        calls, key=lambda call: (id(call) not in outside, call.lineno, call.col_offset)
    )


def calls_of_one_project(calls: list[ast.Call]) -> list[ast.Call]:
    """*calls* themselves, or where the names they state as literals differ
    (as projects' names do: PEP 503), those that state the first; one that
    states none (or has a ``**``) agrees with any."""
    names = [_stated_name(call) for call in calls]
    stated = [name for name in names if name is not None]
    if len(set(stated)) < 2:
        return calls
    return [call for call, name in zip(calls, names, strict=True) if name == stated[0]]


def setup_calls(tree: ast.Module) -> list[ast.Call]:
    """The ``setup()`` calls of *tree* that may build the project read:
    :func:`possible_setup_calls`, :func:`calls_of_one_project`."""
    return calls_of_one_project(possible_setup_calls(tree))
