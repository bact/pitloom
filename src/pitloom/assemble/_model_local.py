# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The local-file steps AI model SBOM and enrichment generators share: read
the model by the scan's rule, hash it, look its id up in the registry.

See also: :mod:`pitloom.assemble._model_generator` (the SBOM) and
:mod:`pitloom.assemble._model_enrich` (the enrichment fragment).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path

from pitloom.assemble.spdx3.ai import lookup_model_id
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.file_hash import HexDigests, file_digests, sha256_digest
from pitloom.core.path_probe import is_missing_errno
from pitloom.extract._model_directory_disk import sidecar_folder
from pitloom.extract.model_target import read_model_file
from pitloom.id_registry import (
    Alias,
    IdRegistry,
    IdRegistrySession,
    artifact_key,
)
from pitloom.id_registry.import_keys import name_key_reason
from pitloom.messages.files import warn_file_unreadable
from pitloom.messages.id_registry_ids import info_name_key

log = logging.getLogger(__name__)


def read_local_model(
    model_path: Path, shown: str | None = None, *, group: bool = True
) -> AiModelMetadata:
    """Read a local model file by the rule a project or wheel scan applies
    (:func:`~pitloom.extract.scanner.read_model_candidate`): a confirmed model
    whose read fails or is over a limit keeps a format-only entry and one
    ``WARNING:``, the per-model entry cap applies, so every surface lists the
    same entry for the same file. A file named here is read by its content,
    whatever its suffix (``x.dat`` with GGUF magic is a GGUF model); see
    :func:`~pitloom.extract.model_target.read_model_file`.

    Messages name the file *shown* (default: *model_path*). With
    ``group=False`` the files beside it are not grouped with it (``loom
    enrich``: its fragment lists none, so it claims none).

    Raises:
        pitloom.messages.CodedFileNotFoundError: *model_path* does not exist
            (``input-not-found``).
        ValueError: The file is not a model of a supported format: see
            :func:`~pitloom.extract.model_target.refuse_not_a_model`.
        OSError: The header cannot be read.
    """
    return read_model_file(model_path, shown=shown, group=group)


def model_folder(model_path: Path) -> Path | None:
    """The folder whose files (a model card) describe the local model at
    *model_path*: a model file's own folder; a model directory's parent,
    resolved lexically, so ``.`` and its name are one
    (:func:`~pitloom.extract._model_directory_disk.sidecar_folder`; none
    for a Git URL's clone root, whose parent is no part of the
    repository)."""
    if os.path.isdir(model_path):
        return sidecar_folder(model_path)
    return model_path.parent


def warn_hash_unread(model_path: Path, exc: OSError) -> None:
    """The ``file-unreadable`` ``WARNING:`` for the model file *model_path*
    that *exc* stopped hashing (no ``verifiedUsing``, the registry lookup not
    gated); none for one gone since it was read: absent."""
    if not is_missing_errno(exc):
        warn_file_unreadable(log, exc, file=model_path, use="for the model hash")


def model_file_digests(model_path: Path) -> HexDigests | None:
    """The SHA-256 and SHA-512 of the model file at *model_path* (its
    ``verifiedUsing``), from one chunked read; ``None`` and one ``WARNING:``
    when it cannot be read. Called after :func:`read_local_model` only, so
    the file is a confirmed model, never a Git LFS pointer (the gate refuses
    that unhashed): its raw and its stated digest are one. A model
    directory has none: its files carry theirs."""
    if os.path.isdir(model_path):
        return None
    try:
        return file_digests(model_path).hex()
    except OSError as exc:
        warn_hash_unread(model_path, exc)
        return None


def model_file_sha256(model_path: Path) -> str | None:
    """The SHA-256 alone of the model file at *model_path*, to gate a
    registry lookup; ``None`` as :func:`model_file_digests`."""
    if os.path.isdir(model_path):
        return None
    try:
        return sha256_digest(model_path).hex()
    except OSError as exc:
        warn_hash_unread(model_path, exc)
        return None


def model_registry_id(
    registry: IdRegistry | None,
    model: AiModelMetadata,
    model_path: Path,
    digest: Callable[[], str | None],
) -> str | None:
    """The registry id of the model file at *model_path* (as given: a
    relative one from the current directory). Its key is its path from the
    registry's root (:func:`~pitloom.id_registry.artifact_key`), looked up
    gated by *digest()*, its ``CANONICAL`` layout alias included (a wheel's
    key for a ``src/`` model, said in one ``INFO:``); outside the root, its
    stem, ungated, with one ``INFO:`` saying why. A message names the model
    by its own name (*model*), else its stem, as a project's does. ``None``
    without a *registry*."""
    if registry is None:
        return None
    stem = model_path.stem
    lookup = artifact_key(registry, path=model_path, name=stem, alias=Alias.CANONICAL)
    if not lookup.path:
        info_name_key(log, "model", stem, name_key_reason(model_path))
    session = IdRegistrySession(registry)
    spdx_id = lookup_model_id(
        session, model.own_name or stem, lookup, digest() if lookup.path else None
    )
    session.info_layout_alias_hits()
    return spdx_id
