# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``WARNING:`` (``project-name-missing``) for a project whose SBOM is
written though its ``pyproject.toml`` names no project.

See also: :mod:`pitloom.extract.project.reader` (which refuses a
``[project]`` table with no name), :mod:`pitloom.extract.project.poetry`.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from pitloom.core._project_toml import load_project_toml
from pitloom.core.internal_error import reraise_internal
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project._poetry_fields import is_table
from pitloom.extract.project.poetry import extract_poetry_metadata
from pitloom.logging_config import once_path
from pitloom.messages import emit
from pitloom.messages.files import METADATA_USE
from pitloom.messages.metadata import (
    NO_TABLE_NAME_LINE,
    PROJECT_NAME_MISSING,
    relay_coded_warning,
)

__all__ = ["say_poetry_unread", "warn_project_unnamed"]

log = logging.getLogger(__name__)


def say_poetry_unread(project_dir: Path, exc: ValueError) -> None:
    """The one ``WARNING:`` per process that the ``[tool.poetry]`` of
    *project_dir* could not be read (*exc*), so that nothing but its
    ``poetry.lock`` is."""
    key = f"poetry-unread|{once_path(project_dir)}|{exc}"
    relay_coded_warning(log, exc, quiet=False, once=key)


def warn_project_unnamed(project_dir: Path, metadata: ProjectMetadata) -> None:
    """Say, once per process, why *metadata*, resolved from *project_dir* for
    its SBOM, names no project: ``[tool.poetry]`` could not be read, a missing
    name most often, or there is no table to name one. Nothing when it has a
    name, or *project_dir* has no ``pyproject.toml``. A ``[project]`` table
    with no name is refused before."""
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
