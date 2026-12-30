# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where an ``attr:`` directive's module is looked for: the ``package_dir`` of
a setuptools project, declared or filled in, as setuptools has it when it
reads the version (compared with setuptools 84).

``setup(package_dir=...)`` replaces ``setup.cfg``'s ``[options]
package_dir``; with neither, ``setup.cfg``'s ``packages = find:`` fills in its
``where``. Either overrides ``tool.setuptools.package-dir``, filled in by
``packages.find``, key by key. With nothing at all, a ``src`` directory is
found by itself, unless the packages are listed.

Each function answers with the ``package_dir`` tables to look in, in order;
**none where only running the project could tell** (a computed keyword, a
``setup.py`` or ``setup.cfg`` that cannot be read), so no module of another
place is taken for it. Read quietly: each file's own reader says that it
cannot be read.

See also: :mod:`pitloom.extract.project._static_module` (the lookup).
"""

from __future__ import annotations

import ast
import configparser
import os
import posixpath
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final, NamedTuple

from pitloom.core.internal_error import reraise_internal
from pitloom.extract.project._setup_cfg_values import cfg_list_items
from pitloom.extract.project.setuptools_py import iter_setup_calls, setup_literal
from pitloom.extract.python_parse import parse_source
from pitloom.messages.targets import is_input_file

__all__ = ["PackageDirs", "pyproject_package_dirs", "setup_files_package_dirs"]

#: The ``package_dir`` tables to look for a module in, in order.
PackageDirs = Sequence[Mapping[str, str]]

_FLAT: Final[Mapping[str, str]] = {}
_SRC: Final[Mapping[str, str]] = {"": "src"}

#: A keyword's value that only running ``setup.py`` could tell; and one that
#: is a list, of items not known.
_UNKNOWN: Final = object()
_LISTED: Final = object()
#: What returns a list, by the name ``setup.py`` calls it.
_LISTERS: Final = frozenset({"find_packages", "find_namespace_packages", "cythonize"})


class _Keywords(NamedTuple):
    """The ``setup()`` keywords that place a module: each its literal value
    (``None``: not given), :data:`_LISTED` or :data:`_UNKNOWN`."""

    package_dir: Any = None
    packages: Any = None
    py_modules: Any = None
    ext_modules: Any = None


_ALL_UNKNOWN: Final = _Keywords(_UNKNOWN, _UNKNOWN, _UNKNOWN, _UNKNOWN)


def _is_listed(node: ast.expr) -> bool:
    """Whether *node* is a list whatever its items are."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _is_listed(node.left) or _is_listed(node.right)
    if isinstance(node, ast.Call):
        name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
        return name in _LISTERS
    return isinstance(node, (ast.List, ast.ListComp))


def _call_keywords(call: ast.Call) -> _Keywords:
    """The keywords of *call*; one it does not name is not known when a
    ``**`` unpacking may hold it."""
    found: dict[str, Any] = {}
    if any(keyword.arg is None for keyword in call.keywords):
        found = _ALL_UNKNOWN._asdict()
    for keyword in call.keywords:
        if keyword.arg in _Keywords._fields:
            value = setup_literal(keyword.value, _UNKNOWN)
            if value is _UNKNOWN and _is_listed(keyword.value):
                value = _LISTED
            found[str(keyword.arg)] = value
    return _Keywords(**found)


def _from_setup_py(project_dir: Path) -> _Keywords:
    """The keywords of *project_dir*'s ``setup.py``: none with no such file,
    not known with one that cannot be read or holds no ``setup()`` call, or
    where two of its calls differ (either may be the one that runs)."""
    path = project_dir / "setup.py"
    try:
        if not is_input_file(path):
            return _Keywords()
        tree: ast.Module = parse_source(path.read_bytes(), "setup.py")
        calls = [_call_keywords(call) for call in iter_setup_calls(tree)]
        if not calls:
            return _ALL_UNKNOWN
        return _Keywords(
            *(
                values[0] if all(v == values[0] for v in values) else _UNKNOWN
                for values in zip(*calls, strict=True)
            )
        )
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        reraise_internal(exc)
        return _ALL_UNKNOWN


def _folders(value: object) -> dict[str, str] | None:
    """*value*, a declared ``package_dir``: empty when it declares none,
    ``None`` when it is not known or no build takes it."""
    if not value:
        return {}
    if not isinstance(value, dict):
        return None
    named = all(isinstance(k, str) and isinstance(v, str) for k, v in value.items())
    return dict(value) if named else None


def _is_root(where: str, project_dir: Path) -> bool:
    """Whether the folder *where* is *project_dir* itself, links followed."""
    return os.path.realpath(project_dir / where) == os.path.realpath(project_dir)


def _cfg_option(cfg: configparser.RawConfigParser, name: str) -> str | None:
    """``[options]`` *name* of *cfg*, in either spelling (``package-dir``):
    the last one written, as setuptools takes it."""
    if not cfg.has_section("options"):
        return None
    spelled = [key for key in cfg.options("options") if key.replace("-", "_") == name]
    return cfg.get("options", spelled[-1]) if spelled else None


def _cfg_where(cfg: configparser.RawConfigParser, project_dir: Path) -> str | None:
    """The folder *cfg*'s ``packages = find:`` looks in, the first of
    ``where``; ``None`` for the project's own or with no ``find:``."""
    packages = (_cfg_option(cfg, "packages") or "").strip()
    if packages not in ("find:", "find_namespace:"):
        return None
    where = cfg_list_items(cfg.get("options.packages.find", "where", fallback=""))
    return where[0] if where and not _is_root(where[0], project_dir) else None


def _beside(
    keywords: _Keywords, cfg: configparser.RawConfigParser, project_dir: Path
) -> dict[str, str] | None:
    """The ``package_dir`` of ``setup.py``'s *keywords*, else of *cfg*, else
    filled in by its ``find:``; empty for none, ``None`` when not known."""
    stated = _folders(keywords.package_dir)
    if stated is None or stated:
        return stated
    pairs = [
        i.partition("=") for i in cfg_list_items(_cfg_option(cfg, "package_dir") or "")
    ]
    if pairs:
        told = {name.strip(): folder.strip() for name, _, folder in pairs}
        return told if all(equals for _, equals, _ in pairs) else None
    where = _cfg_where(cfg, project_dir)
    # setup.py's own packages, when it has any, are not looked for.
    if where is None or isinstance(keywords.packages, list) and keywords.packages:
        return {}
    return None if keywords.packages else {"": where}


def _filled(
    folders: dict[str, str], packages: object, project_dir: Path
) -> dict[str, str] | None:
    """*folders*, ``tool.setuptools.package-dir``, with what a
    ``packages.find`` table in *packages* fills in: its one ``where``.
    ``None`` where that depends on the packages found: several, or one that
    is not the folder *folders* has."""
    find = packages.get("find") if isinstance(packages, dict) else None
    if not isinstance(find, dict):
        return folders
    listed = find.get("where", ["."])
    if not isinstance(listed, list) or not all(isinstance(w, str) for w in listed):
        return None  # no build takes it
    search = list(dict.fromkeys(listed))
    if all(_is_root(where, project_dir) for where in search):
        return folders
    if len(search) > 1:
        return None
    where = search[0]
    root = folders.get("")
    if root is None or root == where:
        return {**folders, "": where}
    same = posixpath.normpath(root) == posixpath.normpath(where)
    return folders if same and len(folders) == 1 else None


def _package_dirs(
    folders: dict[str, str] | None, listings: Sequence[object], project_dir: Path
) -> PackageDirs:
    """*folders* alone when it holds any; with none, the project itself,
    after the ``src`` directory that setuptools looks for unless one of
    *listings* (the packages and modules stated) is given."""
    if folders is None:
        return ()
    if folders:
        return (folders,)
    given = any(value is not None and value is not _UNKNOWN for value in listings)
    if given or not os.path.isdir(project_dir / "src"):
        return (_FLAT,)
    # The project itself after it: on a legacy build's import path.
    return () if any(value is _UNKNOWN for value in listings) else (_SRC, _FLAT)


def setup_files_package_dirs(
    project_dir: Path, cfg: configparser.RawConfigParser
) -> PackageDirs:
    """Where ``setup.cfg``'s own ``attr:`` is looked for: by *project_dir*'s
    ``setup.py`` and *cfg*, its parsed ``setup.cfg``."""
    keywords = _from_setup_py(project_dir)
    try:
        folders = _beside(keywords, cfg, project_dir)
        listed = [_cfg_option(cfg, name) for name in ("packages", "py_modules")]
    except (configparser.Error, ValueError) as exc:  # a bad %; a NUL in a path
        reraise_internal(exc)
        return ()
    return _package_dirs(folders, [*keywords[1:], *listed], project_dir)


def _read_cfg(project_dir: Path) -> configparser.ConfigParser | None:
    """*project_dir*'s ``setup.cfg``, empty with no such file; ``None`` for
    one that cannot be read."""
    path = project_dir / "setup.cfg"
    cfg = configparser.ConfigParser()
    try:
        if is_input_file(path):
            cfg.read_string(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, configparser.Error) as exc:
        reraise_internal(exc)
        return None
    return cfg


def pyproject_package_dirs(
    setuptools: Mapping[str, Any], project_dir: Path
) -> PackageDirs:
    """Where the ``attr`` of *setuptools*, the ``[tool.setuptools]`` table of
    *project_dir*'s ``pyproject.toml``, is looked for."""
    cfg = _read_cfg(project_dir)
    own = _folders(setuptools.get("package-dir"))
    if cfg is None or own is None:
        return ()
    keywords = _from_setup_py(project_dir)
    try:
        beside = _beside(keywords, cfg, project_dir)
        listed = [_cfg_option(cfg, name) for name in ("packages", "py_modules")]
        filled = _filled(own, setuptools.get("packages"), project_dir)
    except (configparser.Error, ValueError) as exc:
        reraise_internal(exc)
        return ()
    if filled is None or beside is None:
        return ()
    listed += [setuptools.get("packages"), setuptools.get("py-modules")]
    # setup.py's ext_modules do not stop the look for "src" here.
    stated = [keywords.packages, keywords.py_modules, *listed]
    return _package_dirs({**filled, **beside}, stated, project_dir)
