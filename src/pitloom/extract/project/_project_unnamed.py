# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project or sdist that states no name (``project-name-missing``):
which ``pyproject.toml`` is refused, and the ``WARNING:`` for what still gets
an SBOM.

Refused: a ``[project]`` table (PEP 621 requires its name), a Poetry project
(Poetry refuses it, though pip would build one with no ``[build-system]`` by
setuptools, which reads nothing of ``[tool.poetry]``), and a build backend that
takes the name from these tables alone (:data:`_NAME_NEEDED`). setuptools (also
the backend of a file that declares none) names a project after its package,
and another backend may read the name elsewhere (meson.build, Cargo.toml):
those build, and are not refused.

See also: :mod:`pitloom.extract.project.reader` (the read),
:mod:`pitloom.extract.project.poetry`, :mod:`pitloom.extract.wheel` (a wheel
with no name).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from pitloom.core._project_toml import load_project_toml
from pitloom.core.document import name_known
from pitloom.core.internal_error import reraise_internal
from pitloom.core.project import ProjectMetadata, is_sdist_archive
from pitloom.extract.project._poetry_fields import is_table
from pitloom.extract.project.poetry import extract_poetry_metadata
from pitloom.extract.project.setuptools import (
    backend_identifier,
    declared_build_backend,
)
from pitloom.logging_config import once_path
from pitloom.messages import CodedValueError, Line, emit
from pitloom.messages.files import METADATA_USE
from pitloom.messages.metadata import (
    BACKEND_NAME_LINE,
    NO_TABLE_NAME_LINE,
    POETRY_NAME_LINE,
    PROJECT_NAME_MISSING,
    PYPROJECT_NAME_LINE,
    SDIST_NAME_LINE,
    relay_coded_warning,
)

__all__ = [
    "name_refusal",
    "require_project_name",
    "say_poetry_unread",
    "warn_project_unnamed",
]

log = logging.getLogger(__name__)

#: The build backends, by
#: :func:`~pitloom.extract.project.setuptools.backend_identifier`, that refuse
#: a project neither ``[project]`` nor ``[tool.poetry]`` names (measured, each
#: with such a project).
_NAME_NEEDED = frozenset(
    {"flit", "hatchling", "pdm", "poetry", "scikit_build_core", "uv_build"}
)


def _tool_table(data: dict[str, Any], name: str) -> dict[str, Any]:
    """``[tool.<name>]`` of *data*; ``{}`` when it is not a table or absent."""
    tool = data.get("tool")
    table = tool.get(name) if isinstance(tool, dict) else None
    return table if table is not None and is_table(table) else {}


def _refusing_backend(data: dict[str, Any]) -> str | None:
    """The build backend *data* declares, when it is known to refuse a
    project with no name (:data:`_NAME_NEEDED`); ``None`` for another, for
    one the project itself holds (``backend-path``), for Flit with its own
    ``[tool.flit.metadata]``, whose module names the project, and for
    scikit-build-core's wrapper of setuptools."""
    declared = declared_build_backend(data)
    if declared is None or "backend-path" in data["build-system"]:
        return None
    backend = backend_identifier(declared)
    if declared.startswith("scikit_build_core.setuptools"):
        return None
    if backend == "flit" and "metadata" in _tool_table(data, "flit"):
        return None
    return declared if backend in _NAME_NEEDED else None


def name_refusal(data: dict[str, Any], pyproject_path: Path) -> CodedValueError | None:
    """The error (``project-name-missing``) for *pyproject_path*, parsed as
    *data*, which gives no project name, when Poetry or its build backend
    would refuse it (no setup.cfg or setup.py can name it); else ``None``.

    Kept, for :func:`warn_project_unnamed` to say: a Poetry project with
    ``package-mode = false``, which needs no name, and one whose backend may
    build it. ``[tool.poetry]`` without a ``[build-system]`` is Poetry's."""
    if "project" in data:
        return _missing(PYPROJECT_NAME_LINE, pyproject_path)
    poetry = _tool_table(data, "poetry")
    if poetry.get("package-mode") is False:
        return None
    backend = _refusing_backend(data)
    if poetry and (backend is not None or "build-system" not in data):
        return _missing(POETRY_NAME_LINE, pyproject_path)
    if backend is not None:
        return _missing(BACKEND_NAME_LINE, pyproject_path, backend=backend)
    return None


def _missing(line: Line, pyproject_path: Path, **values: str) -> CodedValueError:
    return CodedValueError(
        PROJECT_NAME_MISSING, line=line, file=pyproject_path, **values
    )


def require_project_name(
    pyproject_path: Path, metadata: ProjectMetadata, *, required: bool
) -> None:
    """Refuse the project of *pyproject_path*, whose *metadata* has no name,
    when :func:`name_refusal` says so; called only when no setup.cfg or
    setup.py can name it. An empty-named package would drop
    the version and dependencies the file gives. Not *required* (a
    config-only read), nothing is checked.

    Raises:
        pitloom.messages.CodedValueError: ``project-name-missing``.
    """
    if not required or metadata.name:
        return
    data: dict[str, Any] = load_project_toml(
        pyproject_path, kind="pyproject.toml", use=METADATA_USE
    )
    if refusal := name_refusal(data, pyproject_path):
        raise refusal


def say_poetry_unread(project_dir: Path, exc: ValueError) -> None:
    """The one ``WARNING:`` per process that the ``[tool.poetry]`` of
    *project_dir* could not be read (*exc*), so that nothing but its
    ``poetry.lock`` is."""
    key = f"poetry-unread|{once_path(project_dir)}|{exc}"
    relay_coded_warning(log, exc, quiet=False, once=key)


def warn_project_unnamed(project_dir: Path, metadata: ProjectMetadata) -> None:
    """Say, once per process, why *metadata*, resolved from *project_dir* (a
    directory or an sdist) for its SBOM, names no project: ``[tool.poetry]``
    could not be read, a missing name most often, there is no table to name
    one, or no file of the sdist does. Nothing when it has a name, or
    *project_dir* has no ``pyproject.toml``. A project
    :func:`require_project_name` refuses does not come here."""
    if is_sdist_archive(project_dir):
        if not name_known(metadata):
            emit(
                log,
                PROJECT_NAME_MISSING,
                logging.WARNING,
                line=SDIST_NAME_LINE,
                once=f"project-unnamed|{once_path(project_dir)}",
                archive=project_dir.name,
            )
        return
    path = project_dir / "pyproject.toml"
    if metadata.name or not os.path.isfile(path):
        return
    try:
        data: dict[str, Any] = load_project_toml(
            path, kind="pyproject.toml", use=METADATA_USE
        )
    except (OSError, ValueError) as exc:
        # A caller who gave the metadata and the config needs no such file.
        reraise_internal(exc)
        return
    tool = data.get("tool")
    poetry = tool.get("poetry") if isinstance(tool, dict) else None
    if poetry and is_table(poetry):
        try:
            extract_poetry_metadata(data, project_dir, quiet=True)
        except ValueError as exc:
            reraise_internal(exc)
            say_poetry_unread(project_dir, exc)
    elif "project" not in data:
        emit(
            log,
            PROJECT_NAME_MISSING,
            logging.WARNING,
            line=NO_TABLE_NAME_LINE,
            once=f"project-unnamed|{once_path(project_dir)}",
            file=path,
        )
