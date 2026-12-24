# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The field names a source tree can write, read from the code.

No registry holds them. A field name is what the code gives as the
``field`` of a claim, a stand-in or a conflict, or as the key of a
``provenance`` map; one passed through a function's parameter is followed
to each call of that function. What stays unknown is an :class:`Unread`
place, never left out in silence.

See also: :mod:`scripts.name_ledger.words` and
:mod:`scripts.name_ledger.names` (the ledger's other names).
"""

from __future__ import annotations

import ast
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Final

from pitloom.core.model_keys import HYPERPARAMETER_PREFIX, PROPERTY_PREFIX
from scripts.name_ledger.modules import FUNCTIONS, Modules
from scripts.name_ledger.words import (
    RUN_TIME,
    SCOPES,
    Param,
    Place,
    Unknown,
    parameters,
    words,
)

__all__ = ["Fields", "Unread", "read_fields"]

#: The records whose ``field`` is a field name.
_RECORDS: Final = frozenset({"Claim", "ConflictRecord", "StandIn"})
#: The record of a field an enrichment run added: its maker ``of`` takes
#: the field name first.
_ENRICHED: Final = "EnrichedField"
#: The parameter and the attribute that hold a field name.
_FIELD: Final = "field"
#: The key that makes a dict literal the statement of a record.
_SCHEMA: Final = "schema"
#: How the code names a map whose keys are the last part of a field name
#: -> what comes before the key.
_MAPS: Final = {
    "properties": f"{PROPERTY_PREFIX}.",
    "hyperparameters": f"{HYPERPARAMETER_PREFIX}.",
    "extra_data": "extra_data.",
    "extra_lists": "extra_list.",
}
#: How the name of a map of provenance entries ends; its keys are the
#: field names themselves.
_ENTRIES: Final = "provenance"


@dataclass(frozen=True, order=True)
class Unread:
    """A place of the code whose field name is known only at run time."""

    module: str
    function: str
    text: str


@dataclass
class Fields:
    """The field names found, each with the modules that give it, and the
    places left :class:`Unread`."""

    names: dict[str, set[str]] = field(default_factory=dict)
    unread: set[Unread] = field(default_factory=set)


@dataclass(frozen=True)
class _Node:
    """A node of the tree and where it is."""

    node: ast.AST
    place: Place


def _nodes(module: str, tree: ast.Module) -> Iterator[_Node]:
    waiting: list[tuple[ast.AST, tuple[ast.AST, ...]]] = [(tree, ())]
    while waiting:
        node, scopes = waiting.pop()
        yield _Node(node, Place(module, scopes))
        inner = (*scopes, node) if isinstance(node, SCOPES) else scopes
        waiting += [(child, inner) for child in ast.iter_child_nodes(node)]


def _prefix(name: str) -> str | None:
    """What comes before a key of the map named *name* in a field name;
    ``None`` for any other map."""
    return "" if name.lower().endswith(_ENTRIES) else _MAPS.get(name)


def _map_prefix(node: ast.expr) -> str | None:
    """:func:`_prefix` of the map the expression *node* names."""
    if isinstance(node, ast.Name):
        return _prefix(node.id)
    return _prefix(node.attr) if isinstance(node, ast.Attribute) else None


def _literals(node: ast.AST) -> Iterator[tuple[str | None, ast.expr | None]]:
    """The prefix and the value of each map *node* gives a value."""
    if isinstance(node, ast.Assign):
        for target in node.targets:
            yield _map_prefix(target), node.value
    elif isinstance(node, ast.AnnAssign):
        yield _map_prefix(node.target), node.value
    elif isinstance(node, ast.keyword):
        yield _prefix(node.arg or ""), node.value


def _map_keys(node: ast.AST) -> Iterator[tuple[str, ast.expr]]:
    """Each key *node* gives a map whose keys :func:`_prefix` knows."""
    prefix: str | None = None
    if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
        prefix = _map_prefix(node.value)
        if prefix is not None:
            yield prefix, node.slice
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        prefix = _map_prefix(node.func.value)
        if node.func.attr == "setdefault" and prefix is not None:
            yield prefix, node.args[0]
    for prefix, value in _literals(node):
        if prefix is not None and isinstance(value, ast.Dict):
            yield from ((prefix, key) for key in value.keys if key is not None)


# pylint: disable-next=too-few-public-methods
class _Reader:
    """One reading of a tree: a work list of function parameters that take
    a field name."""

    def __init__(self, modules: Modules) -> None:
        self.modules = modules
        self.found = Fields()
        self._waiting: list[tuple[Param, str]] = []
        self._followed: set[tuple[int, str, str]] = set()
        self._calls: dict[int | str, list[_Node]] = {}
        self._nodes = [
            node for name, tree in modules.trees.items() for node in _nodes(name, tree)
        ]
        self._home = {
            id(item.node): item.place.module
            for item in self._nodes
            if isinstance(item.node, FUNCTIONS)
        }
        self._index_calls()

    def _index_calls(self) -> None:
        """Every call, by the function it is of: a function of the tree by
        its definition, a method by its name."""
        for item in self._nodes:
            if not isinstance(item.node, ast.Call):
                continue
            called = item.node.func
            target = self.modules.resolve(item.place.module, called)
            if target is not None and target.node is not None:
                self._calls.setdefault(id(target.node), []).append(item)
            name = called.id if isinstance(called, ast.Name) else None
            if isinstance(called, ast.Attribute):
                name = called.attr
            self._calls.setdefault(name or "", []).append(item)

    def _take(self, place: Place, node: ast.expr, prefix: str = "") -> None:
        """Note each field name *node*, after *prefix*, can be."""
        if isinstance(node, ast.Attribute) and node.attr == _FIELD:
            return  # The claim it is read from was made elsewhere.
        for word in words(self.modules, place, node):
            if isinstance(word, Param):
                self._waiting.append((word, prefix + word.before))
            elif isinstance(word, Unknown) and prefix:
                self._name(place, prefix + RUN_TIME)
            elif isinstance(word, Unknown):
                self._unread(place, word.text)
            elif word.startswith(RUN_TIME) and not prefix:
                self._unread(place, word)
            elif word:
                self._name(place, prefix + word)

    def _name(self, place: Place, name: str) -> None:
        self.found.names.setdefault(name, set()).add(place.module)

    def _unread(self, place: Place, text: str) -> None:
        names = [s.name for s in place.scopes if isinstance(s, FUNCTIONS)]
        self.found.unread.add(Unread(place.module, ".".join(names), text))

    def _calls_named(self, name: str) -> Iterator[tuple[Place, ast.Call]]:
        for item in self._calls.get(name, ()):
            if isinstance(item.node, ast.Call):
                yield item.place, item.node

    def _records(self) -> Iterator[tuple[Place, ast.expr]]:
        """The ``field`` of each record made, or copied with another."""
        for name in (*sorted(_RECORDS), "replace"):
            for place, call in self._calls_named(name):
                yield from ((place, k.value) for k in call.keywords if k.arg == _FIELD)
        for place, call in self._calls_named("of"):
            if ast.unparse(call.func) == f"{_ENRICHED}.of" and call.args:
                yield place, call.args[0]

    def _statements(self) -> None:
        """Wait for the ``field`` of a statement of ``conflict/1``, a
        parameter of the function that builds it."""
        for item in self._nodes:
            if isinstance(item.node, ast.Dict):
                keys = {
                    key.value: value
                    for key, value in zip(item.node.keys, item.node.values, strict=True)
                    if isinstance(key, ast.Constant)
                }
                if _SCHEMA in keys and _FIELD in keys:
                    self._take(item.place, keys[_FIELD])

    def _calls_of(self, param: Param) -> Iterable[_Node]:
        """The calls of the function of *param*; of a method or an inner
        function, those in its own module."""
        direct = self._calls.get(id(param.function))
        if direct is not None:
            return direct
        home = self._home[id(param.function)]
        return [
            item
            for item in self._calls.get(param.function.name, ())
            if item.place.module == home
        ]

    def _follow(self, param: Param, prefix: str) -> None:
        """Note what each call gives *param*, after *prefix*."""
        key = (id(param.function), param.name, prefix)
        if key in self._followed:
            return
        self._followed.add(key)
        names = parameters(param.function)
        if names[0] in ("self", "cls"):
            names = names[1:]
        for item in self._calls_of(param):
            call = item.node
            if isinstance(call, ast.Call):
                given = dict(zip(names, call.args, strict=False))
                given.update({k.arg: k.value for k in call.keywords if k.arg})
                if param.name in given:
                    self._take(item.place, given[param.name], prefix)

    def read(self) -> Fields:
        """The field names of the whole tree."""
        for place, node in self._records():
            self._take(place, node)
        self._statements()
        for item in self._nodes:
            for prefix, key in _map_keys(item.node):
                self._take(item.place, key, prefix)
        while self._waiting:
            self._follow(*self._waiting.pop())
        return self.found


def read_fields(modules: Modules) -> Fields:
    """The field names the *modules* can write."""
    return _Reader(modules).read()
