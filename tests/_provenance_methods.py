# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance ``Method`` values a source tree writes, read from its
syntax tree: shared by the drift guards that compare them with a list.

Four spellings are seen: a literal ``Method: <name>`` in a string that is
not a docstring (a comment or a docstring never counts), a
``provenance_segment(x, "Method", <value>)`` call, and a
``LegacyForm(<value>)`` or ``LegacyForm(method=<value>)`` call
(:class:`pitloom.core.legacy_entry.LegacyForm`), where *value* is a string
literal or an ``UPPER_CASE`` constant, whose value is looked up among the
string constants of the whole tree. A value passed any other way (a
variable, an attribute of a record) is not seen: a caller lists those by
hand.

See also: tests/test_provenance_method_rows.py,
tests/assemble/test_fragments_generated_provenance.py.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

_LITERAL_RE = re.compile(r"Method: ([a-z][a-z_]*)")
_CONSTANT_RE = re.compile(r"^_*[A-Z][A-Z0-9_]*$")
_DOCUMENTED = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _name_of(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    return node.attr if isinstance(node, ast.Attribute) else ""


def _assigned(node: ast.stmt) -> tuple[list[ast.expr], ast.expr | None]:
    """The targets and the value of a module-level assignment."""
    if isinstance(node, ast.Assign):
        return node.targets, node.value
    if isinstance(node, ast.AnnAssign):
        return [node.target], node.value
    return [], None


def _string_constants(trees: list[ast.Module]) -> dict[str, set[str]]:
    """Every module-level ``NAME = "text"`` (or annotated) of *trees*, by
    name; one name may have several values across modules."""
    found: dict[str, set[str]] = {}
    for node in (node for tree in trees for node in tree.body):
        targets, value = _assigned(node)
        if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                found.setdefault(target.id, set()).add(value.value)
    return found


def _docstrings(tree: ast.Module) -> set[int]:
    """The ``id`` of every docstring node of *tree*."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, _DOCUMENTED) or not node.body:
            continue
        first = node.body[0]
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
            found.add(id(first.value))
    return found


def _code_strings(tree: ast.Module) -> Iterator[str]:
    """Every string constant of *tree* but its docstrings (an f-string's
    literal parts included)."""
    skip = _docstrings(tree)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in skip
        ):
            yield node.value


def _method_argument(node: ast.AST) -> ast.expr | None:
    """The ``Method`` value a call passes: the third argument of
    ``provenance_segment(x, "Method", value)``, the first argument or the
    ``method`` keyword of ``LegacyForm(...)``; ``None`` for any other node
    or no method."""
    if not isinstance(node, ast.Call):
        return None
    name = _name_of(node.func)
    if name == "provenance_segment":
        args = node.args
        is_method = (
            len(args) == 3
            and isinstance(args[1], ast.Constant)
            and args[1].value == "Method"
        )
        return args[2] if is_method else None
    if name != "LegacyForm":
        return None
    if node.args:
        return node.args[0]
    return next((k.value for k in node.keywords if k.arg == "method"), None)


def source_methods(root: Path) -> tuple[set[str], list[str]]:
    """``(methods, unseen)`` of the ``*.py`` files under *root*: the
    ``Method`` values found, and the ``file:line`` of each call whose
    ``Method`` value could not be read."""
    trees = {
        path: ast.parse(path.read_text(encoding="utf-8"))
        for path in sorted(root.rglob("*.py"))
    }
    constants = _string_constants(list(trees.values()))
    methods: set[str] = set()
    unseen: list[str] = []
    for path, tree in trees.items():
        for text in _code_strings(tree):
            methods.update(_LITERAL_RE.findall(text))
        for node in ast.walk(tree):
            value = _method_argument(node)
            if value is None or (
                isinstance(value, ast.Constant) and value.value is None
            ):
                continue
            name = _name_of(value)
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                methods.add(value.value)
            elif _CONSTANT_RE.match(name) and name in constants:
                methods.update(constants[name])
            else:
                where = path.relative_to(root).as_posix()
                unseen.append(f"{where}:{value.lineno}")
    return methods, unseen
