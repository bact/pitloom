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
or does not parse is no evidence. One over a limit (its bytes, or the arrays
and objects it opens) is no evidence either, said in one ``over-cap``
``WARNING:`` (:func:`model_config_evidence`): the cap bounds the read, not
what is said.

See also: :class:`pitloom.extract.scan_candidates.ModelCandidate` (the
callbacks these make).
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable, Set
from os.path import abspath
from pathlib import Path, PurePosixPath
from typing import Final

from pitloom.extract._beside import open_regular, shown_beside
from pitloom.extract.ai_model.hf_config import (
    CONFIG_FILE,
    MODEL_CONFIG_CAP,
    MODEL_CONFIG_CONTAINERS_CAP,
    MODEL_CONFIG_MAX_BYTES,
    is_model_config,
    over_containers,
)
from pitloom.extract.ai_model.unread_formats import beside
from pitloom.messages.files import warn_over_cap

__all__ = [
    "CONFIG_READ_BYTES",
    "config_on_disk",
    "config_read_by",
    "listed_beside",
    "model_config_evidence",
]

log = logging.getLogger(__name__)

#: Most bytes of a ``config.json`` read to tell whether it is a model's.
CONFIG_READ_BYTES = MODEL_CONFIG_MAX_BYTES + 1
#: What an over-cap line says of a ``config.json`` the grouping read.
NO_EVIDENCE: Final = (
    "not taken as evidence that the model files beside it are one model"
)


def model_config_evidence(
    raw: bytes | None, shown: str, key: str | None = None
) -> bool:
    """:func:`~pitloom.extract.ai_model.hf_config.is_model_config` of
    *raw*, the bytes read of the ``config.json`` named *shown*, saying in
    one ``over-cap`` ``WARNING:`` (once per file) that one over a
    limit is no evidence: its bytes
    (:data:`~pitloom.extract.ai_model.hf_config.MODEL_CONFIG_CAP`), else the
    arrays and objects it opens
    (:data:`~pitloom.extract.ai_model.hf_config.MODEL_CONFIG_CONTAINERS_CAP`).
    *key* names the file for that once when two spellings name it (a
    folder's file read by two plans). What the file states of the model is
    read apart, with its own line."""
    if raw is not None:
        over = None
        if len(raw) > MODEL_CONFIG_CAP.limit:
            over = MODEL_CONFIG_CAP
        elif over_containers(raw, MODEL_CONFIG_CONTAINERS_CAP.limit):
            over = MODEL_CONFIG_CONTAINERS_CAP
        if over is not None:
            warn_over_cap(log, over, shown, NO_EVIDENCE, once=True, key=key)
            return False
    return is_model_config(raw)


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
    except OSError:
        return None


def config_on_disk(model_path: Path, shown: str) -> Callable[[], bool]:
    """Whether the ``config.json`` beside the file *model_path* on disk
    (named *shown*), spelt exactly, is a Hugging Face model config
    (:func:`model_config_evidence`); read once, on the first ask."""

    @functools.cache
    def configured() -> bool:
        if not beside(model_path)(CONFIG_FILE):
            return False
        path = model_path.with_name(CONFIG_FILE)
        shown_as = shown_beside(shown, CONFIG_FILE)
        return model_config_evidence(_read_quietly(path), shown_as, abspath(path))

    return configured


def config_read_by(
    listed: Callable[[str], bool], read: Callable[[], bytes | None], shown: str
) -> Callable[[], bool]:
    """Whether the ``config.json`` beside the file named *shown* is a
    Hugging Face model config (:func:`model_config_evidence`), where
    *listed* says whether a file of a name is beside it (the producer's
    list) and *read* returns at most :data:`CONFIG_READ_BYTES` of it
    (``None``: not read); read once, on the first ask."""

    @functools.cache
    def configured() -> bool:
        if not listed(CONFIG_FILE):
            return False
        return model_config_evidence(read(), shown_beside(shown, CONFIG_FILE))

    return configured
