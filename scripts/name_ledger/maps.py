# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The maps whose keys are field names, whatever the code calls them.

A map is known where it ends: in an attribute, a parameter or a keyword
named ``provenance`` (or as one of :data:`PREFIXES`). From there each
expression is followed back to what makes it (a variable, a parameter's
callers, what a function returns, a map spread or merged into it) and on
to each function the variable is handed to. Every key written on the way
is read; what the way cannot be followed through is an entry of
:attr:`Maps.lost`, never left out in silence.

See also: :mod:`scripts.name_ledger.fields` (the reader of the keys).
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pitloom.core.model_keys import HYPERPARAMETER_PREFIX, PROPERTY_PREFIX
from scripts.name_ledger.code import Code, Node, arguments, positional
from scripts.name_ledger.modules import FUNCTIONS
from scripts.name_ledger.tables import Place, parameters

if TYPE_CHECKING:
    from scripts.name_ledger.modules import Function

__all__ = ["Maps"]

#: The name the map of the entries has where it ends.
_ENTRIES: Final = "provenance"
#: The name of a map -> what comes before a key of it in a field name.
PREFIXES: Final = {
    _ENTRIES: "",
    "properties": f"{PROPERTY_PREFIX}.",
    "hyperparameters": f"{HYPERPARAMETER_PREFIX}.",
    "extra_data": "extra_data.",
    "extra_lists": "extra_list.",
}
#: The calls that copy the map they are given.
_COPIES: Final = frozenset({"MappingProxyType", "dict", "copy", "deepcopy"})
#: The calls that make an empty map, or none.
_EMPTY: Final = frozenset({"field"})
#: The names of the types that are no map, and hold none.
_NO_MAP: Final = frozenset(
    {"str", "int", "bool", "float", "tuple", "list", "set", "frozenset", "Sequence"}
)
#: The methods that write to a map.
_WRITES: Final = frozenset({"setdefault", "update"})


@dataclass(frozen=True)
class _Variable:
    """The variable *name* of the function (or module) *owner*, the map of
    the *prefix*; *handed* when a map was handed to it, so that only what
    is written to it counts, not what else it is given. With an *index*
    the map is that item of the variable, a tuple."""

    owner: int | str
    name: str
    prefix: str
    index: int | None = None
    handed: bool = False


def _binds(function: Function) -> frozenset[str]:
    """The names *function* binds."""
    stored = (
        node.id
        for node in ast.walk(function)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    )
    return frozenset((*parameters(function), *stored))


def _is_map(annotation: ast.expr | None) -> bool:
    """Whether what *annotation* describes can be a map: it is, unless each
    name in it is of a type that is none."""
    if annotation is None:
        return True
    said = {n.id for n in ast.walk(annotation) if isinstance(n, ast.Name)}
    return not said <= _NO_MAP


def _annotation(called: ast.AST | None, name: str) -> ast.expr | None:
    """The annotation of the parameter or the field *name* of *called*."""
    if isinstance(called, FUNCTIONS):
        args = called.args
        for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs):
            if arg.arg == name:
                return arg.annotation
    elif isinstance(called, ast.ClassDef):
        for item in called.body:
            if isinstance(item, ast.AnnAssign) and ast.unparse(item.target) == name:
                return item.annotation
    return None


def _targets(node: ast.AST) -> Iterator[tuple[ast.expr, ast.expr, int | None]]:
    """Each target *node* gives a value, with the value, and which of the
    value's items it is when several are taken from it."""
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, (ast.Tuple, ast.List)):
                for index, item in enumerate(target.elts):
                    yield item, node.value, index
            else:
                yield target, node.value, None
    elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)):
        if node.value is not None:
            yield node.target, node.value, None


# pylint: disable-next=too-few-public-methods
class Maps:
    """The keys written to the maps of field names in *code*: *keys*, each
    with its place and what comes before it, and the expressions *lost*,
    which could not be followed."""

    def __init__(self, code: Code) -> None:
        self.keys: list[tuple[Place, str, ast.expr]] = []
        self.lost: list[tuple[Place, str, ast.expr]] = []
        self._code = code
        self._bound: dict[int, frozenset[str]] = {}
        self._uses: dict[str, list[Node]] = {}
        self._seen: set[_Variable] = set()
        self._returned: set[tuple[int, str, int | None]] = set()
        self._waiting: list[_Variable] = []
        self._functions: dict[int, Function] = {}
        for item in code.nodes:
            self._index(item)
        for item in code.nodes:
            self._start(item)
        while self._waiting:
            self._variable(self._waiting.pop())

    def _index(self, item: Node) -> None:
        """Hold *item* by each variable it writes to or hands on."""
        node = item.node
        if isinstance(node, FUNCTIONS):
            self._functions[id(node)] = node
            self._bound[id(node)] = _binds(node)
        named: list[ast.expr] = []
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
            named = [node.value]
        elif isinstance(node, ast.Call):
            named = [*node.args, *(k.value for k in node.keywords)]
            if isinstance(node.func, ast.Attribute):
                named.append(node.func.value)
        elif isinstance(node, ast.AugAssign):
            named = [node.target]
        for target, value, _ in _targets(node):
            named += [target, value]
        for name in {n.id for n in named if isinstance(n, ast.Name)}:
            self._uses.setdefault(name, []).append(item)

    def _start(self, item: Node) -> None:
        """Take each map that ends in *item*, by its name there."""
        node, place = item.node, item.place
        if isinstance(node, FUNCTIONS):
            for name in PREFIXES.keys() & set(parameters(node)):
                if _is_map(_annotation(node, name)):
                    self._track(_Variable(id(node), name, PREFIXES[name]))
        elif isinstance(node, ast.Call):
            self._start_call(place, node)
        self._start_given(item)
        base = _written(node)
        if isinstance(base, ast.Attribute) and base.attr in PREFIXES:
            self._write(place, node, PREFIXES[base.attr])
        elif isinstance(base, ast.Name) and base.id in PREFIXES:
            self._write(place, node, PREFIXES[base.id])
            if self._is_bound(place, base.id):
                self._name(place, base, PREFIXES[base.id])

    def _start_call(self, place: Place, call: ast.Call) -> None:
        """Take each map *call* hands on, by its name there or by the name
        of the parameter it is given to."""
        called = self._code.called(place, call)
        for name, value in arguments(called, call).items():
            if not _is_map(_annotation(called, name)):
                continue
            prefix = _aliased(value)
            if prefix is not None and isinstance(called, FUNCTIONS):
                self._track(_Variable(id(called), name, prefix, handed=True))
            if name in PREFIXES:
                self._expression(place, value, PREFIXES[name])

    def _start_given(self, item: Node) -> None:
        """Take each map *item* gives an attribute or a variable named as
        one, and each other variable it gives such a map (an alias); a
        variable named as one only with a map stated in place, as a text
        can have that name too."""
        for target, value, index in _targets(item.node):
            prefix = _aliased(value, index)
            if prefix is not None and isinstance(target, ast.Name):
                self._name(item.place, target, prefix, handed=True)
            if isinstance(target, ast.Attribute) and target.attr in PREFIXES:
                self._expression(item.place, value, PREFIXES[target.attr], index)
            elif isinstance(target, ast.Name) and target.id in PREFIXES:
                if isinstance(value, (ast.Dict, ast.DictComp)):
                    self._name(item.place, target, PREFIXES[target.id])

    def _owner(self, place: Place, name: str) -> int | str:
        """The function around *place* that binds *name*, else its module."""
        for scope in reversed(place.scopes):
            if name in self._bound.get(id(scope), ()):
                return id(scope)
        return place.module

    def _is_bound(self, place: Place, name: str) -> bool:
        """Whether the tree says what *name* is at *place*."""
        owner = self._owner(place, name)
        return isinstance(owner, int) or bool(self._code.modules.find(owner, name))

    def _track(self, variable: _Variable) -> None:
        if variable not in self._seen:
            self._seen.add(variable)
            self._waiting.append(variable)

    def _name(
        self,
        place: Place,
        node: ast.Name,
        prefix: str,
        index: int | None = None,
        *,
        handed: bool = False,
    ) -> None:
        """Take the variable, or the constant of a module, *node* names."""
        owner = self._owner(place, node.id)
        variable = _Variable(owner, node.id, prefix, index, handed)
        if isinstance(owner, int):
            self._track(variable)
            return
        target = self._code.modules.find(place.module, node.id)
        if target is None or not isinstance(target.node, ast.expr):
            self.lost.append((place, prefix, node))
        elif target.module == place.module:
            self._track(variable)
        else:
            self._expression(Place(target.module), target.node, prefix, index)

    def _variable(self, variable: _Variable) -> None:
        """Take each value the *variable* is given, each write to it and
        each function it is handed to."""
        function = None
        if isinstance(variable.owner, int) and not variable.handed:
            function = self._functions[variable.owner]
        if function is not None and variable.name in parameters(function):
            for place, given in self._code.given(function):
                if variable.name in given:
                    value = given[variable.name]
                    self._expression(place, value, variable.prefix, variable.index)
        for item in self._uses.get(variable.name, ()):
            if self._owner(item.place, variable.name) == variable.owner:
                self._use(item, variable)

    def _use(self, item: Node, variable: _Variable) -> None:
        """Take the use *item* makes of the *variable*."""
        node, place = item.node, item.place

        def named(value: ast.expr | None) -> bool:
            return isinstance(value, ast.Name) and value.id == variable.name

        for target, value, index in _targets(node):
            if named(target) and not variable.handed:
                taken = variable.index if index is None else index
                self._expression(place, value, variable.prefix, taken)
        if variable.index is None:
            self._written_to(item, variable.prefix, named)

    def _written_to(
        self, item: Node, prefix: str, named: Callable[[ast.expr | None], bool]
    ) -> None:
        """Take what *item* writes to the map *named* tells, and follow the
        map where *item* hands it on."""
        node, place = item.node, item.place
        if named(_written(node)):
            self._write(place, node, prefix)
        if isinstance(node, ast.Call):
            called = self._code.called(place, node)
            if isinstance(called, FUNCTIONS):
                for name, value in arguments(called, node).items():
                    if named(value):
                        self._track(_Variable(id(called), name, prefix, handed=True))
        for target, value, _ in _targets(node):
            if named(value) and isinstance(target, ast.Name):
                self._name(place, target, prefix, handed=True)

    def _write(self, place: Place, node: ast.AST, prefix: str) -> None:
        """Take what *node*, a write to a map, writes to it."""
        if isinstance(node, ast.Subscript):
            self.keys.append((place, prefix, node.slice))
        elif isinstance(node, ast.AugAssign):
            self._expression(place, node.value, prefix)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "setdefault":
                self.keys.append((place, prefix, node.args[0]))
            else:
                self._copied(place, node, prefix)

    def _copied(self, place: Place, call: ast.Call, prefix: str) -> None:
        """Take what *call* puts in a map: the maps it is given, and its
        keywords as keys."""
        for value in call.args:
            self._expression(place, value, prefix)
        for keyword in call.keywords:
            if keyword.arg is None:
                self._expression(place, keyword.value, prefix)
            else:
                self.keys.append((place, prefix, ast.Constant(keyword.arg)))

    def _expression(
        self, place: Place, node: ast.expr, prefix: str, index: int | None = None
    ) -> None:
        """Take the map *node* is, or the item *index* of it."""
        if index is not None and isinstance(node, ast.Tuple):
            self._expression(place, node.elts[index], prefix)
        elif isinstance(node, ast.Name):
            self._name(place, node, prefix, index)
        elif isinstance(node, ast.Call):
            self._call(place, node, prefix, index)
        elif isinstance(node, (ast.Dict, ast.DictComp)):
            self._literal(place, node, prefix)
        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
            taken = node.slice.value
            if index is None and isinstance(taken, int):
                self._expression(place, node.value, prefix, taken)
            else:
                self.lost.append((place, prefix, node))
        elif _known(node):
            pass
        else:
            parts = _parts(node)
            for part in parts:
                self._expression(place, part, prefix, index)
            if not parts:
                self.lost.append((place, prefix, node))

    def _literal(
        self, place: Place, node: ast.Dict | ast.DictComp, prefix: str
    ) -> None:
        """Take the keys *node* states, and the maps spread into it; of one
        made from the items of another, that other."""
        if isinstance(node, ast.DictComp):
            source = _filtered(node)
            inner = Place(place.module, (*place.scopes, node))
            if source is not None:
                self._expression(place, source, prefix)
            else:
                self.keys.append((inner, prefix, node.key))
            return
        for key, value in zip(node.keys, node.values, strict=True):
            if key is None:
                self._expression(place, value, prefix)
            else:
                self.keys.append((place, prefix, key))

    def _call(
        self, place: Place, node: ast.Call, prefix: str, index: int | None
    ) -> None:
        """Take the map a call gives: a copy, or what the function returns."""
        function = self._code.called(place, node)
        name = ast.unparse(node.func).rpartition(".")[2]
        if isinstance(function, FUNCTIONS):
            if not _is_map(function.returns):
                return
            key = (id(function), prefix, index)
            if key not in self._returned:
                self._returned.add(key)
                inside = self._code.inside(function)
                for value in _returns(function):
                    self._expression(inside, value, prefix, index)
        elif isinstance(function, ast.ClassDef) and index is not None:
            given = arguments(function, node)
            self._expression(place, given[positional(function)[index]], prefix)
        elif name in _COPIES:
            self._copied(place, node, prefix)
            if not node.args and isinstance(node.func, ast.Attribute):
                self._expression(place, node.func.value, prefix)
        elif name not in _EMPTY | _NO_MAP:
            self.lost.append((place, prefix, node))


def _written(node: ast.AST) -> ast.expr | None:
    """The map *node* writes to, when it is a write."""
    if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
        return node.value
    if isinstance(node, ast.AugAssign) and isinstance(node.op, ast.BitOr):
        return node.target
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return node.func.value if node.func.attr in _WRITES else None
    return None


def _parts(node: ast.expr) -> list[ast.expr]:
    """The expressions *node* takes one of, or merges."""
    if isinstance(node, ast.IfExp):
        return [node.body, node.orelse]
    if isinstance(node, ast.BoolOp):
        return node.values
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return [node.left, node.right]
    return [node.value] if isinstance(node, ast.NamedExpr) else []


def _known(node: ast.expr) -> bool:
    """Whether *node* is no map, or one taken wherever it is, by its name."""
    if isinstance(node, ast.Attribute):
        return node.attr in PREFIXES
    return isinstance(node, ast.Constant) and node.value is None


def _aliased(node: ast.expr, index: int | None = None) -> str | None:
    """What comes before a key of the map *node*, or the item *index* of
    it, names or falls back from; ``None`` when it names none."""
    if index is not None:
        node = node.elts[index] if isinstance(node, ast.Tuple) else ast.Constant(None)
    if isinstance(node, ast.Attribute):
        return PREFIXES.get(node.attr)
    if isinstance(node, ast.Name):
        return PREFIXES.get(node.id)
    found = [_aliased(part) for part in _parts(node)]
    return next((prefix for prefix in found if prefix is not None), None)


def _filtered(node: ast.DictComp) -> ast.expr | None:
    """The map of whose items *node* takes some, by their own key."""
    first = node.generators[0]
    pair, items = first.target, first.iter
    if (
        isinstance(pair, ast.Tuple)
        and ast.dump(pair.elts[0]) == ast.dump(node.key).replace("Load()", "Store()")
        and isinstance(items, ast.Call)
        and isinstance(items.func, ast.Attribute)
        and items.func.attr == "items"
    ):
        return items.func.value
    return None


def _returns(function: Function) -> Iterator[ast.expr]:
    """What *function* itself returns, no function in it."""
    waiting: list[ast.AST] = list(function.body)
    while waiting:
        node = waiting.pop()
        if isinstance(node, ast.Return) and node.value is not None:
            yield node.value
        if not isinstance(node, (*FUNCTIONS, ast.Lambda)):
            waiting += ast.iter_child_nodes(node)
