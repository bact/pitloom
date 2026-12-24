# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The modules of a source tree, read and never run: what a name of a
module stands for (a constant, a function, a class, another module).

Reading, not importing, lets the ledger look at a reader whose library is
not installed.

See also: :mod:`scripts.name_ledger.words` (the text an expression can
be) and :mod:`scripts.name_ledger.fields` (the field names).
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    #: The definition of a function, of either kind.
    Function = ast.FunctionDef | ast.AsyncFunctionDef

__all__ = ["FUNCTIONS", "Modules", "Target", "assigned"]

#: The nodes that define a function.
FUNCTIONS: Final = (ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass(frozen=True)
class Target:
    """What a name stands for: the *node* (an expression, a function, a
    class) in the module *module*; no *node* for the module itself."""

    module: str
    node: ast.AST | None


def _module_name(path: Path, root: Path) -> str:
    parts = path.relative_to(root).with_suffix("").parts
    return ".".join(part for part in parts if part != "__init__")


def assigned(node: ast.AST) -> Iterator[tuple[str, ast.expr]]:
    """Each name *node*, when it is an assignment, gives a value, with the
    value."""
    if isinstance(node, ast.Assign):
        targets, value = node.targets, node.value
    elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value:
        targets, value = [node.target], node.value
    else:
        return
    for target in targets:
        if isinstance(target, ast.Name):
            yield target.id, value


class Modules:
    """Every module under *root*, by its dotted name."""

    def __init__(self, root: Path) -> None:
        self.trees: dict[str, ast.Module] = {}
        self._packages: set[str] = set()
        self._names: dict[str, dict[str, Target | tuple[str, str]]] = {}
        for path in sorted(root.rglob("*.py")):
            name = _module_name(path, root)
            self.trees[name] = ast.parse(path.read_bytes(), filename=path.name)
            if path.name == "__init__.py":
                self._packages.add(name)
        for name, tree in self.trees.items():
            self._names[name] = dict(self._bound(name, tree))

    def _bound(
        self, module: str, tree: ast.Module
    ) -> Iterator[tuple[str, Target | tuple[str, str]]]:
        """Each name the module binds, with what it stands for; an import
        as the module and the name it takes."""
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                source = self._source(module, node)
                for alias in node.names:
                    yield alias.asname or alias.name, (source, alias.name)
        for statement in tree.body:
            if isinstance(statement, (*FUNCTIONS, ast.ClassDef)):
                yield statement.name, Target(module, statement)
            else:
                for name, value in assigned(statement):
                    yield name, Target(module, value)

    def _source(self, module: str, node: ast.ImportFrom) -> str:
        """The module *node* imports from, a relative one made absolute."""
        if not node.level:
            return node.module or ""
        parts = module.split(".")
        up = node.level - (1 if module in self._packages else 0)
        base = parts[: len(parts) - up]
        return ".".join([*base, *([node.module] if node.module else [])])

    def constants(self, package: str) -> dict[str, str]:
        """Each text a module of *package* gives a constant of its own, with
        the first such module."""
        found: dict[str, str] = {}
        for module, names in sorted(self._names.items()):
            if module == package or module.startswith(f"{package}."):
                for bound in names.values():
                    node = bound.node if isinstance(bound, Target) else None
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        found.setdefault(node.value, module)
        return found

    def find(self, module: str, name: str) -> Target | None:
        """What *name* stands for in *module*, followed through every
        import; ``None`` outside the tree."""
        seen: set[tuple[str, str]] = set()
        while (module, name) not in seen:
            seen.add((module, name))
            bound = self._names.get(module, {}).get(name)
            if isinstance(bound, Target):
                return bound
            if bound is None:
                inner = f"{module}.{name}"
                return Target(inner, None) if inner in self.trees else None
            module, name = bound
        return None

    def resolve(self, module: str, node: ast.expr) -> Target | None:
        """What the dotted name *node* stands for in *module*."""
        if isinstance(node, ast.Name):
            return self.find(module, node.id)
        if isinstance(node, ast.Attribute):
            base = self.resolve(module, node.value)
            if base is not None and base.node is None:
                return self.find(base.module, node.attr)
        return None
