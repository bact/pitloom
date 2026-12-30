# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``package_dir`` a setuptools project declares, merged as setuptools
merges it: where an ``attr:`` directive's module is looked for.

``setup(package_dir=...)`` replaces ``setup.cfg``'s ``[options]
package_dir``; either overrides ``tool.setuptools.package-dir`` key by key.
Read quietly: a file that cannot be read or parsed declares none here, and
its own reader says so.

See also: :mod:`pitloom.extract.project._static_module` (the lookup).
"""

from __future__ import annotations

import ast
import configparser
from pathlib import Path
from typing import Any

from pitloom.core.internal_error import reraise_internal
from pitloom.extract.project._setup_cfg_values import cfg_list_items
from pitloom.extract.project.setuptools_py import iter_setup_calls, setup_literal
from pitloom.extract.python_parse import parse_source
from pitloom.messages.targets import is_input_file

__all__ = ["pyproject_package_dir", "setup_files_package_dir"]


def _folders(value: object) -> dict[str, str]:
    """*value* when it maps package names to folders, else nothing."""
    if not isinstance(value, dict):
        return {}
    named = all(isinstance(k, str) and isinstance(v, str) for k, v in value.items())
    return dict(value) if named else {}


def _from_setup_py(project_dir: Path) -> dict[str, str]:
    """The literal ``package_dir`` of the ``setup()`` call whose other
    keywords are read (the first)."""
    path = project_dir / "setup.py"
    try:
        if not is_input_file(path):
            return {}
        tree: ast.Module = parse_source(path.read_bytes(), "setup.py")
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        reraise_internal(exc)
        return {}
    call = next(iter_setup_calls(tree), None)
    for keyword in [] if call is None else call.keywords:
        if keyword.arg == "package_dir":
            return _folders(setup_literal(keyword.value, None))
    return {}


def _from_cfg(text: str) -> dict[str, str]:
    """``[options] package_dir`` *text*: a ``package = folder`` per line, or
    separated by commas."""
    pairs = (item.partition("=") for item in cfg_list_items(text))
    return {name.strip(): folder.strip() for name, equals, folder in pairs if equals}


def setup_files_package_dir(project_dir: Path, cfg_text: str) -> dict[str, str]:
    """The ``package_dir`` of *project_dir*'s ``setup.py``, else *cfg_text*,
    ``setup.cfg``'s; empty when neither declares one."""
    return _from_setup_py(project_dir) or _from_cfg(cfg_text)


def _cfg_text(project_dir: Path) -> str:
    """``setup.cfg``'s ``[options] package_dir`` as written."""
    path = project_dir / "setup.cfg"
    cfg = configparser.ConfigParser()
    try:
        if not is_input_file(path):
            return ""
        cfg.read_string(path.read_text(encoding="utf-8"))
        return cfg.get("options", "package_dir", fallback="")
    except (OSError, ValueError, configparser.Error) as exc:
        reraise_internal(exc)
        return ""


def pyproject_package_dir(setuptools: Any, project_dir: Path) -> dict[str, str]:
    """The ``package_dir`` for *setuptools*, the ``[tool.setuptools]`` table
    of *project_dir*'s ``pyproject.toml``: its ``package-dir``, over which
    setuptools puts what the other two files declare."""
    stated = setuptools.get("package-dir") if isinstance(setuptools, dict) else None
    beside = setup_files_package_dir(project_dir, _cfg_text(project_dir))
    return {**_folders(stated), **beside}
