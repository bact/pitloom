# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The local-file steps the AI model SBOM and enrichment generators share:
read the model file, hash it and look its id up in the ID registry.

See also: :mod:`pitloom.assemble._model_generator` (the SBOM generator) and
:mod:`pitloom.assemble._model_enrich` (the enrichment fragment generator).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple

from pitloom.assemble.spdx3._document_file_hits import lookup_file
from pitloom.assemble.spdx3.ai import lookup_model_id
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.config import PitloomConfig
from pitloom.core.file_hash import HexDigests, file_digests, sha256_digest
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.project import FilesOrigin, ProjectFile
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.extract._model_directory_disk import (
    model_directory_name,
    parent_folder,
)
from pitloom.extract.model_target import read_model_file
from pitloom.id_registry import (
    Alias,
    IdRegistry,
    IdRegistrySession,
    artifact_key,
)
from pitloom.id_registry.import_keys import name_key_reason
from pitloom.id_registry.keys import file_lookup_key, join_key, path_key
from pitloom.logging_config import unsaid_lines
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
    whatever its suffix (a GGUF file named ``x.dat`` is a GGUF model); see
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


def asks_for_scan(
    given: ProvenanceScanOptions | None, config: PitloomConfig | None
) -> bool:
    """Whether the Model Provenance Kit runs on a local model: the caller's
    argument *given* asks for it, else its own *config* (a library caller's:
    no key sets it). ``offline`` acts on a local model only then."""
    return given is not None or (
        config is not None and config.provenance_scan is not None
    )


def model_folder(model_path: Path) -> Path | None:
    """The folder whose files (a model card) describe the local model at
    *model_path*: a model file's own folder; a model directory's parent,
    resolved lexically, so ``.`` and its name are one
    (:func:`~pitloom.extract._model_directory_disk.parent_folder`; none
    for a Git URL's clone root, whose parent is no part of the
    repository)."""
    if os.path.isdir(model_path):
        return parent_folder(model_path)
    return model_path.parent


def warn_hash_unread(model_path: Path, exc: OSError) -> None:
    """The ``file-unreadable`` ``WARNING:`` for the model file *model_path*
    *exc* stopped hashing (no hash, the lookup ungated, the ids from the name
    and version alone); none if absent."""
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
    registry lookup and for the ids of its own SBOM; ``None`` as
    :func:`model_file_digests`."""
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
    session = IdRegistrySession(registry)
    spdx_id = _package_hit(session, registry, model, model_path, digest)
    session.info_layout_alias_hits()
    return spdx_id


def model_registry_id_by_content(
    registry: IdRegistry | None,
    model: AiModelMetadata,
    model_path: Path,
    digest: Callable[[], str | None],
) -> str | None:
    """:func:`model_registry_id` where the registry holds this very file: by
    its path, with its SHA-256. Else ``None``: a name, or a path with no
    digest, can be held for another model, a base model above all."""
    if registry is None or path_key(registry, model_path) is None or not digest():
        return None
    return model_registry_id(registry, model, model_path, digest)


def say_alias_hit(
    registry: IdRegistry,
    model: AiModelMetadata,
    model_path: Path,
    digest: Callable[[], str | None],
    spdx_id: str,
) -> None:
    """The one ``INFO:`` of :func:`model_registry_id` when *spdx_id*, the id a
    project's SBOM gives the model, is the one *registry* holds for it under a
    layout alias."""
    with unsaid_lines():
        lookup = artifact_key(
            registry, path=model_path, name=model_path.stem, alias=Alias.CANONICAL
        )
    if not lookup.path:
        return  # outside its root: a name key has no alias
    digest()  # a file that cannot be read is said
    session = IdRegistrySession(registry)
    with unsaid_lines():
        held = _package_hit(session, registry, model, model_path, digest)
    if held == spdx_id:
        session.info_layout_alias_hits()


def _package_hit(
    session: IdRegistrySession,
    registry: IdRegistry,
    model: AiModelMetadata,
    model_path: Path,
    digest: Callable[[], str | None],
) -> str | None:
    """:func:`model_registry_id` in *session*, the layout alias hits not
    said."""
    stem = model_path.stem
    lookup = artifact_key(registry, path=model_path, name=stem, alias=Alias.CANONICAL)
    if not lookup.path:
        info_name_key(log, "model", stem, name_key_reason(model_path))
    return lookup_model_id(
        session, model.own_name or stem, lookup, digest() if lookup.path else None
    )


class ModelRegistryHits(NamedTuple):
    """The registry ids of one local model: its *package*'s, and each member
    file's that has one (*members*, by
    :attr:`~pitloom.core.model_member.MemberFile.name`)."""

    package: str | None = None
    members: Mapping[str, str] = MappingProxyType({})


def _member_keys(registry: IdRegistry, model_path: Path) -> Callable[[str], str | None]:
    """What gives a member file's key in *registry* from its name: its path
    from the model's folder, whose spelling, with that of a model directory's
    own name, is the one on disk; ``None`` for a file outside the root."""
    folder = parent_folder(model_path)
    if folder is None:
        return lambda name: None
    prefix = path_key(registry, folder, on_disk=True)
    if prefix is None:  # the root may be in the folder; a link is not its target
        return lambda name: path_key(registry, folder / name, resolve=False)
    if not os.path.isdir(model_path):
        return lambda name: join_key(prefix, name)
    own = path_key(registry, model_path, on_disk=True)
    typed = f"{model_directory_name(model_path)}/"

    def in_directory(name: str) -> str | None:
        if own is None or not name.startswith(typed):
            return join_key(prefix, name)
        return join_key(own, name.removeprefix(typed))

    return in_directory


def model_registry_hits(
    registry: IdRegistry | None,
    model: AiModelMetadata,
    model_path: Path,
    digest: Callable[[], str | None],
) -> ModelRegistryHits:
    """The ids *registry* holds for the model at *model_path*
    (:func:`model_registry_id`) and for its member files, claimed in one
    session. A member file is looked up as a project at the registry's root
    looks up its own file of that path: by its path from the root, gated by
    its SHA-256 (a Git LFS pointer's ``oid``). Not one with neither (a
    dangling link, a link to a directory or out of the model's folder, an
    unreadable file), whose path alone does not say it is the file the
    registry holds; nor one outside the root."""
    if registry is None:
        return ModelRegistryHits()
    session = IdRegistrySession(registry)
    package = _package_hit(session, registry, model, model_path, digest)
    members: dict[str, str] = {}
    key_of = _member_keys(registry, model_path)
    for member in sorted(model.member_files, key=lambda file: file.name):
        sha256 = member.sha256 or member.lfs_oid
        if sha256 is None:
            continue
        key = key_of(member.name)
        if key is None:
            continue
        file = ProjectFile(key, member.name, digest_sha256=sha256)
        spdx_id = lookup_file(session, file, file_lookup_key(file, FilesOrigin(), ""))
        if spdx_id is not None:
            members[member.name] = spdx_id
    session.info_layout_alias_hits()
    return ModelRegistryHits(package, members)
