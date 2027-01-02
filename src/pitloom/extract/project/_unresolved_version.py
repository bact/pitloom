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
from typing import Any, Final

from pitloom.core.internal_error import reraise_internal
from pitloom.core.pep440 import parse_version
from pitloom.core.project_file import read_project_file, say_over_cap
from pitloom.extract.project._hatch_toml import with_hatch_toml
from pitloom.extract.project.setup_calls import setup_calls
from pitloom.extract.python_parse import parse_source
from pitloom.messages.targets import is_input_file

__all__ = [
    "dynamic_version_source",
    "HATCH_DEFAULT_PATTERN",
    "has_scm_table",
    "hatch_own_pattern",
    "poetry_plugin_enabled",
    "poetry_version_is_stand_in",
    "pyproject_version_setting",
    "setuptools_version_setting",
    "table_at",
]

_POETRY_PLUGIN = "poetry-dynamic-versioning"
_SCM_KEYWORD = "setup(use_scm_version=...)"
_POETRY_BACKEND = "poetry_dynamic_versioning.backend"
_HATCH_TABLE = "[tool.hatch.version]"
#: The tables that turn setuptools-scm on.
_SCM_TABLES = ("setuptools_scm", "setuptools-scm")


def table_at(data: object, *keys: str) -> dict[str, Any]:
    """The table at *keys* of *data*, empty when any level is not one."""
    for key in keys:
        data = data.get(key) if isinstance(data, dict) else None
    return data if isinstance(data, dict) else {}


def _scm_table(data: dict[str, object]) -> str | None:
    """The setuptools-scm table *data* has, even empty."""
    tool = table_at(data, "tool")
    found = next((name for name in _SCM_TABLES if name in tool), None)
    return None if found is None else f"[tool.{found}]"


def has_scm_table(data: dict[str, object]) -> bool:
    """Whether *data*, a parsed ``pyproject.toml``, turns setuptools-scm on."""
    return _scm_table(data) is not None


#: Hatchling's own ``pattern`` (``hatchling.version.core.DEFAULT_PATTERN``).
HATCH_DEFAULT_PATTERN: Final = (
    r'(?i)^(__version__|VERSION) *= *([\'"])v?(?P<version>.+?)\2'
)


def hatch_own_pattern(data: dict[str, object]) -> bool:
    """Whether the ``[tool.hatch.version]`` of *data* has a ``pattern`` other
    than Hatchling's: a regular expression the project wrote, not run, or no
    text, which Hatchling refuses (``true`` and ``[]`` too)."""
    table = table_at(data, "tool", "hatch", "version")
    regex = table.get("source", "regex") == "regex"
    return regex and table.get("pattern", "") not in ("", HATCH_DEFAULT_PATTERN)


def poetry_plugin_enabled(data: dict[str, object]) -> bool:
    """Whether ``poetry-dynamic-versioning`` is enabled in *data*, a parsed
    ``pyproject.toml``, by the plugin's own test: any value true to Python,
    so the text ``"false"`` too."""
    return bool(table_at(data, "tool", _POETRY_PLUGIN).get("enable"))


def poetry_version_is_stand_in(data: dict[str, object], version: str) -> bool:
    """Whether the enabled ``poetry-dynamic-versioning`` of *data* writes the
    version of an SCM tag over *version*, the one ``[tool.poetry]`` states.

    The plugin's own build backend does so in every build. Another backend
    builds *version* as stated (only ``poetry build`` with the plugin does
    not), so there only one whose release is all zeros is a stand-in."""
    if not poetry_plugin_enabled(data):
        return False
    if table_at(data, "build-system").get("build-backend") == _POETRY_BACKEND:
        return True
    parsed = parse_version(version)
    return parsed is not None and not any(parsed.release)


def pyproject_version_setting(data: dict[str, object], backend: str | None) -> str:
    """The setting of *data*, a parsed ``pyproject.toml`` with a dynamic
    ``version`` of the build backend *backend*
    (:func:`~pitloom.extract.project.setuptools.detect_build_backend`), that
    gives the version; the build backend itself where none is stated."""
    if backend == "hatchling":
        table = table_at(data, "tool", "hatch", "version")
        source = table.get("source")
        given = f" source {source}" if isinstance(source, str) and source else ""
        if table:
            own = " pattern" if hatch_own_pattern(data) else given
            return f"{_HATCH_TABLE}{own}"
    if backend == "setuptools":
        if "version" in table_at(data, "tool", "setuptools", "dynamic"):
            return "tool.setuptools.dynamic.version"
        if (scm := _scm_table(data)) is not None:
            return scm
    if poetry_plugin_enabled(data):
        return f"[tool.{_POETRY_PLUGIN}]"
    name = table_at(data, "build-system").get("build-backend")
    return f"build-backend {name if isinstance(name, str) and name else backend}"


def _uses_scm_keyword(setup_py: Path) -> bool:
    """Whether a ``setup()`` call of *setup_py* turns setuptools-scm on;
    one that cannot be parsed was said by its reader, and one over its cap is
    said here too."""
    try:
        if not is_input_file(setup_py):
            return False
        tree = parse_source(read_project_file(setup_py), "setup.py")
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        reraise_internal(exc)
        say_over_cap(exc, setup_py)
        return False
    return any(
        keyword.arg == "use_scm_version"
        and not (isinstance(keyword.value, ast.Constant) and not keyword.value.value)
        for call in setup_calls(tree)
        for keyword in call.keywords
    )


def dynamic_version_source(
    pyproject_path: Path, data: dict[str, object], backend: str | None
) -> tuple[str, str]:
    """The file and the setting that give the dynamic ``version`` of *data*,
    the parsed *pyproject_path*, as :func:`pyproject_version_setting`, or
    ``setup.py`` when setuptools takes it from an SCM there, or ``hatch.toml``."""
    if (
        backend == "setuptools"
        and "version" not in table_at(data, "tool", "setuptools", "dynamic")
        and _scm_table(data) is None
        and _uses_scm_keyword(setup_py := pyproject_path.parent / "setup.py")
    ):
        return str(setup_py), _SCM_KEYWORD
    data, place = with_hatch_toml(pyproject_path, data, backend)
    setting = pyproject_version_setting(data, backend)
    if place.file != pyproject_path:
        table = f"[{place.name}]"
        named = setting.startswith(_HATCH_TABLE)
        setting = setting.replace(_HATCH_TABLE, table) if named else table
    return str(place.file), setting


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
        return str(setup_py), _SCM_KEYWORD
    return None
