# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a producer answers about the files beside a model file: whether a
file of a given name is there (:func:`listed_beside`, from a list of
distribution paths: a project's build file list, a wheel's members, so a
project and the wheel built from it answer alike) and whether the folder's
``config.json`` is a Hugging Face model config, the one evidence that files
there are serialisations of one model (:func:`config_on_disk`,
:func:`config_read_by`; :mod:`pitloom.extract._model_grouping`).

Each read is bounded (:data:`~pitloom.extract.ai_model.hf_config.
MODEL_CONFIG_MAX_BYTES`) and quiet: a config that is absent, cannot be read
or does not parse is no evidence, and its sidecar read says what is wrong
with it.

See also: :class:`pitloom.extract.scan_candidates.ModelCandidate` (the
callbacks these make).
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Set
from pathlib import Path, PurePosixPath

from pitloom.core.path_confine import NotRegularFileError, OutsideRootError
from pitloom.extract._hf_sidecar import open_regular
from pitloom.extract.ai_model.hf_config import (
    CONFIG_FILE,
    MODEL_CONFIG_MAX_BYTES,
    is_model_config,
)
from pitloom.extract.ai_model.sidecar_only import beside

__all__ = [
    "CONFIG_READ_BYTES",
    "config_on_disk",
    "config_read_by",
    "listed_beside",
]

#: Most bytes of a ``config.json`` read to tell whether it is a model's.
CONFIG_READ_BYTES = MODEL_CONFIG_MAX_BYTES + 1


def listed_beside(names: Set[str], member: str) -> Callable[[str], bool]:
    """Whether a file of a given name (a bare name) is beside the file
    *member* (in its directory), by the POSIX distribution paths *names*
    (a project's file list, a wheel's members), spelt exactly."""
    folder = PurePosixPath(member).parent

    def exists(name: str) -> bool:
        return (folder / name).as_posix() in names

    return exists


def _read_quietly(path: Path) -> bytes | None:
    """At most :data:`CONFIG_READ_BYTES` of the regular file *path*, else
    ``None`` (absent, no regular file, unreadable, out of a Git URL's
    clone), quietly."""
    try:
        with open_regular(path) as handle:
            return handle.read(CONFIG_READ_BYTES)
    except (OSError, NotRegularFileError, OutsideRootError):
        return None


def config_on_disk(model_path: Path) -> Callable[[], bool]:
    """Whether the ``config.json`` beside the file *model_path* on disk,
    spelt exactly, is a Hugging Face model config; read once, on the first
    ask."""

    @functools.cache
    def configured() -> bool:
        if not beside(model_path)(CONFIG_FILE):
            return False
        return is_model_config(_read_quietly(model_path.with_name(CONFIG_FILE)))

    return configured


def config_read_by(
    listed: Callable[[str], bool], read: Callable[[], bytes | None]
) -> Callable[[], bool]:
    """Whether the ``config.json`` beside a file is a Hugging Face model
    config, where *listed* says whether a file of a name is beside it (the
    producer's list) and *read* returns at most :data:`CONFIG_READ_BYTES`
    of it (``None``: not read); read once, on the first ask."""

    @functools.cache
    def configured() -> bool:
        return listed(CONFIG_FILE) and is_model_config(read())

    return configured
