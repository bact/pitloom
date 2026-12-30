# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What setuptools' ``attr:`` directive reads without importing the module:
where the module is and which value its attribute is assigned, by the rules
of ``setuptools.config.expand`` (``find_package_path``, ``StaticModule``,
``version``). No code of the project runs, so a value setuptools would import
the module for is none here.

See also: :mod:`pitloom.extract.project._setup_cfg_directives` (the caller,
which opens the files) and :mod:`pitloom.extract.project._package_dir` (the
``package_dir`` a project declares).
"""

from __future__ import annotations

import ast
import math
import posixpath
from collections.abc import Iterator, Mapping, Sequence

from pitloom.core.internal_error import reraise_internal
from pitloom.extract.python_parse import parse_source

__all__ = ["module_files", "number_text", "static_version"]

#: Where a package is when the project declares no ``package_dir``: beside
#: the project file, then under ``src``, which setuptools finds by itself.
_UNDECLARED: Sequence[Mapping[str, str]] = ({}, {"": "src"})


def _package_path(module: str, package_dir: Mapping[str, str]) -> str:
    """The path of *module* with no suffix, relative to the project: under
    the most specific package *package_dir* names, else its ``""``."""
    parts = module.split(".")
    for count in range(len(parts), 0, -1):
        parent = package_dir.get(".".join(parts[:count]))
        if parent is not None:
            return posixpath.join(parent, *parts[count:])
    return posixpath.join(*package_dir.get("", "").split("/"), *parts)


def module_files(module: str, package_dir: Mapping[str, str]) -> Iterator[str]:
    """Each file *module* (``""``: the project's own ``__init__``) can be, in
    setuptools' order; under each of :data:`_UNDECLARED` when *package_dir*
    is empty. A compiled module is left out: only an import reads one."""
    for folder in [package_dir] if package_dir else _UNDECLARED:
        path = _package_path(module or "__init__", folder)
        yield f"{path}.py"
        yield posixpath.join(path, "__init__.py")


def number_text(value: object) -> str | None:
    """*value*, an ``int`` or a ``float``, as setuptools writes it in a
    version; ``None`` for any other type and for one with no version text
    (``1e999``, or too long to convert)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        return str(value)
    except ValueError as exc:  # over sys.get_int_max_str_digits()
        reraise_internal(exc)
        return None


def _version_text(value: object) -> str | None:
    """*value* as setuptools' ``version()`` makes it a string: a string, a
    number, or a list or tuple of them joined with ``.``. ``None`` for a
    value with no version in it (``None``, a dict, a nested list), which
    setuptools writes as text no version has, or for an empty one."""
    if not isinstance(value, (list, tuple)):
        text = value if isinstance(value, str) else number_text(value)
        return (text or "").strip() or None
    parts = [item if isinstance(item, str) else number_text(item) for item in value]
    texts = [part for part in parts if part is not None]
    return ".".join(texts).strip() or None if len(texts) == len(parts) else None


def _first_assigned(tree: ast.Module, name: str) -> ast.expr | None:
    """The value the first statement of *tree* itself (not one in a block)
    assigns to *name*, plainly, annotated or chained."""
    for statement in tree.body:
        if isinstance(statement, ast.Assign):
            targets = statement.targets
        elif isinstance(statement, ast.AnnAssign):
            targets = [statement.target]
        else:
            continue
        if statement.value is not None and any(
            isinstance(target, ast.Name) and target.id == name for target in targets
        ):
            return statement.value
    return None


def static_version(source: bytes, filename: str, name: str) -> str | None:
    """The version the Python *source* of *filename* assigns to *name*, or
    ``None`` where setuptools would import the module: the text is no Python,
    or the first assignment is absent or no literal.

    Raises:
        SyntaxError, ValueError, RecursionError, MemoryError: *source* is
            over a limit of this Python's parser
            (:func:`~pitloom.extract.python_parse.python_limit` words it) or
            is not Python it can parse.
    """
    value = _first_assigned(parse_source(source, filename), name)
    if value is None:
        return None
    try:
        literal = ast.literal_eval(value)
    except (ValueError, TypeError, SyntaxError) as exc:
        reraise_internal(exc)
        return None
    return _version_text(literal)
