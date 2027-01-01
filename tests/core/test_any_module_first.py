# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Any module of Pitloom can be the first one imported in a process that does
not run the ``__init__`` of :data:`PACKAGES`: none relies on those to have
imported another one before it.

The imports are followed in the source, not run: a process for each module
takes minutes.

See also: test_package_on_first_use.py (what such a process finds).
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from functools import cache
from itertools import chain
from pathlib import Path

import pytest

import pitloom
from pitloom.core._package_on_first_use import PACKAGES

#: A module of Pitloom imported, the names taken from it, and the names bound
#: since the import before.
_Step = tuple[str, tuple[str, ...], set[str]]

_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def _statements(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements that run with the module, in order, those in blocks too;
    not what only a type checker reads."""
    for stmt in body:
        if isinstance(stmt, ast.If) and "TYPE_CHECKING" in ast.dump(stmt.test):
            yield from _statements(stmt.orelse)
            continue
        yield stmt
        if isinstance(stmt, _SCOPES):
            continue
        for handler in getattr(stmt, "handlers", []):
            yield from _statements(handler.body)
        for block in ("body", "orelse", "finalbody"):
            yield from _statements(getattr(stmt, block, []))


def _imported(stmt: ast.stmt, package: str) -> Iterator[tuple[str, tuple[str, ...]]]:
    """The modules that *stmt*, of a module in *package*, imports, with the
    names it takes from each."""
    if isinstance(stmt, ast.Import):
        yield from ((alias.name, ()) for alias in stmt.names)
    elif isinstance(stmt, ast.ImportFrom):
        base = package.rsplit(".", stmt.level - 1)[0] if stmt.level else None
        module = ".".join(filter(None, (base, stmt.module)))
        yield module, tuple(alias.name for alias in stmt.names)


def _bound(stmt: ast.stmt) -> set[str]:
    """The names that *stmt* binds."""
    if isinstance(stmt, (ast.Import, ast.ImportFrom)):
        return {(a.asname or a.name).partition(".")[0] for a in stmt.names}
    if isinstance(stmt, _SCOPES):
        return {stmt.name}
    names = (node for node in ast.walk(stmt) if isinstance(node, ast.Name))
    return {name.id for name in names if isinstance(name.ctx, ast.Store)}


def _steps(body: list[ast.stmt], package: str) -> Iterator[_Step]:
    """What the statements *body* of a module in *package* do, in order."""
    since: set[str] = set()
    for stmt in _statements(body):
        for module, taken in _imported(stmt, package):
            if module.partition(".")[0] == package.partition(".")[0]:
                yield module, taken, since
                since = set()
        since |= _bound(stmt)
    yield "", (), since


def _source(root: Path) -> dict[str, list[_Step]]:
    """The steps of each module below *root*, by its name."""
    steps = {}
    for file in sorted(root.rglob("*.py")):
        parts = [root.name, *file.relative_to(root).with_suffix("").parts]
        package = ".".join(parts[:-1])
        name = package if parts[-1] == "__init__" else ".".join(parts)
        steps[name] = list(_steps(ast.parse(file.read_bytes()).body, package))
    return steps


@cache
def _above(module: str) -> tuple[str, ...]:
    """The packages above *module* whose ``__init__`` runs, and itself."""
    parts = module.split(".")
    names = (".".join(parts[:end]) for end in range(1, len(parts) + 1))
    return tuple(name for name in names if name not in PACKAGES)


class _Process:
    """A process that imports modules of *source*; each method returns the
    name that is not there yet when it is taken, if one is."""

    def __init__(self, source: dict[str, list[_Step]]) -> None:
        self.source = source
        self.bound: dict[str, set[str]] = {}

    def run(self, module: str) -> str | None:
        """Run *module*, which may be a folder with no ``__init__``."""
        names = self.bound.setdefault(module, set())
        for imported, taken, before in self.source.get(module, ()):
            names |= before
            if imported and (gone := self.load(imported, taken)):
                return gone
        return None

    def load(self, module: str, taken: tuple[str, ...] = ()) -> str | None:
        """Import *module*, each package above it first; take names of it."""
        gone = (self.run(part) for part in _above(module) if part not in self.bound)
        names = (self.take(module, name) for name in taken)
        return next(filter(None, chain(gone, names)), None)

    def take(self, module: str, name: str) -> str | None:
        """Take *name* of *module*: a module of it, else what it binds."""
        whole = f"{module}.{name}"
        if whole in self.source:
            return self.load(whole)
        if module in PACKAGES and module not in self.bound:
            return self.run(module)
        return None if name in self.bound[module] else whole


def _missing(source: dict[str, list[_Step]], first: str) -> str | None:
    """The name not there yet in a process that imports *first* first."""
    return _Process(source).load(first)


def test_any_module_can_be_imported_first() -> None:
    source = _source(Path(pitloom.__file__).parent)
    assert len(source) > 1000
    assert not {name: gone for name in source if (gone := _missing(source, name))}


@pytest.mark.parametrize(
    ("late", "missing"), [(False, "pkg.a.first"), (True, None)], ids=["top", "late"]
)
def test_a_cycle_is_found(tmp_path: Path, late: bool, missing: str | None) -> None:
    """``a`` takes a name of ``b``, which takes one of ``a``: at its top, or
    in the function that uses it."""
    root = tmp_path / "pkg"
    root.mkdir()
    (root / "__init__.py").write_text("", encoding="utf-8")
    (root / "a.py").write_text("from .b import second\nfirst = 1\n", encoding="utf-8")
    needs = "from pkg.a import first"
    text = f"def second():\n    {needs}\n" if late else f"{needs}\nsecond = 2\n"
    (root / "b.py").write_text(text, encoding="utf-8")
    source = _source(root)
    assert set(source) == {"pkg", "pkg.a", "pkg.b"}
    assert _missing(source, "pkg.a") == missing
    assert _missing(source, "pkg.b") == ("pkg.b.second" if missing else None)
