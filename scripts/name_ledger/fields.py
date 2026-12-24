# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The field names a source tree can write, read from the code.

No registry holds them. A field name is what the code gives as the
``field`` of a claim, a stand-in or a conflict, or as a key of a map of
provenance entries, whatever the map is called
(:mod:`scripts.name_ledger.maps`); one passed through a function's parameter is followed
to each call of that function. What stays unknown is an :class:`Unread`
place, never left out in silence.

See also: :mod:`scripts.name_ledger.words` and
:mod:`scripts.name_ledger.names` (the ledger's other names).
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Final

from scripts.name_ledger.code import Code
from scripts.name_ledger.maps import Maps
from scripts.name_ledger.modules import FUNCTIONS, Modules
from scripts.name_ledger.tables import Param, Place, Unknown, defaults
from scripts.name_ledger.words import RUN_TIME, words

if TYPE_CHECKING:
    from scripts.name_ledger.tables import Word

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


def _partly_known(word: Word) -> bool:
    """Whether *word*, or what is before a parameter, is not all known."""
    if isinstance(word, Unknown):
        return True
    return RUN_TIME in (word.before if isinstance(word, Param) else word)


# pylint: disable-next=too-few-public-methods
class _Reader:
    """One reading of a tree: a work list of function parameters that take
    a field name."""

    def __init__(self, modules: Modules) -> None:
        self.modules = modules
        self.found = Fields()
        self._code = Code(modules)
        self._waiting: list[tuple[Param, str]] = []
        self._followed: set[tuple[int, str, str]] = set()

    def _words(self, place: Place, node: ast.expr) -> list[Word]:
        """The texts *node* can be; where a part of one is not known in
        its function, those each call of the function makes of it."""
        found = words(self.modules, place, node)
        if not any(map(_partly_known, found)):
            return found
        around = [s for s in place.scopes if isinstance(s, FUNCTIONS)]
        by_call: list[Word] = []
        for at, given in self._code.given(around[-1]) if around else ():
            handed = {name: (place, value) for name, value in defaults(around[-1])}
            handed.update({name: (at, value) for name, value in given.items()})
            texts = {n: tuple(words(self.modules, *v)) for n, v in handed.items()}
            inside = replace(place, given=texts, tables=handed)
            by_call += words(self.modules, inside, node)
        return list(dict.fromkeys(by_call)) or found

    def _take(self, place: Place, node: ast.expr, prefix: str = "") -> None:
        """Note each field name *node*, after *prefix*, can be."""
        if isinstance(node, ast.Attribute) and node.attr == _FIELD:
            return  # The claim it is read from was made elsewhere.
        for word in self._words(place, node):
            if isinstance(word, Param):
                self._waiting.append((word, prefix + word.before))
            elif isinstance(word, Unknown):
                self._unread(place, word.text, prefix)
            elif word.startswith(RUN_TIME):
                self._unread(place, word, prefix)
            elif word:
                self._name(place, prefix + word)

    def _name(self, place: Place, name: str) -> None:
        while RUN_TIME * 2 in name:
            name = name.replace(RUN_TIME * 2, RUN_TIME)
        self.found.names.setdefault(name, set()).add(place.module)

    def _unread(self, place: Place, text: str, prefix: str = "") -> None:
        """Note a place whose field name is not known, and with a *prefix*
        the name it is a part of."""
        if prefix:
            self._name(place, prefix + RUN_TIME)
        names = [s.name for s in place.scopes if isinstance(s, FUNCTIONS)]
        self.found.unread.add(Unread(place.module, ".".join(names), prefix + text))

    def _records(self) -> Iterator[tuple[Place, ast.expr]]:
        """The ``field`` of each record made, or copied with another."""
        for name in (*sorted(_RECORDS), "replace"):
            for place, call in self._code.calls(name):
                yield from ((place, k.value) for k in call.keywords if k.arg == _FIELD)
        for place, call in self._code.calls("of"):
            if ast.unparse(call.func) == f"{_ENRICHED}.of" and call.args:
                yield place, call.args[0]

    def _statements(self) -> None:
        """Wait for the ``field`` of a statement of ``conflict/1``, a
        parameter of the function that builds it."""
        for item in self._code.nodes:
            if isinstance(item.node, ast.Dict):
                keys = {
                    key.value: value
                    for key, value in zip(item.node.keys, item.node.values, strict=True)
                    if isinstance(key, ast.Constant)
                }
                if _SCHEMA in keys and _FIELD in keys:
                    self._take(item.place, keys[_FIELD])

    def _follow(self, param: Param, prefix: str) -> None:
        """Note what each call gives *param*, after *prefix*."""
        key = (id(param.function), param.name, prefix)
        if key not in self._followed:
            self._followed.add(key)
            for place, given in self._code.given(param.function):
                if param.name in given:
                    self._take(place, given[param.name], prefix)

    def read(self) -> Fields:
        """The field names of the whole tree."""
        for place, node in self._records():
            self._take(place, node)
        self._statements()
        maps = Maps(self._code)
        for place, prefix, key in maps.keys:
            self._take(place, key, prefix)
        for place, prefix, node in maps.lost:
            self._unread(place, ast.unparse(node), prefix)
        while self._waiting:
            self._follow(*self._waiting.pop())
        return self.found


def read_fields(modules: Modules) -> Fields:
    """The field names the *modules* can write."""
    return _Reader(modules).read()
