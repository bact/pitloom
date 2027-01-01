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
found by itself, unless the packages are listed. A module in none of these
folders is imported: a legacy build (no ``build-backend``), and one with the
project itself in ``backend-path``, has it on its import path.

Each function answers with the folders to look in; **none where the place is
not known** (a keyword only running the project could tell, a ``setup.cfg``
value with interpolation, which is not read, a ``setup.py`` or ``setup.cfg``
that cannot be read), so no module of another place is taken for it. Read
quietly: each file's own reader says that it cannot be read, but for one over
a cap, said here too.

See also: :mod:`pitloom.extract.project._static_module` (the lookup).
"""

from __future__ import annotations

import ast
import configparser
import logging
import os
import posixpath
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final, NamedTuple

from pitloom.core.discovery_limit import first_in_run
from pitloom.core.internal_error import reraise_internal
from pitloom.core.project_file import (
    read_project_file,
    read_project_text,
    read_project_toml,
    say_over_cap,
)
from pitloom.core.setup_cfg_length import long_space_cap
from pitloom.extract.project._setup_cfg_values import cfg_list_items
from pitloom.extract.project._setup_literal import setup_literal
from pitloom.extract.project._unresolved_version import table_at
from pitloom.extract.project.setup_calls import setup_calls
from pitloom.extract.python_parse import parse_source
from pitloom.logging_config import once_path
from pitloom.messages.files import COMPANION_NOT_READ, warn_over_cap
from pitloom.messages.targets import is_input_file

__all__ = ["PackageDirs", "pyproject_package_dirs", "setup_files_package_dirs"]

_log = logging.getLogger(__name__)


class PackageDirs(NamedTuple):
    """Where to look for a module."""

    #: The ``package_dir`` tables, in order.
    tables: Sequence[Mapping[str, str]] = ()
    #: Whether the project itself comes after them, as an import looks there.
    imported: bool = False


_FLAT: Final[Mapping[str, str]] = {}
_SRC: Final[Mapping[str, str]] = {"": "src"}

#: The backend of a build with no ``build-backend`` (PEP 517).
_LEGACY: Final = "setuptools.build_meta:__legacy__"

#: A value that is not known or not read; and one that is a list, of items not
#: known.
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
    not known with one that cannot be read or holds no ``setup()`` call that
    may run (:func:`~pitloom.extract.project.setup_calls.setup_calls`), or
    where two of its calls differ (either may be the one that runs)."""
    path = project_dir / "setup.py"
    try:
        if not is_input_file(path):
            return _Keywords()
        tree: ast.Module = parse_source(read_project_file(path), "setup.py")
        calls = [_call_keywords(call) for call in setup_calls(tree)]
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
        say_over_cap(exc, path)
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
    """Whether the folder *where* is *project_dir* itself, links followed. One
    with a NUL is none: only some systems refuse to ask for it."""
    if "\0" in where:
        return False
    return os.path.realpath(project_dir / where) == os.path.realpath(project_dir)


def _cfg_value(cfg: configparser.RawConfigParser, section: str, key: str) -> Any:
    """*key* of *section* in *cfg*, empty with none; a value with
    interpolation is not read (:data:`_UNKNOWN`)."""
    value = cfg.get(section, key, raw=True, fallback="")
    return _UNKNOWN if "%" in value else value


def _cfg_option(cfg: configparser.RawConfigParser, name: str) -> Any:
    """``[options]`` *name* of *cfg*, in either spelling (``package-dir``):
    the last one written, as setuptools takes it; ``None`` with none,
    :data:`_UNKNOWN` as :func:`_cfg_value`."""
    if not cfg.has_section("options"):
        return None
    spelled = [key for key in cfg.options("options") if key.replace("-", "_") == name]
    return _cfg_value(cfg, "options", spelled[-1]) if spelled else None


def _cfg_where(cfg: configparser.RawConfigParser, project_dir: Path) -> Any:
    """The folder *cfg*'s ``packages = find:`` looks in, the first of
    ``where``; ``None`` for the project's own or with no ``find:``,
    :data:`_UNKNOWN` as :func:`_cfg_value`."""
    packages = _cfg_option(cfg, "packages") or ""
    if packages is _UNKNOWN:
        return _UNKNOWN
    if packages.strip() not in ("find:", "find_namespace:"):
        return None
    stated = _cfg_value(cfg, "options.packages.find", "where")
    if stated is _UNKNOWN:
        return _UNKNOWN
    where = cfg_list_items(stated)
    return where[0] if where and not _is_root(where[0], project_dir) else None


def _beside(
    keywords: _Keywords, cfg: configparser.RawConfigParser, project_dir: Path
) -> dict[str, str] | None:
    """The ``package_dir`` of ``setup.py``'s *keywords*, else of *cfg*, else
    filled in by its ``find:``; empty for none, ``None`` when not known."""
    stated = _folders(keywords.package_dir)
    if stated is None or stated:
        return stated
    declared = _cfg_option(cfg, "package_dir") or ""
    if declared is _UNKNOWN:
        return None
    pairs = [item.partition("=") for item in cfg_list_items(declared)]
    if pairs:
        told = {name.strip(): folder.strip() for name, _, folder in pairs}
        return told if all(equals for _, equals, _ in pairs) else None
    where = _cfg_where(cfg, project_dir)
    # setup.py's own packages, when it has any, are not looked for.
    if where is None or isinstance(keywords.packages, list) and keywords.packages:
        return {}
    return None if keywords.packages or where is _UNKNOWN else {"": where}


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


def _is_legacy(pyproject: Mapping[str, Any]) -> bool:
    """Whether *pyproject*, a parsed ``pyproject.toml``, is built with the
    project itself on the import path."""
    build = table_at(pyproject, "build-system")
    backend = build.get("build-backend")
    if backend is None or backend == _LEGACY:
        return True
    # An in-tree backend's folder is on the import path of the build.
    paths = build.get("backend-path")
    return isinstance(paths, list) and any(
        isinstance(path, str) and posixpath.normpath(path) == "." for path in paths
    )


def _package_dirs(
    folders: dict[str, str] | None,
    listings: Sequence[object],
    project_dir: Path,
    legacy: bool,
) -> PackageDirs:
    """*folders* when it holds any; with none, the project itself, or the
    ``src`` directory that setuptools looks for unless one of *listings* (the
    packages and modules stated) is given. A *legacy* build imports a module
    that is not there from the project itself. No build takes a folder with a
    NUL in its name."""
    if folders is None or any("\0" in folder for folder in folders.values()):
        return PackageDirs()
    if folders:
        return PackageDirs((folders,), legacy)
    given = any(value is not None and value is not _UNKNOWN for value in listings)
    if given or not os.path.isdir(project_dir / "src"):
        return PackageDirs((_FLAT,), legacy)
    if any(value is _UNKNOWN for value in listings):
        return PackageDirs()
    return PackageDirs((_SRC,), legacy)


def setup_files_package_dirs(
    project_dir: Path, cfg: configparser.RawConfigParser
) -> PackageDirs:
    """Where ``setup.cfg``'s own ``attr:`` is looked for: by *project_dir*'s
    ``setup.py`` and *cfg*, its parsed ``setup.cfg``."""
    keywords = _from_setup_py(project_dir)
    folders = _beside(keywords, cfg, project_dir)
    listed = [_cfg_option(cfg, name) for name in ("packages", "py_modules")]
    legacy = _is_legacy(_read_pyproject(project_dir))
    return _package_dirs(folders, [*keywords[1:], *listed], project_dir, legacy)


def _read_pyproject(project_dir: Path) -> Mapping[str, Any]:
    """*project_dir*'s ``pyproject.toml``, empty with none that can be
    read."""
    path = project_dir / "pyproject.toml"
    try:
        return read_project_toml(path)
    except (OSError, ValueError, RecursionError) as exc:
        reraise_internal(exc)
        say_over_cap(exc, path)
        return {}


def _read_cfg(project_dir: Path) -> configparser.ConfigParser | None:
    """*project_dir*'s ``setup.cfg``, empty with no such file; ``None`` for
    one that cannot be read."""
    path = project_dir / "setup.cfg"
    cfg = configparser.ConfigParser(interpolation=None)  # as _cfg_value reads
    try:
        if is_input_file(path):
            text = read_project_text(path)
            if (cap := long_space_cap(text)) is not None:
                if first_in_run(cap, once_path(path), COMPANION_NOT_READ):
                    warn_over_cap(_log, cap, str(path), COMPANION_NOT_READ)
                return None
            cfg.read_string(text)
    except (OSError, ValueError, configparser.Error) as exc:
        reraise_internal(exc)
        say_over_cap(exc, path)
        return None
    return cfg


def pyproject_package_dirs(
    pyproject: Mapping[str, Any], project_dir: Path
) -> PackageDirs:
    """Where the ``attr`` in ``[tool.setuptools.dynamic]`` of *pyproject*,
    *project_dir*'s parsed ``pyproject.toml``, is looked for."""
    setuptools = table_at(pyproject, "tool", "setuptools")
    cfg = _read_cfg(project_dir)
    own = _folders(setuptools.get("package-dir"))
    if cfg is None or own is None:
        return PackageDirs()
    keywords = _from_setup_py(project_dir)
    beside = _beside(keywords, cfg, project_dir)
    filled = _filled(own, setuptools.get("packages"), project_dir)
    if filled is None or beside is None:
        return PackageDirs()
    # setup.py's ext_modules do not stop the look for "src" here.
    listed = [keywords.packages, keywords.py_modules]
    listed += [_cfg_option(cfg, name) for name in ("packages", "py_modules")]
    listed += [setuptools.get("packages"), setuptools.get("py-modules")]
    legacy = _is_legacy(pyproject)
    return _package_dirs({**filled, **beside}, listed, project_dir, legacy)
