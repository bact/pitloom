# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The code of a tree as one list of nodes, each with its place, and which
call is of which function.

See also: :mod:`scripts.name_ledger.modules` (what a name stands for) and
:mod:`scripts.name_ledger.maps` (the maps followed through the calls).
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from scripts.name_ledger.modules import FUNCTIONS, Modules
from scripts.name_ledger.tables import Place, nodes_in, parameters

if TYPE_CHECKING:
    from scripts.name_ledger.modules import Function

__all__ = ["Code", "Node", "arguments", "positional"]


@dataclass(frozen=True)
class Node:
    """A node of the tree and where it is."""

    node: ast.AST
    place: Place


def positional(node: ast.AST | None) -> list[str]:
    """What a call of *node*, a function or a class, gives by place."""
    if isinstance(node, ast.ClassDef):
        made = [n for n in node.body if isinstance(n, FUNCTIONS)]
        init = next((n for n in made if n.name == "__init__"), None)
        if init is not None:
            return positional(init)
        return [
            item.target.id
            for item in node.body
            if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)
        ]
    if not isinstance(node, FUNCTIONS):
        return []
    names = parameters(node)
    return names[1:] if names and names[0] in ("self", "cls") else names


class Code:
    """Every node of the *modules*, and the calls among them."""

    def __init__(self, modules: Modules) -> None:
        self.modules = modules
        self.nodes = [
            Node(node, place)
            for name, tree in modules.trees.items()
            for place, node in nodes_in(Place(name), tree)
        ]
        self._calls: dict[int | str, list[Node]] = {}
        self._home: dict[int, Place] = {}
        self._named: dict[str, list[Function]] = {}
        for item in self.nodes:
            if isinstance(item.node, FUNCTIONS):
                self._home[id(item.node)] = item.place
                self._named.setdefault(item.node.name, []).append(item.node)
            elif isinstance(item.node, ast.Call):
                self._index(item, item.node)

    def _index(self, item: Node, call: ast.Call) -> None:
        """Hold *call* by what it calls: a function or a class of the tree
        by its definition, any by its name."""
        target = self.modules.resolve(item.place.module, call.func)
        if target is not None and target.node is not None:
            self._calls.setdefault(id(target.node), []).append(item)
        self._calls.setdefault(_name_of(call.func), []).append(item)

    def calls(self, name: str) -> Iterator[tuple[Place, ast.Call]]:
        """Each call of something named *name*."""
        for item in self._calls.get(name, ()):
            if isinstance(item.node, ast.Call):
                yield item.place, item.node

    def called(self, place: Place, call: ast.Call) -> ast.AST | None:
        """What *call* calls: a function or a class of the tree; a method
        or an inner function when its own module, or the whole tree, has
        one function with that name."""
        target = self.modules.resolve(place.module, call.func)
        if target is not None:
            return target.node
        named = self._named.get(_name_of(call.func), [])
        near = [f for f in named if self._home[id(f)].module == place.module]
        return next((found[0] for found in (near, named) if len(found) == 1), None)

    def given(self, function: Function) -> Iterator[tuple[Place, dict[str, ast.expr]]]:
        """What each call of *function* gives its parameters, by name; of a
        method or an inner function, the calls :meth:`called` finds it by."""
        items = self._calls.get(id(function))
        if items is None:
            items = [
                item
                for item in self._calls.get(function.name, ())
                if isinstance(item.node, ast.Call)
                and self.called(item.place, item.node) is function
            ]
        for item in items:
            if isinstance(item.node, ast.Call):
                yield item.place, arguments(function, item.node)

    def inside(self, function: Function) -> Place:
        """The place of the statements of *function*."""
        home = self._home[id(function)]
        return Place(home.module, (*home.scopes, function))


def arguments(called: ast.AST | None, call: ast.Call) -> dict[str, ast.expr]:
    """What *call* gives *called*, by the name of the parameter."""
    found = dict(zip(positional(called), call.args, strict=False))
    found.update({k.arg: k.value for k in call.keywords if k.arg})
    return found


def _name_of(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    return node.attr if isinstance(node, ast.Attribute) else ""
