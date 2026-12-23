# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each AI model's ``ai_AIPackage`` ID registry lookup: its key, its gated
hit and a document's hits.

See also: :mod:`pitloom.assemble.spdx3.ai` for the model elements built on
the hits (it re-exports the public names here).
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TypeVar

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.project import ProjectFile
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    IdRegistry,
    IdRegistrySession,
    LookupKey,
    join_key,
    model_name_key,
)
from pitloom.messages import emit
from pitloom.messages.id_registry_ids import (
    MODEL_GATE_MISS_LINE,
    REGISTRY_HASH_CONFLICT,
)

log = logging.getLogger(__name__)

_V = TypeVar("_V")

__all__ = [
    "ModelHits",
    "lookup_model_id",
    "model_lookup_key",
    "of_model_file",
    "resolve_ai_model_entity_hits",
]


def _ai_model_label(ai_model: AiModelMetadata, index: int) -> str:
    """A short, human-readable identifier for *ai_model* in an
    :class:`~pitloom.id_registry.IdRegistrySession` collision warning --
    never used as a lookup key, only for the message."""
    return (
        ai_model.own_name
        or ai_model.format_info.file_path_relative
        or ai_model.format_info.file_name
        or f"ai_models[{index}]"
    )


def _info_gate_miss(registry: IdRegistry, claimant: str, lookup: LookupKey) -> None:
    """The one ``registry-hash-conflict`` ``INFO:`` for a model whose lookup,
    gated by its file's SHA-256, missed: for *claimant* when *registry* holds an
    entry under *lookup*'s key (or its display-escaped spelling, as a session tries
    it), whatever its SHA-256. Read only: nothing is claimed."""
    if any(
        registry.get(AI_PACKAGE_TYPE, name, path=lookup.path) is not None
        for name in (lookup.key, escape_display_controls(lookup.key))
    ):
        emit(
            log,
            REGISTRY_HASH_CONFLICT,
            logging.INFO,
            line=MODEL_GATE_MISS_LINE,
            entity=claimant,
        )


def lookup_model_id(
    session: IdRegistrySession,
    claimant: str,
    lookup: LookupKey,
    digest: str | None,
) -> str | None:
    """*session*'s ``ai_AIPackage`` hit for *lookup*, claimed and its key
    recorded (:meth:`~pitloom.id_registry.IdRegistrySession.lookup_key`),
    gated by *digest*, the model file's SHA-256 (``None``: ungated): an
    entry recording no SHA-256, or another, never hits a gated lookup. Such
    a miss gives one ``registry-hash-conflict`` ``INFO:``; every model lookup of
    every surface goes through here."""
    registry = session.registry
    if registry is None or digest is None:
        return session.lookup_key(claimant, AI_PACKAGE_TYPE, lookup)
    on_miss = functools.partial(_info_gate_miss, registry, claimant, lookup)
    return session.lookup_key(
        claimant, AI_PACKAGE_TYPE, lookup, sha256=digest, on_miss=on_miss
    )


def of_model_file(ai_model: AiModelMetadata, by_path: Mapping[str, _V]) -> _V | None:
    """The value in *by_path* (by ``distribution_path``) for *ai_model*'s own
    file, or ``None`` when it has none there."""
    path = ai_model.format_info.file_path_relative
    return by_path.get(path) if path else None


def model_lookup_key(
    ai_model: AiModelMetadata,
    keys: Mapping[str, LookupKey],
    prefix: str | None,
) -> LookupKey:
    """The key *ai_model*'s ``ai_AIPackage`` is looked up and harvested
    under: the key of its own file among the document's *keys* (by
    ``distribution_path``: the one its ``software_File`` has, alias
    included); else, with a project *prefix*
    (:func:`~pitloom.id_registry.keys.project_prefix`), its project-relative
    ``physical_path`` joined to it; else its name as shown
    (:meth:`~pitloom.core.ai_metadata.AiModelMetadata.resolve_name`), keyed
    by :func:`~pitloom.id_registry.keys.model_name_key`."""
    own = of_model_file(ai_model, keys)
    if own is not None:
        return own
    physical = ai_model.format_info.physical_path
    # join_key refuses an absolute (--allow-build temporary) path.
    key = None if prefix is None or not physical else join_key(prefix, physical)
    if key is not None:
        return LookupKey(key, path=True)
    return LookupKey(model_name_key(ai_model.resolve_name()[0]))


@dataclass(frozen=True)
class ModelHits:
    """One document's ``ai_AIPackage`` registry hits (*ids*, one per model,
    ``None`` on a miss), each model's key (*keys*, same order) and the
    *session* they were claimed in."""

    session: IdRegistrySession
    ids: list[str | None]
    keys: list[LookupKey]

    def record(self, model_ids: Sequence[str]) -> None:
        """Record each model's key for the id it got (*model_ids*, model
        order), so a minted id is harvested under it; a hit's own recorded
        key wins (:meth:`~pitloom.id_registry.IdRegistrySession.record_key`)."""
        for spdx_id, lookup in zip(model_ids, self.keys, strict=True):
            key = lookup.written(AI_PACKAGE_TYPE)
            self.session.record_key(spdx_id, AI_PACKAGE_TYPE, key)


def resolve_ai_model_entity_hits(
    ai_models: list[AiModelMetadata],
    session: IdRegistrySession,
    files: Iterable[ProjectFile] = (),
    *,
    keys: Mapping[str, LookupKey] | None = None,
    prefix: str | None = None,
) -> ModelHits:
    """Pre-resolve each of *ai_models*' ``ai_AIPackage`` registry hit, in
    list order (the scanner's order: sorted by distribution path, see
    :func:`pitloom.extract.scanner.discover_ai_models`), before any minting
    starts.

    Each model is looked up once, by :func:`model_lookup_key` over the
    document's file *keys* and project *prefix*, through
    :func:`lookup_model_id`, gated by the SHA-256 of its own file in
    *files*; a model with no file there, or one with no SHA-256, is looked
    up ungated. The caller must reserve every non-``None`` id
    (:func:`~pitloom.core.models.reserve_spdx_ids`) before minting, pass
    them to :func:`add_ai_models` instead of the registry (the build never
    looks the registry up a second time), then :meth:`ModelHits.record`
    the ids it returns.

    A stale registry can give two models one id: only the first (in list
    order, or the first claimant in *session*) reuses it; a later one gets
    its own fresh id, with one ``WARNING: ID registry: ...`` naming both.
    """
    keys = keys or {}
    digests = {pf.distribution_path: pf.digest_sha256 for pf in files}
    lookups = [model_lookup_key(model, keys, prefix) for model in ai_models]
    ids = [
        lookup_model_id(
            session,
            _ai_model_label(ai_model, index),
            lookup,
            of_model_file(ai_model, digests),
        )
        for index, (ai_model, lookup) in enumerate(zip(ai_models, lookups, strict=True))
    ]
    return ModelHits(session, ids, lookups)
