# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A loom dataset package's digest, the comment its Merkle root carries,
and the messages of its registry lookup, shared by loom and ``loom id
generate -e``; and what loom records of the digest beside the hash (its
size and the evidence of each, :func:`digest_evidence`).

See also: :mod:`pitloom._loom_dataset` (the elements) and
:mod:`pitloom.core.dataset_hash` (hashing).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._loom_caller import (
    HASH_PROVENANCE_FIELD,
    derived_claim,
    hash_provenance,
)
from pitloom.core import claim as cm
from pitloom.core.claim.technique_names import TECHNIQUE_MERKLE_ROOT
from pitloom.core.dataset_hash import DatasetDigest, hash_dataset
from pitloom.core.evidence import (
    BYTE_SIZE_FIELD,
    MEASURED_READ,
    MEASURED_STAT,
    NOT_MEASURED,
    Fact,
    count_fact,
    record_fact,
)
from pitloom.core.file_hash import HexDigests, hashes_text
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.lfs_pointer import pointer_entry
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.id_registry import (
    DATASET_PACKAGE_TYPE,
    IdRegistry,
    LookupKey,
    registry_file_path,
)
from pitloom.id_registry.import_keys import name_key_reason
from pitloom.messages import emit
from pitloom.messages.id_registry_ids import (
    DATASET_DIR_LINE,
    HASHLESS_PIN_LINE,
    OUTSIDE_ROOT_LINE,
    REGISTRY_CONFLICT_FILE_SET,
    REGISTRY_HASH_MISSING,
    REGISTRY_PATH_KEY_UNUSABLE,
    UNGATED_LINE,
    info_name_key,
)

log = logging.getLogger("pitloom.loom")

__all__ = [
    "DigestEvidence",
    "dataset_digest",
    "digest_evidence",
    "info_key",
    "merkle_root_comment",
    "name_key_reason",
    "record_size",
    "warn_outside_root",
    "warn_registry_left_out",
]


def warn_outside_root(name: str, registry: IdRegistry) -> None:
    """Say the file *name* lies outside *registry*'s project root, so it
    has no path key."""
    emit(
        log,
        REGISTRY_PATH_KEY_UNUSABLE,
        logging.WARNING,
        line=OUTSIDE_ROOT_LINE,
        entity=name,
        root=registry.root_dir(),
    )


def warn_registry_left_out(name: str, registry: IdRegistry | None) -> None:
    """Say the file of *registry* was left out of the directory dataset
    *name*."""
    emit(
        log,
        REGISTRY_CONFLICT_FILE_SET,
        logging.WARNING,
        line=DATASET_DIR_LINE,
        file=registry_file_path(registry),
        dir=name,
    )


def _files(count: int) -> str:
    return "1 file" if count == 1 else f"{count} files"


def merkle_root_comment(file_count: int, pointers: int = 0) -> str:
    """The ``Hash.comment`` of a directory dataset's Merkle root, *pointers*
    of whose files are Git LFS pointers (hashed by their ``oid``)."""
    comment = (
        f"SHA-256 Merkle root over {_files(file_count)} (path and content) in "
        "dataset directory, not a hash of a single artifact"
    )
    if pointers:
        comment += f"; Git LFS pointer oid for {_files(pointers)}; content not read"
    return comment


def dataset_digest(
    registry: IdRegistry | None, path: Path, *, max_bytes: int, sha512: bool = False
) -> DatasetDigest:
    """The digest a dataset package at *path* carries and is looked up by
    (:func:`~pitloom.core.dataset_hash.hash_dataset` within *max_bytes*),
    *registry*'s own file left out of a directory: loom and ``id generate
    -e`` both hash through here, so they cannot disagree. *sha512* (loom,
    whose SBOM describes the file) adds a file's SHA-512 from the same read;
    the lookup key is the SHA-256 either way."""
    return hash_dataset(
        path, max_bytes=max_bytes, exclude=registry_file_path(registry), sha512=sha512
    )


def info_key(
    registry: IdRegistry,
    name: str,
    lookup: LookupKey,
    digest: str | None,
    registered: str | None,
) -> None:
    """The one ``INFO:`` for a dataset package not keyed by its path or
    not gated by its content, if any: keyed by its name
    (``registry-path-key-unusable``), looked up ungated or matched a pin
    recording no hash (``registry-hash-missing``)."""
    key = lookup.key
    if not lookup.path:
        info_name_key(log, "dataset", key, name_key_reason(name))
    elif digest is None:
        emit(log, REGISTRY_HASH_MISSING, logging.INFO, line=UNGATED_LINE, entity=key)
    elif registered is not None and digest not in _held_hashes(registry, lookup.key):
        emit(
            log,
            REGISTRY_HASH_MISSING,
            logging.INFO,
            line=HASHLESS_PIN_LINE,
            entity=key,
        )


def _held_hashes(registry: IdRegistry, key: str) -> set[str | None]:
    """The hashes held for the dataset path *key*, as given and display-escaped
    (the spellings a lookup tries)."""
    spellings = (key, escape_display_controls(key))
    return {
        entry.sha256
        for entry in (
            registry.get(DATASET_PACKAGE_TYPE, s, path=True) for s in spellings
        )
        if entry is not None
    }


@dataclass(frozen=True)
class DigestEvidence:
    """What a loom dataset package records of its digest beside the hash.

    Attributes:
        hash: Its ``verifiedUsing``: read in full (``measured_read``),
            copied from a Git LFS pointer's ``oid`` (``declared``), or
            ``not_measured`` with the reason it was not read (over the cap,
            a file unreadable, a directory unlistable); ``None`` for no hash
            and no reason.
        size: Its ``dataset_datasetSize``, in bytes: the bytes hashed
            (``measured_read``), the ``stat()`` size of a file not read
            (``measured_stat``), or ``not_measured`` (withheld for a file not
            read that may be a pointer, or over the largest integer
            canonical JSON writes); ``None`` for no size and no entry.
        hash_provenance: The provenance entry of *hash*: the measured one
            (``merkle-root`` for a directory), the pointer's claim for a
            declared one, the ``not-measured`` one with its reason;
            ``None`` for no hash.
        size_provenance: The entry of *size* (``byte_size``), for every
            size: ``byte-count`` for one read, ``file-stat`` for one taken
            from the file system or not measured; ``None`` for no size.

    Raises:
        pitloom.core.internal_error.InternalError: An entry is missing for
            a fact, or given for none (an instance built by hand would
            otherwise fall back, in
            :func:`pitloom.core.evidence.record_fact`, to the fact's own
            form).
    """

    hash: Fact[str] | None = None
    size: Fact[int] | None = None
    hash_provenance: str | None = None
    size_provenance: str | None = None

    def __post_init__(self) -> None:
        pairs = (
            (self.hash is not None, self.hash_provenance),
            (self.size is not None, self.size_provenance),
        )
        for writes, entry in pairs:
            if writes != (entry is not None):
                raise InternalError("a digest's evidence and its entries disagree")


def _unread_entry(field: str, technique: str, label: str, reason: str | None) -> str:
    """The entry of a *field* not measured for *reason*."""
    found = derived_claim(field, label, technique, cm.NOT_MEASURED, reason=reason)
    return claim_entry(found)


def _size_entry(size: Fact[int], label: str) -> str:
    """The entry of *size*, a fact about the file *label* names: counted
    from the bytes read (``byte-count``), else taken from the file system
    (``file-stat``), measured or not."""
    if size.level == NOT_MEASURED:
        return _unread_entry(
            BYTE_SIZE_FIELD, cm.TECHNIQUE_FILE_STAT, label, size.reason
        )
    technique = (
        cm.TECHNIQUE_BYTE_COUNT
        if size.level == MEASURED_READ
        else cm.TECHNIQUE_FILE_STAT
    )
    return claim_entry(derived_claim(BYTE_SIZE_FIELD, label, technique, cm.MEASURED))


def _root_evidence(root: str, label: str, pointers: bool) -> DigestEvidence:
    """What is recorded of *root*, the Merkle root of the directory *label*
    names: measured, or ``declared`` when some of its files are Git LFS
    *pointers*, whose hashes went into it unchecked."""
    claim = derived_claim(
        HASH_PROVENANCE_FIELD,
        label,
        TECHNIQUE_MERKLE_ROOT,
        cm.DECLARED if pointers else cm.MEASURED,
        value=hashes_text([("sha256", root)]),
    )
    fact = Fact.declared(root, label) if pointers else Fact.measured_read(root)
    return DigestEvidence(fact, hash_provenance=claim_entry(claim))


def digest_evidence(found: DatasetDigest, label: str) -> DigestEvidence:
    """What the dataset package of *found*, the file or directory *label*
    names (:func:`~pitloom._loom_caller.cwd_relative_label`), records of it
    beside the hash: the one place its evidence level is decided. A directory:
    its root (:func:`_root_evidence`). A Git LFS pointer: its hash declared
    and no size (the pointer's own is not the content's). Not read, for the
    reason *found* gives (over the cap, a file unreadable, a directory
    unlistable): the hash ``not_measured`` with that
    reason, and a file's ``stat()`` size when known; a file with none (it may
    be a pointer, or its ``stat()`` failed) gets a ``not_measured`` size.
    Hashed: the hash and the size read, each with its entry. Else
    (absent, empty, gone since found: no reason) nothing. A directory has
    no size and no size entry. Each entry is written from a claim about
    *label* as given."""
    hex_digest = found.hex_digest
    if hex_digest is not None and found.kind == "dir":
        return _root_evidence(hex_digest, label, bool(found.lfs_pointers))
    if found.lfs_pointers and hex_digest is not None:
        return DigestEvidence(
            Fact.declared(hex_digest, label), hash_provenance=pointer_entry(label)
        )
    if found.omitted is not None:
        unread: Fact[str] = Fact.not_measured(label, found.omitted)
        hash_entry = _unread_entry(
            HASH_PROVENANCE_FIELD, cm.TECHNIQUE_CONTENT_HASH, label, found.omitted
        )
        size: Fact[int] | None = None
        if found.size is not None:
            size = count_fact(found.size, MEASURED_STAT, label, BYTE_SIZE_FIELD)
        elif found.kind == "file":
            size = Fact.not_measured(label, found.omitted)
        return DigestEvidence(
            unread,
            size,
            hash_entry,
            None if size is None else _size_entry(size, label),
        )
    if hex_digest is None:
        return DigestEvidence()
    read = Fact.measured_read(hex_digest)
    hashed = hash_provenance(label, HexDigests(hex_digest, found.hex_sha512), None)
    if found.size is None:
        return DigestEvidence(read, hash_provenance=hashed)
    size = count_fact(found.size, MEASURED_READ, label, BYTE_SIZE_FIELD)
    return DigestEvidence(read, size, hashed, _size_entry(size, label))


def record_size(
    package: spdx3.dataset_DatasetPackage,
    provenance: dict[str, str],
    evidence: DigestEvidence,
) -> None:
    """Record *evidence*'s size on *package* and in its *provenance*, after
    what its sources stated (:func:`~pitloom.core.evidence.record_fact`): a
    measured size replaces a stated one and its provenance; a
    ``not_measured`` one leaves a stated size and its provenance."""

    def set_size(size: int) -> None:
        package.dataset_datasetSize = size

    record_fact(
        provenance,
        BYTE_SIZE_FIELD,
        evidence.size,
        set_size,
        entry=evidence.size_provenance,
    )
