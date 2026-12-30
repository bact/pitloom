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
import re
from collections.abc import Iterator, Mapping
from typing import Final

from pitloom.core.internal_error import reraise_internal
from pitloom.core.pep440 import parse_version
from pitloom.extract.python_parse import parse_source

__all__ = [
    "MAX_ATTR_VERSION_CHARS",
    "VersionTooLongError",
    "built_version",
    "module_files",
    "number_text",
    "sole_version",
    "static_version",
]

#: Longest text of an ``attr:`` version that is read: a real one needs far
#: fewer characters.
MAX_ATTR_VERSION_CHARS: Final = 256

#: What setuptools' ``safe_version`` writes as ``-`` in a version that is not
#: one as written.
_UNSAFE: Final = re.compile(r"[^A-Z0-9._-]+", re.IGNORECASE)


class VersionTooLongError(ValueError):
    """A version of more than :data:`MAX_ATTR_VERSION_CHARS` characters."""


def _package_path(module: str, package_dir: Mapping[str, str]) -> str:
    """The path of *module* with no suffix, relative to the project: under
    the most specific package *package_dir* names, else its ``""``. Each
    name is looked for in *module*, not the reverse: a directive may be as
    long as its file."""
    named = [
        name for name in package_dir if module == name or module.startswith(f"{name}.")
    ]
    if not named:
        root = package_dir.get("", "").split("/")
        return posixpath.join(*root, *module.split("."))
    package = max(named, key=len)
    rest = module[len(package) + 1 :]
    return posixpath.join(package_dir[package], *(rest.split(".") if rest else ()))


def module_files(module: str, package_dir: Mapping[str, str]) -> Iterator[str]:
    """Each file *module* (``""``: the project's own ``__init__``) can be
    under *package_dir*, in setuptools' order. A compiled module is left out:
    only an import reads one."""
    path = _package_path(module or "__init__", package_dir)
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
    number, or a list or tuple of them joined with ``.``. ``None`` for any
    other value (setuptools joins a set and a dict's keys too)."""
    if not isinstance(value, (list, tuple)):
        return value if isinstance(value, str) else number_text(value)
    parts = [item if isinstance(item, str) else number_text(item) for item in value]
    texts = [part for part in parts if part is not None]
    return ".".join(texts) if len(texts) == len(parts) else None


def built_version(text: str) -> str | None:
    """*text* when a build takes it for a version (PEP 440), else as
    setuptools rewrites it (``safe_version``: ``1.0 beta`` is ``1.0.beta``);
    ``None`` where its build fails on both."""
    spaced = text.replace(" ", ".")
    for written in (spaced, _UNSAFE.sub("-", spaced)):
        if parse_version(written) is not None:
            return written.strip()
    return None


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
    ``None`` where setuptools would import the module (the text is no Python,
    or the first assignment is absent or no literal) or its build would fail:
    the value is no version.

    Raises:
        VersionTooLongError: the version is over the cap.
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
    text = _version_text(literal)
    if text is not None and len(text) > MAX_ATTR_VERSION_CHARS:
        raise VersionTooLongError
    return None if text is None else built_version(text)


def _binds(node: ast.AST, name: str) -> bool:
    """Whether *node* itself binds or deletes *name*, in any scope."""
    if isinstance(node, ast.Name):
        return node.id == name and not isinstance(node.ctx, ast.Load)
    if isinstance(node, ast.alias):
        return (node.asname or node.name.partition(".")[0]) == name
    # a def, a class, an except clause, a match pattern
    return name in (getattr(node, "name", None), getattr(node, "rest", None))


def sole_version(source: bytes, filename: str, name: str) -> str | None:
    """The version *name* holds once the module *source* of *filename* has
    run, where the text tells it: the one binding of *name* in the module is a
    statement of the module itself, no ``import *`` follows it, and it
    assigns a string that is a version (PEP 440) as written. Else ``None``.

    Raises:
        VersionTooLongError, SyntaxError, ValueError, RecursionError,
            MemoryError: as :func:`static_version`.
    """
    tree = parse_source(source, filename)
    value = _first_assigned(tree, name)
    if not isinstance(value, ast.Constant) or not isinstance(value.value, str):
        return None
    bound = [node for node in ast.walk(tree) if _binds(node, name)]
    later = (
        node.lineno >= value.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.names[0].name == "*"
    )
    if len(bound) != 1 or any(later):
        return None
    text = value.value
    if len(text) > MAX_ATTR_VERSION_CHARS:
        raise VersionTooLongError
    written = text == text.strip() and parse_version(text) is not None
    return text if written else None
