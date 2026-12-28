# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which setting of a project gives a version that only a build computes (an
SCM tag, an environment variable, a call into the project's code), for the
line that the SBOM states none. No code of the project is run.

See also: :mod:`pitloom.extract.project.pyproject_dynamic` (what is read
without a build) and :mod:`pitloom.assemble.spdx3._document_main_package`
(which says the line, once every source is read and none gave a version).
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from pitloom.core.internal_error import reraise_internal
from pitloom.extract.project.setuptools_py import iter_setup_calls

__all__ = [
    "poetry_plugin_sets_version",
    "pyproject_version_setting",
    "setuptools_version_setting",
]

_POETRY_PLUGIN = "poetry-dynamic-versioning"
#: The tables that turn setuptools-scm on.
_SCM_TABLES = ("setuptools_scm", "setuptools-scm")


def _table(data: object, *keys: str) -> dict[str, Any]:
    """The table at *keys* of *data*, empty when any level is not one."""
    for key in keys:
        data = data.get(key) if isinstance(data, dict) else None
    return data if isinstance(data, dict) else {}


def _scm_table(data: dict[str, object]) -> str | None:
    """The setuptools-scm table *data* has, even empty."""
    tool = _table(data, "tool")
    found = next((name for name in _SCM_TABLES if name in tool), None)
    return None if found is None else f"[tool.{found}]"


def poetry_plugin_sets_version(data: dict[str, object]) -> bool:
    """Whether ``poetry-dynamic-versioning`` is enabled in *data*, a parsed
    ``pyproject.toml``: it writes the version of an SCM tag over the one of
    ``[tool.poetry]``, a stand-in (``0.0.0``)."""
    return _table(data, "tool", _POETRY_PLUGIN).get("enable") is True


def pyproject_version_setting(data: dict[str, object], backend: str | None) -> str:
    """The setting of *data*, a parsed ``pyproject.toml`` with a dynamic
    ``version`` of the build backend *backend*
    (:func:`~pitloom.extract.project.setuptools.detect_build_backend`), that
    gives the version; the build backend itself where none is stated."""
    if backend == "hatchling":
        source = _table(data, "tool", "hatch", "version").get("source")
        if isinstance(source, str) and source:
            return f"[tool.hatch.version] source {source}"
        if _table(data, "tool", "hatch", "version"):
            return "[tool.hatch.version]"
    if backend == "setuptools":
        if "version" in _table(data, "tool", "setuptools", "dynamic"):
            return "tool.setuptools.dynamic.version"
        if (scm := _scm_table(data)) is not None:
            return scm
    if poetry_plugin_sets_version(data):
        return f"[tool.{_POETRY_PLUGIN}]"
    name = _table(data, "build-system").get("build-backend")
    return f"build-backend {name if isinstance(name, str) and name else backend}"


def _uses_scm_keyword(setup_py: Path) -> bool:
    """Whether the ``setup()`` call of *setup_py* turns setuptools-scm on;
    one that cannot be parsed was said by its reader."""
    try:
        tree = ast.parse(setup_py.read_bytes())
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        reraise_internal(exc)
        return False
    call = next(iter_setup_calls(tree), None)
    return call is not None and any(
        keyword.arg == "use_scm_version"
        and not (isinstance(keyword.value, ast.Constant) and not keyword.value.value)
        for keyword in call.keywords
    )


def setuptools_version_setting(
    project_dir: Path, data: dict[str, object] | None, *, cfg_directive: bool
) -> tuple[str, str] | None:
    """The file and the setting that give the version of a project with no
    ``[project]`` table, whose ``setup.cfg`` and ``setup.py`` state none:
    ``setup.cfg``'s own (*cfg_directive*: a ``file:`` or ``attr:`` that gave
    nothing), else setuptools-scm's, in *data* (its ``pyproject.toml``,
    ``None`` with none) or ``setup.py``; ``None`` for a project that declares
    no version at all."""
    if cfg_directive:
        return str(project_dir / "setup.cfg"), "metadata.version"
    scm = _scm_table(data or {})
    if scm is not None:
        return str(project_dir / "pyproject.toml"), scm
    setup_py = project_dir / "setup.py"
    if _uses_scm_keyword(setup_py):
        return str(setup_py), "setup(use_scm_version=...)"
    return None
