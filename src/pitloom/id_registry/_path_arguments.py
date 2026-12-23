# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The paths an :class:`~pitloom.id_registry.IdRegistry` method is given."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, cast

from pitloom._sbom_io import refuse_empty_path
from pitloom.core.given_path import TypedPath
from pitloom.messages.config import require_path_argument
from pitloom.messages.targets import refuse_empty_input

if TYPE_CHECKING:
    import os

    _Given = str | os.PathLike[str]

__all__ = ["input_path", "path_argument"]


def input_path(value: object) -> Path:
    """*value*, a path :meth:`IdRegistry.generate` indexes, as
    :func:`path_argument` gives it; an empty one is a path where nothing
    is (``input-not-found``, as ``loom id generate ''`` says), not an
    option's error.

    Raises:
        pitloom.messages.CodedTypeError: *value* is not a path
            (``option-invalid``).
        pitloom.messages.CodedFileNotFoundError: *value* is spelt ``""``.
    """
    require_path_argument(value, "paths")
    refuse_empty_input(cast("_Given", value), "PATH")
    return path_argument(value, "paths")


def path_argument(value: object, name: str) -> Path:
    """*value*, given to the parameter *name* that takes a path, as a
    :class:`~pathlib.Path` keeping its spelling (a ``str`` as a
    :class:`~pitloom.core.given_path.TypedPath`).

    Raises:
        pitloom.messages.CodedTypeError: *value* is not a path
            (``option-invalid``).
        pitloom.messages.CodedValueError: *value* is spelt ``""``, which
            :class:`pathlib.Path` would read as the current directory
            (``option-invalid``, ``non-empty``).
    """
    refuse_empty_path(value, name)
    if isinstance(value, Path):
        return value
    return TypedPath(cast("_Given", value))
