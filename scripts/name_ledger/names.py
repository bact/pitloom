# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every name Pitloom's provenance records write, read from the code: the
keys, the markers, the words of each closed list, the settings and the
field names.

No list of names is written here. The keys and the lists come from
:mod:`pitloom.core.claim`, the schemas of :mod:`scripts.claim_schemas`
and the checks of a run record; the field names, which no registry holds,
from :mod:`scripts.name_ledger.fields`.

See also: :mod:`scripts.name_ledger.kinds` (the kinds of name) and
:mod:`scripts.name_ledger.rulings` (what was ruled on a name).
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from pitloom.assemble.spdx3 import _provenance_comment as comment
from pitloom.assemble.spdx3 import _run_record_check as run_record
from pitloom.assemble.spdx3._main_package_provenance import (
    RETIRED_FIELDS,
    SBOM_FIELD_NAMES,
    URLS,
)
from pitloom.assemble.spdx3.dataset import UNWRITTEN_DATASET_FIELDS
from pitloom.core import claim as cm
from pitloom.core import scalar_text
from pitloom.core.claim._string import KEY_ORDER, NUMBERED_KEYS
from pitloom.core.field_conflict import ConflictCandidate, candidate_role
from pitloom.core.provenance_keys import provenance_key_for
from pitloom.core.run_settings import APPLIES_TO_WORDS
from scripts.claim_schemas import records, terms
from scripts.name_ledger import kinds
from scripts.name_ledger.fields import Fields, Unread, read_fields
from scripts.name_ledger.modules import FUNCTIONS, Modules
from scripts.name_ledger.words import Place, words

__all__ = ["Ledger", "Name", "collect", "field_names", "returned_words"]

#: Vocabularies of the code that no record writes: a value's strength is
#: never written, and a reserved word is no word yet.
NOT_WRITTEN: Final = frozenset({"basis-reserved", "value-strength"})
_CLAIM: Final = "pitloom.core.claim"
_COMMENTS: Final = "pitloom.assemble.spdx3._provenance_comment"
_CHECK: Final = "pitloom.assemble.spdx3._run_record_check"
_UNIFY: Final = "pitloom.assemble.spdx3._fragments_unify"
_CONFLICT_1: Final = "pitloom.assemble.spdx3.provenance"
_CANDIDATE: Final = "pitloom.core.field_conflict"
#: The words of a setting's value in the pattern of its shape.
_WORDS: Final = re.compile(r"(?<![\w\[\\.-])[a-z]{2,}(?:-[a-z]+)*(?![\w-])")


@dataclass(frozen=True, order=True)
class Name:
    """One name: its *kind* (of :mod:`scripts.name_ledger.kinds`), the
    *name*, *where* the code defines or gives it, and its *group* (the
    class of a reason or of a technique, else empty)."""

    kind: str
    name: str
    where: tuple[str, ...]
    group: str = ""


@dataclass(frozen=True)
class Ledger:
    """Every name, sorted, and the places of the code whose field name
    could not be read."""

    names: tuple[Name, ...]
    unread: tuple[Unread, ...] = ()


def _claim_keys() -> Iterator[Name]:
    where = (f"{_CLAIM}._string",)
    for key in KEY_ORDER:
        yield Name(
            kinds.CLAIM_KEY, f"{key}-<n>" if key in NUMBERED_KEYS else key, where
        )
    for key in cm.OUTCOME_KEY_ORDER:
        if key not in KEY_ORDER:
            yield Name(kinds.CLAIM_KEY, key, (f"{_CLAIM}._outcome",))


def _properties(schema: object) -> Iterator[tuple[str, Any]]:
    """Each key and its schema of every ``properties`` in *schema*."""
    if isinstance(schema, dict):
        inner = schema.get("properties")
        if isinstance(inner, dict):
            yield from inner.items()
        for value in schema.values():
            yield from _properties(value)
    elif isinstance(schema, list):
        for value in schema:
            yield from _properties(value)


def _statement_keys(modules: Modules, module: str) -> set[str]:
    """The keys of the first statement *module* writes as a literal with a
    ``schema`` and ``candidates``: the record ``conflict/1``, which has no
    schema file."""
    for node in ast.walk(modules.trees[module]):
        if isinstance(node, ast.Dict):
            keys = {k.value for k in node.keys if isinstance(k, ast.Constant)}
            if {"schema", "candidates"} <= keys:
                return {str(key) for key in keys}
    raise ValueError(f"{module}: the statement of conflict/1 is not found")


def _record_keys(modules: Modules) -> Iterator[Name]:
    """The keys of the JSON records; a setting, a default's field and a
    slot, keys too, have kinds of their own."""
    apart = set(run_record.SETTING_VALUE_SHAPES) | set(run_record.DEFAULT_FIELDS)
    apart |= set(_slots())
    found: dict[str, set[str]] = {}
    for file, schema in records.schemas().items():
        for key, _ in _properties(schema):
            found.setdefault(key, set()).add(file.removesuffix(".schema.json"))
    old = _statement_keys(modules, _CONFLICT_1) | set(ConflictCandidate.__annotations__)
    for key in old:
        found.setdefault(key, set()).add("conflict-1")
    for key, files in found.items():
        if key not in apart:
            yield Name(kinds.RECORD_KEY, key, tuple(sorted(files)))


def _markers(modules: Modules) -> Iterator[Name]:
    """The schema marker and the kind word of each record, and the
    prefixes of the comment lines."""
    for file, schema in records.schemas().items():
        for key, kind in (("schema", kinds.MARKER), ("kind", kinds.RECORD_KIND)):
            constant = schema.get("properties", {}).get(key, {}).get("const")
            if constant is not None:
                where = (file.removesuffix(".schema.json"),)
                yield Name(kind, constant, where)
    for node in ast.walk(modules.trees[_CONFLICT_1]):
        if isinstance(node, ast.Name) and node.id == "CONFLICT_SCHEMA_URL":
            for word in words(modules, Place(_CONFLICT_1), node):
                yield Name(kinds.MARKER, str(word), (_CONFLICT_1,))
            break
    for prefix in (
        comment.PROVENANCE_COMMENT_PREFIX,
        comment.CLAIM_COMMENT_PREFIX,
        comment.SOURCE_OUTCOME_COMMENT_PREFIX,
    ):
        yield Name(kinds.PREFIX, prefix.strip(), (_COMMENTS,))


def _vocabularies(modules: Modules) -> Iterator[Name]:
    defined = modules.constants(_CLAIM)
    for vocabulary in terms.vocabularies():
        if vocabulary.name in NOT_WRITTEN:
            continue
        for term in vocabulary.terms:
            where = (defined.get(term.name, _CLAIM),)
            kind = kinds.of_vocabulary(vocabulary.name)
            yield Name(kind, term.name, where, term.group or "")


def _settings() -> Iterator[Name]:
    """The settings of a run record, the words of their values, the
    fields of its defaults and the words of ``applies_to``."""
    used: dict[str, list[str]] = {}
    for setting, shape in run_record.SETTING_VALUE_SHAPES.items():
        yield Name(kinds.SETTING, setting, (_CHECK,))
        for word in _WORDS.findall(shape.pattern):
            used.setdefault(word, []).append(setting)
    for word, settings in used.items():
        yield Name(kinds.SETTING_VALUE, word, tuple(settings))
    for field in run_record.DEFAULT_FIELDS:
        yield Name(kinds.DEFAULT, field, (_CHECK,))
    for word in APPLIES_TO_WORDS:
        yield Name(kinds.APPLIES_TO, word, ("pitloom.core.run_settings",))


def _slots() -> tuple[str, ...]:
    return (cm.DECLARED_LICENSE_SLOT, cm.CONCLUDED_LICENSE_SLOT)


def returned_words(modules: Modules, module: str, function: str) -> set[str]:
    """The constants *function* of *module* returns as the last of a pair.

    Raises:
        ValueError: There is no such function.
    """
    target = modules.find(module, function)
    if target is None or not isinstance(target.node, FUNCTIONS):
        raise ValueError(f"{module}: no function {function}")
    place = Place(module, (target.node,))
    found: set[str] = set()
    for node in ast.walk(target.node):
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple):
            said = words(modules, place, node.value.elts[-1])
            found |= {word for word in said if isinstance(word, str) and word}
    return found


def _value_types(modules: Modules) -> Iterator[Name]:
    """The words of ``value_type``: what a call gives a parameter of that
    name, and the scalar types."""
    found: dict[str, set[str]] = {
        word: {"pitloom.core.scalar_text"}
        for word in (scalar_text.BOOLEAN, scalar_text.FLOAT, scalar_text.INTEGER)
    }
    given = (
        (module, value)
        for module, tree in modules.trees.items()
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        for value in _value_type_of(modules, module, node)
    )
    for module, value in given:
        for word in words(modules, Place(module), value):
            if isinstance(word, str) and word:
                found.setdefault(word, set()).add(module)
    for word, where in found.items():
        yield Name(kinds.VALUE_TYPE, word, tuple(sorted(where)))


def _positional(node: ast.AST | None) -> list[str]:
    """What a call of *node*, a function or a data class, gives by place."""
    if isinstance(node, FUNCTIONS):
        return [arg.arg for arg in node.args.args]
    if isinstance(node, ast.ClassDef):
        return [
            item.target.id
            for item in node.body
            if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)
        ]
    return []


def _value_type_of(modules: Modules, module: str, call: ast.Call) -> Iterator[ast.expr]:
    """What *call* gives ``value_type``, by its name or its place."""
    yield from (k.value for k in call.keywords if k.arg == "value_type")
    target = modules.resolve(module, call.func)
    names = _positional(None if target is None else target.node)
    if "value_type" in names[: len(call.args)]:
        yield call.args[names.index("value_type")]


def _others(modules: Modules) -> Iterator[Name]:
    for slot in _slots():
        yield Name(kinds.SLOT, slot, (f"{_CLAIM}.conflict",))
    for word in returned_words(modules, _UNIFY, "_find_survivor"):
        yield Name(kinds.CRITERION, word, (_UNIFY,))
    for role in {candidate_role(asserter) for asserter in cm.ASSERTERS}:
        yield Name(kinds.ROLE, role, (_CANDIDATE,))


def field_names(found: Fields) -> Iterator[Name]:
    """The field names an SBOM holds: those *found* in the code, as the
    writers rename them, without those no element holds."""
    dropped = RETIRED_FIELDS | UNWRITTEN_DATASET_FIELDS | {URLS}
    written: dict[str, set[str]] = {}
    for name, modules in found.names.items():
        if name not in dropped:
            shown = provenance_key_for(SBOM_FIELD_NAMES.get(name, name))
            written.setdefault(shown, set()).update(modules)
    for name, modules in written.items():
        yield Name(kinds.FIELD, name, tuple(sorted(modules)))


def collect(root: Path) -> Ledger:
    """Every name, the code read from *root* (the folder that holds the
    package) where no list of the code holds it.

    Raises:
        ValueError: A place of the code the script reads has moved.
    """
    modules = Modules(root)
    fields = read_fields(modules)
    parts: tuple[Iterable[Name], ...] = (
        _claim_keys(),
        _record_keys(modules),
        _markers(modules),
        _vocabularies(modules),
        _settings(),
        _value_types(modules),
        _others(modules),
        field_names(fields),
    )
    names = sorted(name for part in parts for name in part)
    return Ledger(tuple(names), tuple(sorted(fields.unread)))
