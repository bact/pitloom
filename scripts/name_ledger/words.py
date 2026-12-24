# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The texts an expression of the code can be: a constant, an f-string, a
loop over a table of constants, a call of a one-line helper.

A part known only when the program runs is :data:`RUN_TIME` in the text
it belongs to; an expression that is nothing else is an ``Unknown``, a
parameter of the function it is in a ``Param`` (the caller says it).

See also: :mod:`scripts.name_ledger.tables` (the items of a table).
"""

from __future__ import annotations

import ast
import itertools
from collections.abc import Iterator
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from scripts.name_ledger.modules import FUNCTIONS, Modules
from scripts.name_ledger.tables import (
    DEPTH,
    Param,
    Place,
    Unknown,
    constant,
    given_to,
    items_of,
    parameters,
)

if TYPE_CHECKING:
    from scripts.name_ledger.modules import Function
    from scripts.name_ledger.tables import Word

__all__ = ["RUN_TIME", "words"]

#: A part of a text that is known only when the program runs.
RUN_TIME: Final = "<name>"


def _taken(target: ast.expr, name: str) -> list[int] | None:
    """The way to *name* in the loop target *target*, as indexes."""
    if isinstance(target, ast.Name):
        return [] if target.id == name else None
    if isinstance(target, (ast.Tuple, ast.List)):
        for index, inner in enumerate(target.elts):
            rest = _taken(inner, name)
            if rest is not None:
                return [index, *rest]
    return None


def _loops(scope: ast.AST) -> Iterator[tuple[ast.expr, ast.expr]]:
    """The target and the table of each loop *scope* is, or of each in it
    when it is a function."""
    if isinstance(scope, ast.For):
        yield scope.target, scope.iter
    elif isinstance(scope, FUNCTIONS):
        for node in ast.walk(scope):
            if isinstance(node, (ast.For, ast.comprehension)):
                yield node.target, node.iter
    else:
        for part in getattr(scope, "generators", ()):
            yield part.target, part.iter


def _looped(
    modules: Modules, place: Place, scope: ast.AST, name: str
) -> Iterator[Word]:
    """What *name* is in each loop of *scope* that binds it."""
    for target, table in _loops(scope):
        way = _taken(target, name)
        if way is None:
            continue
        items = items_of(modules, place, table)
        if items is None:
            yield Unknown(name)
            continue
        for inner, node in items:
            for index in way:
                inner, node = constant(modules, inner, node)
                if not isinstance(node, (ast.Tuple, ast.List)):
                    yield Unknown(name)
                    break
                node = node.elts[index]
            else:
                yield from words(modules, inner, node)


def _name(modules: Modules, place: Place, name: str) -> Iterator[Word]:
    """What the name *name* is: given, bound in a function around it (a
    parameter, a loop, a value), or a constant of its module."""
    if name in place.given:
        yield from place.given[name]
        return
    for scope in reversed(place.scopes):
        found = list(_looped(modules, place, scope, name))
        for value in given_to(scope, name):
            inner = replace(place, depth=place.depth + 1)
            found += words(modules, inner, value)
        if found:
            yield from found
            return
        if isinstance(scope, FUNCTIONS) and name in parameters(scope):
            yield Param(scope, name)
            return
    target = modules.find(place.module, name)
    if target is not None and isinstance(target.node, ast.expr):
        yield from words(modules, place.deeper(target), target.node)
    else:
        yield Unknown(name)


def _joined(modules: Modules, place: Place, pieces: list[ast.expr]) -> Iterator[Word]:
    """Each text the *pieces* give one after another: a parameter that ends
    it stays a :class:`Param`, any other part known at run time is
    ``<name>``."""
    choices = [words(modules, place, piece) for piece in pieces]
    for chosen in itertools.product(*choices):
        *first, last = chosen
        text = "".join(_text(word) for word in first)
        if isinstance(last, Param):
            yield replace(last, before=text + last.before)
        else:
            yield text + _text(last)


def _text(word: Word) -> str:
    return word if isinstance(word, str) else RUN_TIME


def _pieces(node: ast.expr) -> list[ast.expr] | None:
    """The parts of an f-string or of a sum of two; ``None`` for any other
    expression."""
    if isinstance(node, ast.JoinedStr):
        return [
            piece.value if isinstance(piece, ast.FormattedValue) else piece
            for piece in node.values
        ]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return [node.left, node.right]
    return None


def _returned(function: Function) -> ast.expr | None:
    """What *function* returns, when that is all it does."""
    body = [
        n
        for n in function.body
        if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
    ]
    only = body[0] if len(body) == 1 else None
    return only.value if isinstance(only, ast.Return) else None


def _called(modules: Modules, place: Place, node: ast.Call) -> Iterator[Word]:
    """What a call gives: a one-line helper's text, a table's values for
    ``.get``, else unknown."""
    if isinstance(node.func, ast.Attribute) and node.func.attr == "get" and node.args:
        items = items_of(modules, place, node.func.value, "values")
        if items is not None:
            for inner, item in items:
                yield from words(modules, inner, item)
            yield from itertools.chain.from_iterable(
                words(modules, place, default) for default in node.args[1:]
            )
            return
    target = modules.resolve(place.module, node.func)
    function = target.node if target is not None else None
    result = _returned(function) if isinstance(function, FUNCTIONS) else None
    if target is None or not isinstance(function, FUNCTIONS) or result is None:
        yield Unknown(ast.unparse(node))
        return
    handed = dict(zip(parameters(function), node.args, strict=False))
    handed.update({k.arg: k.value for k in node.keywords if k.arg})
    inside = Place(
        target.module,
        (function,),
        {name: tuple(words(modules, place, value)) for name, value in handed.items()},
        {name: (place, value) for name, value in handed.items()},
        place.depth + 1,
    )
    yield from words(modules, inside, result)


def _composed(modules: Modules, place: Place, node: ast.expr) -> list[Word] | None:
    """What an expression that chooses or joins others can be; ``None`` for
    any other."""
    pieces = _pieces(node)
    if pieces is not None:
        return list(_joined(modules, place, pieces))
    choices: list[ast.expr] = []
    if isinstance(node, ast.IfExp):
        choices = [node.body, node.orelse]
    elif isinstance(node, ast.BoolOp):
        choices = node.values
    if choices:
        return [w for choice in choices for w in words(modules, place, choice)]
    if isinstance(node, ast.Subscript):
        table = items_of(modules, place, node.value, "values")
        if table is not None:
            return [w for inner, item in table for w in words(modules, inner, item)]
    return None


def _named(modules: Modules, place: Place, node: ast.expr) -> Iterator[Word]:
    """What a name, dotted or not, or a call can be; else unknown."""
    if isinstance(node, ast.Name):
        yield from _name(modules, place, node.id)
    elif isinstance(node, ast.Call):
        yield from _called(modules, place, node)
    else:
        target = modules.resolve(place.module, node)
        if target is not None and isinstance(target.node, ast.expr):
            yield from words(modules, place.deeper(target), target.node)
        else:
            yield Unknown(ast.unparse(node))


def words(modules: Modules, place: Place, node: ast.expr) -> list[Word]:
    """Every text *node*, an expression at *place*, can be; each once, in
    the order found."""
    if place.depth >= DEPTH:
        return [Unknown(ast.unparse(node))]
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else []
    found = _composed(modules, place, node)
    if found is None:
        found = list(_named(modules, place, node))
    return list(dict.fromkeys(found))
