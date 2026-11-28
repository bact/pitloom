# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance ``Method`` values a source tree writes, read from its
text: shared by the drift guards that compare them with a list.

Three spellings are seen: a literal ``Method: <name>`` in a string, a
``provenance_segment(x, "Method", "<name>")`` call, and the same call with
an ``UPPER_CASE`` constant, whose value is looked up among the string
constants of the whole tree. A value passed any other way (a variable, an
attribute of a record) is not seen: a caller lists those by hand.

See also: tests/test_provenance_method_rows.py,
tests/assemble/test_fragments_generated_provenance.py.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

_LITERAL_RE = re.compile(r"Method: ([a-z][a-z_]*)")
_CONSTANT_RE = re.compile(r"^_*[A-Z][A-Z0-9_]*$")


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


def _is_method_call(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and _name_of(node.func) == "provenance_segment"
        and len(node.args) == 3
        and isinstance(node.args[1], ast.Constant)
        and node.args[1].value == "Method"
    )


def source_methods(root: Path) -> tuple[set[str], list[str]]:
    """``(methods, unseen)`` of the ``*.py`` files under *root*: the
    ``Method`` values found, and the ``file:line`` of each
    ``provenance_segment(x, "Method", <value>)`` whose value could not be
    read."""
    texts = {
        path: path.read_text(encoding="utf-8") for path in sorted(root.rglob("*.py"))
    }
    trees = {path: ast.parse(text) for path, text in texts.items()}
    constants = _string_constants(list(trees.values()))
    methods: set[str] = set()
    unseen: list[str] = []
    for path, text in texts.items():
        methods.update(_LITERAL_RE.findall(text))
        for node in ast.walk(trees[path]):
            if not _is_method_call(node):
                continue
            value = node.args[2]  # type: ignore[attr-defined]
            name = _name_of(value)
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                methods.add(value.value)
            elif _CONSTANT_RE.match(name) and name in constants:
                methods.update(constants[name])
            else:
                where = path.relative_to(root).as_posix()
                unseen.append(f"{where}:{value.lineno}")
    return methods, unseen
