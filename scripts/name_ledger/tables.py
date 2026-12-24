# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The items of a table of the code: a constant of a module, a list or a
map a function builds, or the one a caller hands to a parameter.

What is added to a table later (``append``, ``insert``, ``extend``,
``update``, ``+=``, a key written) is an item too; what is added and
cannot be told stays an item of its own, so that a reader of the table
finds an unknown there, not nothing.

See also: :mod:`scripts.name_ledger.words` (the texts of an item).
"""

from __future__ import annotations

import ast
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Final

from scripts.name_ledger.modules import FUNCTIONS, Modules, Target, assigned

if TYPE_CHECKING:
    from scripts.name_ledger.modules import Function

__all__ = [
    "DEPTH",
    "SCOPES",
    "Param",
    "Place",
    "Unknown",
    "constant",
    "defaults",
    "given_to",
    "items_of",
    "nodes_in",
    "parameters",
]

#: What binds a name for the code in it.
SCOPES: Final = (
    *(ast.FunctionDef, ast.AsyncFunctionDef, ast.For),
    *(ast.DictComp, ast.GeneratorExp, ast.ListComp, ast.SetComp),
)
#: A call that only wraps the table it is given.
_WRAPPERS: Final = frozenset(
    {"MappingProxyType", "dict", "frozenset", "list", "set", "sorted", "tuple"}
)
#: How many names, tables and helpers one expression is followed through.
DEPTH: Final = 12


@dataclass(frozen=True)
class Param:
    """The parameter *name* of *function*, after the text *before*."""

    function: Function
    name: str
    before: str = ""


@dataclass(frozen=True)
class Unknown:
    """An expression whose text is known only at run time."""

    text: str


if TYPE_CHECKING:
    #: One text an expression can be.
    Word = str | Param | Unknown


@dataclass(frozen=True)
class Place:
    """Where an expression is: its *module*, the functions and loops
    around it (*scopes* of :data:`SCOPES`, the innermost last), and what
    the parameters of a helper being followed are *given*, as texts and
    (*tables*) as the expressions themselves, each with its place."""

    module: str
    scopes: tuple[ast.AST, ...] = ()
    given: Mapping[str, tuple[Word, ...]] = field(default_factory=dict)
    tables: Mapping[str, tuple[Place, ast.expr]] = field(default_factory=dict)
    depth: int = 0

    def deeper(self, target: Target) -> Place:
        """The place of the definition *target*."""
        return Place(target.module, depth=self.depth + 1)


def parameters(function: Function) -> list[str]:
    """The names of the parameters of *function*, those given by position
    first."""
    args = function.args
    return [a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)]


def defaults(function: Function) -> Iterator[tuple[str, ast.expr]]:
    """What each parameter of *function* is when a call does not say."""
    args = function.args
    placed = [arg.arg for arg in (*args.posonlyargs, *args.args)]
    yield from zip(reversed(placed), reversed(args.defaults), strict=False)
    for arg, value in zip(args.kwonlyargs, args.kw_defaults, strict=True):
        if value is not None:
            yield arg.arg, value


def nodes_in(place: Place, tree: ast.AST) -> Iterator[tuple[Place, ast.AST]]:
    """Each node of *tree*, itself at *place*, with its own place."""
    waiting: list[tuple[ast.AST, tuple[ast.AST, ...]]] = [(tree, place.scopes)]
    while waiting:
        node, scopes = waiting.pop()
        yield replace(place, scopes=scopes), node
        inner = (*scopes, node) if isinstance(node, SCOPES) else scopes
        waiting += [(child, inner) for child in ast.iter_child_nodes(node)]


def constant(modules: Modules, place: Place, node: ast.expr) -> tuple[Place, ast.expr]:
    """*node*, or the value of the module constant it names, through the
    calls that only wrap a table."""
    while place.depth < DEPTH:
        if isinstance(node, ast.Call) and node.args:
            called = node.func
            name = called.id if isinstance(called, ast.Name) else ""
            if name not in _WRAPPERS:
                break
            node = node.args[0]
            continue
        target = modules.resolve(place.module, node)
        if target is None or not isinstance(target.node, ast.expr):
            break
        place, node = place.deeper(target), target.node
    return place, node


def given_to(scope: ast.AST, name: str) -> Iterator[ast.expr]:
    """Each value *scope* gives *name*."""
    for node in ast.walk(scope):
        for bound, value in assigned(node):
            if bound == name:
                yield value


#: The expressions that state the items of a table.
_LITERALS: Final = (ast.Tuple, ast.List, ast.Set, ast.Dict)


def _names(node: ast.AST, name: str) -> bool:
    return isinstance(node, ast.Name) and node.id == name


def _pair(key: ast.expr, value: ast.expr) -> list[ast.expr]:
    return [ast.Dict([key], [value])]


def _added(node: ast.AST, name: str) -> tuple[list[ast.expr], list[ast.expr]]:
    """What *node* adds to the table *name*: items, and tables of items."""
    if isinstance(node, ast.AugAssign) and _names(node.target, name):
        return [], [node.value]
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Subscript) and _names(target.value, name):
                return [], _pair(target.slice, node.value)
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if _names(node.func.value, name):
            return _added_by(node.func.attr, node.args)
    return [], []


def _added_by(how: str, args: list[ast.expr]) -> tuple[list[ast.expr], list[ast.expr]]:
    """:func:`_added` of a call of the method *how* of the table."""
    if how in ("append", "add", "insert"):
        return args[-1:], []
    if how == "setdefault":
        return [], _pair(args[0], args[-1])
    return [], args if how in ("extend", "update") else []


def _local(
    modules: Modules, place: Place, name: str, part: str
) -> list[tuple[Place, ast.expr]] | None:
    """The items of the table *name* the innermost function builds, or
    ``None`` when it starts none by a literal."""
    functions = [i for i, s in enumerate(place.scopes) if isinstance(s, FUNCTIONS)]
    if not functions or place.depth >= DEPTH:
        return None
    scope = place.scopes[functions[-1]]
    if not any(isinstance(table, _LITERALS) for table in given_to(scope, name)):
        return None
    found: list[tuple[Place, ast.expr]] = []
    outer = place.scopes[: functions[-1]]
    around = replace(place, scopes=outer, depth=place.depth + 1)
    for where, node in nodes_in(around, scope):
        items, tables = _added(node, name)
        found += [(where, item) for item in items]
        tables += [value for bound, value in assigned(node) if bound == name]
        for table in tables:
            items_in = items_of(modules, where, table, part)
            found += [(where, table)] if items_in is None else items_in
    return found


def items_of(
    modules: Modules, place: Place, node: ast.expr, part: str = "keys"
) -> list[tuple[Place, ast.expr]] | None:
    """The items a loop over *node* takes (of a map, its *part*), or
    ``None`` when *node* is no table of the code."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if node.func.attr in ("items", "keys", "values") and not node.args:
            part, node = node.func.attr, node.func.value
    if isinstance(node, ast.Name):
        local = _local(modules, place, node.id, part)
        if local is not None:
            return local
        if node.id in place.tables:
            return items_of(modules, *place.tables[node.id], part)
    place, node = constant(modules, place, node)
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return [(place, item) for item in node.elts]
    if not isinstance(node, ast.Dict):
        return None
    found: list[tuple[Place, ast.expr]] = []
    for key, value in zip(node.keys, node.values, strict=True):
        if key is None:
            spread = items_of(modules, place, value, part)
            if spread is None:
                return None
            found += spread
            continue
        pair = ast.Tuple([key, value], ast.Load())
        found.append((place, {"keys": key, "values": value}.get(part, pair)))
    return found
