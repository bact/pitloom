# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Find the references to the names of :mod:`._names` in Python files, by
:mod:`ast`: nothing is imported or run. A name in a comment is not in the
tree; a name in a string counts only as a whole string constant of a
``literal`` row, or as the key of an old segment (``Source: ``, at the start
of a string or after ``| ``) of a ``segment`` row. A docstring counts for
neither.

See also: ``scripts/legacy_remainder/__init__.py``.
"""

# pylint: disable=invalid-name  # ast.NodeVisitor's visit_<Node> names

from __future__ import annotations

import ast
import os
import re
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import NamedTuple

from ._names import (
    EVIDENCE,
    EVIDENCE_FILE,
    LITERAL,
    MODULE,
    NAME,
    NO_OLD_SEGMENT,
    ROWS,
    SEGMENT,
)

IMPORT = "import"
CALL = "call"
REF = "ref"
DEF = "def"
STRING = "string"

_BY_NAME = {row.text: row for row in ROWS if row.kind == NAME}
_BY_MODULE = {row.text: row for row in ROWS if row.kind == MODULE}
_BY_EVIDENCE = {row.text: row for row in ROWS if row.kind == EVIDENCE}
_BY_LITERAL = {row.text: row for row in ROWS if row.kind == LITERAL}
_BY_SEGMENT = {row.text: row for row in ROWS if row.kind == SEGMENT}
_SEGMENT_RE = re.compile(rf"(?:^|\| )({'|'.join(_BY_SEGMENT)}): ")


class Hit(NamedTuple):
    """One reference: the inventory *item*, the *name* (the table's text),
    how it is used (*use*) and its *line*."""

    item: str
    name: str
    use: str
    line: int


class _Finder(ast.NodeVisitor):
    def __init__(self, path: str) -> None:
        self.hits: list[Hit] = []
        # The evidence words this file has from core/evidence.py: its own
        # name for each -> the word; and its names for that module.
        self._evidence: dict[str, str] = {}
        if path.endswith(EVIDENCE_FILE):
            self._evidence = {word: word for word in _BY_EVIDENCE}
        self._evidence_modules: set[str] = set()
        self._aliases: dict[str, str] = {}
        self._callees: set[int] = set()
        self._statements: set[int] = set()

    def _add(self, text: str, item: str, use: str, node: ast.AST) -> None:
        self.hits.append(Hit(item, text, use, getattr(node, "lineno", 0)))

    def _named(self, name: str, use: str, node: ast.AST) -> None:
        row = _BY_NAME.get(self._aliases.get(name, name))
        if row is not None:
            self._add(row.text, row.item, use, node)

    def _evidence_word(self, word: str | None, use: str, node: ast.AST) -> None:
        row = _BY_EVIDENCE.get(word or "")
        if row is not None:
            self._add(row.text, row.item, use, node)

    def _module_segments(self, dotted: str, node: ast.AST) -> None:
        for segment in dotted.split("."):
            row = _BY_MODULE.get(segment)
            if row is not None:
                self._add(row.text, row.item, IMPORT, node)

    def visit_Import(self, node: ast.Import) -> None:  # noqa: N802
        for alias in node.names:
            self._module_segments(alias.name, node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:  # noqa: N802
        self._module_segments(node.module or "", node)
        for alias in node.names:
            self._module_segments(alias.name, node)
            if alias.name == "evidence":
                self._evidence_modules.add(alias.asname or alias.name)
            elif node.module == "pitloom.core.evidence" and alias.name in _BY_EVIDENCE:
                self._evidence[alias.asname or alias.name] = alias.name
                self._evidence_word(alias.name, IMPORT, node)
            if alias.name in _BY_NAME:
                self._named(alias.name, IMPORT, node)
                if alias.asname:
                    self._aliases[alias.asname] = alias.name

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:  # noqa: N802
        self._named(node.name, DEF, node)
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef  # type: ignore[assignment]  # noqa: N815

    def visit_ClassDef(self, node: ast.ClassDef) -> None:  # noqa: N802
        self._named(node.name, DEF, node)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:  # noqa: N802
        self._callees.add(id(node.func))
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:  # noqa: N802
        use = DEF if isinstance(node.ctx, ast.Store) else self._use(node)
        self._named(node.id, use, node)
        self._evidence_word(self._evidence.get(node.id), use, node)

    def visit_Attribute(self, node: ast.Attribute) -> None:  # noqa: N802
        self._named(node.attr, self._use(node), node)
        if isinstance(node.value, ast.Name) and node.value.id in self._evidence_modules:
            self._evidence_word(node.attr, self._use(node), node)
        self.generic_visit(node)

    def visit_Expr(self, node: ast.Expr) -> None:  # noqa: N802
        self._statements.add(id(node.value))  # a docstring, a bare string
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:  # noqa: N802
        text = node.value
        if not isinstance(text, str) or id(node) in self._statements:
            return
        row = _BY_LITERAL.get(text)
        if row is not None:
            self._add(row.text, row.item, STRING, node)
        for key in _SEGMENT_RE.findall(text):
            self._add(f"{key}:", _BY_SEGMENT[key].item, STRING, node)

    def _use(self, node: ast.expr) -> str:
        return CALL if id(node) in self._callees else REF


def scan_source(source: str, path: str = "") -> list[Hit]:
    """The references in *source*, by line, then name, then use; the file
    at *path*. No segment counts in one of :data:`._names.NO_OLD_SEGMENT`.

    Raises:
        SyntaxError: *source* does not parse (also a null byte, from 3.12).
        ValueError: *source* holds a null byte (before 3.12).
        RecursionError: *source* nests too deeply.
        MemoryError: *source* is too large to parse.
    """
    finder = _Finder(path)
    finder.visit(ast.parse(source))
    hits = set(finder.hits)
    if path.endswith(tuple(NO_OLD_SEGMENT)):
        hits = {hit for hit in hits if not hit.name.endswith(":")}
    return sorted(hits, key=lambda hit: (hit.line, hit.name, hit.use))


def is_fixture_path(path: Path) -> bool:
    """Whether *path* is at or under ``tests/fixtures`` (some of it is
    hostile input: never read)."""
    parts = path.resolve().parts
    return any(parts[i : i + 2] == ("tests", "fixtures") for i in range(len(parts)))


def python_files(root: Path) -> Iterator[Path]:
    """The ``.py`` files at or under *root*, in path order, none under
    ``tests/fixtures``: that directory is pruned before it is descended
    into, so it is never listed. Symbolic links to directories are not
    followed."""
    found: Iterable[Path] = [root] if root.is_file() else _walk(root)
    for path in found:
        if path.is_file() and not is_fixture_path(path):
            yield path


def _walk(root: Path) -> Iterator[Path]:
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        if here.resolve().name == "tests":
            dirnames[:] = [name for name in dirnames if name != "fixtures"]
        dirnames.sort()
        for name in sorted(filenames):
            if name.endswith(".py"):
                yield here / name
