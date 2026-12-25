# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The field names the reading finds and no code writes, each with the
reason, which is looked up in the code on every run.

A reader can take a key of its table and then make no claim of it. The
names are few, so they are listed here; a name whose reason is gone from
the code stops the script, and one found in another module than those
named is listed in the ledger again.

See also: :mod:`scripts.name_ledger.names` (which leaves the names out).
"""

from __future__ import annotations

import ast
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from scripts.name_ledger.modules import FUNCTIONS, Modules

if TYPE_CHECKING:
    from scripts.name_ledger.modules import Function

__all__ = ["EXCLUDED", "Excluded", "excluded_names"]


@dataclass(frozen=True)
class Excluded:
    """The field *name*, whose *key* the *function* of the first of
    *modules* makes no claim of; *modules* are all that have the name.

    With *tests*, the claims are made in branches by just those tests, and
    *key* is in none of the *tables* they ask (a table of the module, or a
    map one of the modules fills). With none, the function skips the key by
    a test of its own (``if key == ...:``, ending in ``continue``)."""

    name: str
    key: str
    modules: tuple[str, ...]
    function: str
    tests: tuple[str, ...] = ()
    tables: tuple[str, ...] = ()


_HUB: Final = "pitloom.extract.remote"
_PARTS: Final = ("shared", "_API_PARTS", "_CARD_PARTS", "_TOKENIZER_PARTS")
EXCLUDED: Final = (
    *(
        Excluded(
            f"extra_data.{key}",
            key,
            (f"{_HUB}._hub_part_claims", f"{_HUB}.huggingface_field", *more),
            "extra_data_claims",
            tuple(f"key in {table}" for table in _PARTS),
            _PARTS,
        )
        for key, more in (
            ("hf.url", ()),
            ("hf.license_name", ()),
            # A card in the model's folder: the value kept, with no claim.
            ("hf.license_raw", ("pitloom.enrich.readme",)),
        )
    ),
    Excluded(
        "property.keras_version",
        "keras_version",
        ("pitloom.extract.ai_model.keras_config",),
        "read_metadata",
    ),
)


def _ifs(function: Function) -> list[ast.If]:
    return [node for node in ast.walk(function) if isinstance(node, ast.If)]


def _skips(function: Function, key: str) -> bool:
    """Whether *function* passes over *key* by a test of its own."""
    return any(
        ast.unparse(node.test) == f"key == {key!r}"
        and isinstance(node.body[-1], ast.Continue)
        for node in _ifs(function)
    )


def _given(node: ast.AST, table: str) -> list[ast.expr]:
    """What *node* puts in the map *table*: its value, a key, or the
    arguments of a call of one of its methods."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return node.args if _is(node.func.value, table) else []
    if not isinstance(node, (ast.Assign, ast.AnnAssign)) or node.value is None:
        return []
    found: list[ast.expr] = []
    for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
        if isinstance(target, ast.Subscript) and _is(target.value, table):
            found.append(target.slice)
        elif _is(target, table):
            found.append(node.value)
    return found


def _holds(tree: ast.Module, table: str, key: str) -> bool:
    """Whether *tree* gives the map *table* the key *key*: in what it
    assigns to that name, or as a key written to it."""
    given = (value for node in ast.walk(tree) for value in _given(node, table))
    return any(
        isinstance(part, ast.Constant) and part.value == key
        for value in given
        for part in ast.walk(value)
    )


def _is(node: ast.expr, name: str) -> bool:
    return isinstance(node, ast.Name) and node.id == name


def _stands(modules: Modules, one: Excluded) -> bool:
    """Whether the reason of *one* is still in the code."""
    target = modules.find(one.modules[0], one.function)
    if target is None or not isinstance(target.node, FUNCTIONS):
        return False
    if not one.tests:
        return _skips(target.node, one.key)
    tests = {ast.unparse(node.test) for node in _ifs(target.node)}
    return tests == set(one.tests) and not any(
        _holds(modules.trees[module], table, one.key)
        for module in one.modules
        for table in one.tables
    )


def excluded_names(modules: Modules, found: Mapping[str, set[str]]) -> frozenset[str]:
    """The names of *found* (each with its modules) to leave out.

    Raises:
        ValueError: The reason of a listed name is gone from the code, or
            the reading no longer finds the name: its entry must go.
    """
    names = set()
    for one in EXCLUDED:
        if one.name not in found:
            raise ValueError(f"{one.name}: excluded and not found; remove it")
        if not _stands(modules, one):
            raise ValueError(
                f"{one.name}: excluded, but {one.modules[0]}.{one.function} no "
                "longer leaves it out; remove it from exclusions.py"
            )
        if found[one.name] <= set(one.modules):
            names.add(one.name)
    return frozenset(names)
