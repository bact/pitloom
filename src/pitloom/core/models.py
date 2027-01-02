# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""SPDX 3 data models for representing software bill of materials.

See Also:
    :mod:`pitloom.core._models_wheel` for wheel file scanning and header parsing.
"""

from __future__ import annotations

import hashlib
import re
import threading
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid4, uuid5

from packaging.utils import canonicalize_name
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core._models_wheel import get_wheel_files
from pitloom.core._models_wheel_header import _resolve_file_header_extras
from pitloom.core._models_wheel_types import FileHeaderExtras
from pitloom.core.internal_error import InternalError
from pitloom.core.iri import doc_namespace, iri_segment
from pitloom.core.relationship_class import relationship_class
from pitloom.core.requirements import normalize_dependency_specifier
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.core.unkept_params import mask_value

if TYPE_CHECKING:
    from pathlib import PurePath

    from pitloom.core.project import ProjectFile

# Fixed pitloom namespace UUID, stable across all versions.
# Derived from: uuid5(NAMESPACE_URL, "https://github.com/bact/pitloom")
# DO NOT CHANGE: it determines every generated SBOM document UUID.
PITLOOM_NS = UUID("aecb050b-c1a4-5c3f-aaa7-d8e12dee7e5b")


@dataclass
class _Numbers:
    """The numbers in the ids of one document, for each prefix. Threads may
    share them: a number is taken in one step (``next``), so by one of them."""

    #: Those not given yet: "Package" -> 4, 5, ...
    left: dict[str, count[int]] = field(default_factory=dict)
    #: Those an id registry holds in this document's own namespace
    #: (:func:`reserve_spdx_ids`), never given.
    reserved: dict[str, set[int]] = field(default_factory=dict)


# pylint: disable-next=too-few-public-methods
class _Begun(threading.local):
    """The documents a thread has begun (:func:`_clear_doc_counters`). Each
    thread has its own: two that build one project have one document id, and
    one build must not go on from, nor start anew, the numbers of the other."""

    def __init__(self) -> None:
        self.documents: dict[str, _Numbers] = {}


_BEGUN = _Begun()

#: The documents no thread has begun: a ``loom.run()``'s, whose id is its
#: own and whose elements any thread may add.
_SHARED: dict[str, _Numbers] = {}

__all__ = [
    "PITLOOM_NS",
    "FileHeaderExtras",
    "_build_merkle_tree",
    "_clear_doc_counters",
    "_forget_shared_counters",
    "_resolve_file_header_extras",
    "archive_base_name",
    "build_pypi_purl",
    "is_pypi_name",
    "build_relationship",
    "compute_doc_uuid",
    "generate_spdx_id",
    "get_wheel_files",
    "merkle_root",
    "merkle_root_of_files",
    "reserve_spdx_ids",
]


#: A name a PyPI project can have (PEP 508), in ASCII only.
_PYPI_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")


def is_pypi_name(name: str) -> bool:
    """Whether a PyPI project can have the name *name*: not a requirement
    whose name could not be read, nor text that did not decode."""
    return _PYPI_NAME.fullmatch(name) is not None


def build_pypi_purl(name: str, version: str | None) -> str | None:
    """Return a canonical ``pkg:pypi/<name>[@<version>]`` Package URL;
    ``None`` for a name that is none of PyPI's (:func:`is_pypi_name`)."""
    if not is_pypi_name(name):
        return None
    base = f"pkg:pypi/{canonicalize_name(name)}"
    if version and version != UNKNOWN_VERSION:
        return f"{base}@{version.replace('+', '%2B')}"
    return base


def _clear_doc_counters(doc_uuid: str) -> None:
    """Begin the document *doc_uuid* in this thread: its ids are numbered from
    1, with none reserved, whatever another thread does with the same one."""
    _BEGUN.documents[doc_uuid] = _Numbers()


def _forget_shared_counters(doc_uuid: str) -> None:
    """Drop the numbers of *doc_uuid*, a document no thread has begun."""
    _SHARED.pop(doc_uuid, None)


def _numbers_of(doc_uuid: str) -> _Numbers:
    """The numbers of *doc_uuid*: this thread's own if it has begun it, else
    those every thread shares."""
    own = _BEGUN.documents.get(doc_uuid)
    return _SHARED.setdefault(doc_uuid, _Numbers()) if own is None else own


def _build_merkle_tree(leaf_hashes: list[bytes]) -> str:
    """Build a binary Merkle tree from *leaf_hashes* and return the root as hex."""
    nodes: list[bytes] = list(leaf_hashes)
    while len(nodes) > 1:
        next_level: list[bytes] = []
        for i in range(0, len(nodes), 2):
            if i + 1 < len(nodes):
                combined = hashlib.sha256(nodes[i] + nodes[i + 1]).digest()
            else:
                combined = nodes[i]  # unpaired: promote unchanged
            next_level.append(combined)
        nodes = next_level
    return nodes[0].hex()


def merkle_root(leaves: Sequence[bytes]) -> str:
    """The hex root of the binary Merkle tree over *leaves*, in the order
    given: a pair hashes to ``sha256(left + right)``, an unpaired node is
    promoted unchanged, so one leaf is its own root.

    The one tree algorithm for a package and a dataset directory; the
    caller orders the leaves and decides what a leaf holds.

    Raises:
        pitloom.core.internal_error.InternalError: *leaves* is empty
            (there is no root to give).
    """
    if not leaves:
        raise InternalError("merkle_root() needs at least one leaf")
    return _build_merkle_tree(list(leaves))


def merkle_root_of_files(files: Iterable[ProjectFile]) -> str | None:
    """The package Merkle root of *files*, or ``None`` for no files.

    Files sorted by ``distribution_path``; a leaf is a file's raw SHA-256
    digest. A wheel's root is taken over its payload (see
    :func:`pitloom.extract.wheel.payload_files`). :func:`get_wheel_files`
    hashes the source files the build backend selects, so its root equals a
    built wheel's only while the build adds no payload of its own (shared
    data, scripts, generated or repaired files) and no Git LFS pointer is
    among them: a checkout's leaf for a pointer is its ``oid``, a wheel's
    the pointer text's digest (``bytes_as_is``, as the hook takes it). Every
    file must carry a ``digest_sha256``.
    """
    ordered = sorted(files, key=lambda f: f.distribution_path)
    if not ordered:
        return None
    return merkle_root([bytes.fromhex(cast(str, f.digest_sha256)) for f in ordered])


_DEP_NAME_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?")


def _normalize_dep(dep: str) -> str:
    """*dep* as the SBOM shows it
    (:func:`~pitloom.core.requirements.normalize_dependency_specifier`),
    so every route's spelling seeds alike; a string that is not PEP 508
    with only its leading name normalised."""
    dep = normalize_dependency_specifier(dep.strip(), quiet=True)
    match = _DEP_NAME_RE.match(dep)
    if not match:
        return dep
    normalized_name = re.sub(r"[-_.]+", "-", match.group(0)).lower()
    return normalized_name + dep[match.end() :]


def archive_base_name(path: PurePath | str) -> str:
    """The last component of *path*, split at ``/`` and ``\\`` on every OS,
    unchanged otherwise (no case folding): one wheel file name seeds the same
    ids wherever it was read."""
    return re.split(r"[\\/]", str(path))[-1]


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def compute_doc_uuid(
    name: str,
    version: str,
    dependencies: list[str],
    # pylint: disable-next=redefined-outer-name
    merkle_root: str | None = None,
    locked_dependencies: list[str] | None = None,
    locked_dependencies_seed: str | None = None,
    identity_seed: str | None = None,
    unseen_seed: str | None = None,
) -> str:
    """Compute a deterministic UUIDv5 for the SPDX document.

    *identity_seed* is folded in last when given (a wheel or sdist of unknown
    identity: its base file name, from
    :func:`pitloom.core.document.archive_identity`), so two such archives
    with one payload differ. ``None`` leaves the seed unchanged.

    *locked_dependencies* (e.g. ``poetry.lock``-resolved transitive
    dependencies) and *locked_dependencies_seed* (the facts of their lock
    source, from
    :meth:`pitloom.core.project.ProjectMetadata.locked_dependencies_seed`)
    are folded in, after a mark, when either is given, so documents with
    equal direct dependencies but different lock-resolved graphs, or
    different lock sources, get different UUIDs. The gate is "either given",
    not "*locked_dependencies* non-empty": a real lock that resolves to zero
    dependencies still differs, by its source, from no lock. With both
    omitted the seed is that of a document without locked dependencies.

    *unseen_seed*, the part of the package *merkle_root* misses (from
    :meth:`pitloom.core.unseen_payload.UnseenPayload.seed`), is folded in:
    a project one of whose files cannot be read is not the one without it.
    """
    normalized_deps = sorted(_normalize_dep(dep) for dep in dependencies)
    seed = "\x00".join([name, version, "\x00".join(normalized_deps)])
    if locked_dependencies or locked_dependencies_seed:
        # Either argument: a lock with no dependencies still has a source.
        normalized_locked = sorted(
            _normalize_dep(dep) for dep in (locked_dependencies or [])
        )
        # After an empty part, which no dependency is: ["a", "b"] is not
        # ["a"] with "b" locked.
        seed += "\x00".join(["\x00", "locked-dependencies", *normalized_locked])
        if locked_dependencies_seed:
            seed += "\x00" + locked_dependencies_seed
    if merkle_root is not None:
        seed += "\x00" + merkle_root
    if unseen_seed is not None:
        seed += "\x00\x00" + unseen_seed
    if identity_seed is not None:
        seed += "\x00identity-seed\x00" + identity_seed
    return str(uuid5(PITLOOM_NS, seed))


def generate_spdx_id(
    prefix: str,
    doc_name: str = "pitloom",
    doc_uuid: str | None = None,
    *,
    width: int = 0,
) -> str:
    """Generate a unique SPDX ID with UUID following SPDX 3 best practices.

    *prefix* and *doc_name* are raw names: both pass through
    :func:`~pitloom.core.unkept_params.mask_value`, so the id holds no value
    the name it is made of is stated without, and
    :func:`~pitloom.core.iri.iri_segment`, so it is a valid IRI.
    *width*: the number is written with at least that many digits
    (zero-padded), so ids made in order sort in that order.
    """
    current_doc_uuid = doc_uuid or str(uuid4())
    namespace = doc_namespace(doc_name, current_doc_uuid)

    if prefix == "SpdxDocument":
        return namespace

    prefix = iri_segment(mask_value(prefix))

    numbers = _numbers_of(current_doc_uuid)
    reserved = numbers.reserved.get(prefix, ())
    left = numbers.left.get(prefix)
    if left is None:
        left = numbers.left.setdefault(prefix, count(1))
    seq_id = next(left)
    while seq_id in reserved:
        seq_id = next(left)
    return f"{namespace}#{prefix}-{seq_id:0{width}d}"


def reserve_spdx_ids(doc_name: str, doc_uuid: str, spdx_ids: Iterable[str]) -> None:
    """Reserve every number *spdx_ids* already uses in (*doc_name*,
    *doc_uuid*)'s own document namespace, so a later :func:`generate_spdx_id`
    call for the same ``(doc_uuid, prefix)`` skips it instead of re-minting a
    duplicate.

    Intended for a registry auto-harvested from an earlier run of the exact
    same document (same name/version/dependencies -> same deterministic
    *doc_uuid*): the registry looks ids up by content hash/name first (see
    ``pitloom.id_registry.IdRegistry.lookup``), and only a
    lookup *miss* falls back to minting here -- without a reservation, a
    fresh mint doesn't know the registry already claimed a number in this
    same namespace and can hand out a duplicate. Call once per document,
    right after :func:`_clear_doc_counters`, before the first
    ``generate_spdx_id`` call for it. An id in a different namespace (a
    registry entry harvested from an unrelated document) is ignored -- only
    the ``prefix``/``n`` suffix matters, matched with a greedy prefix (e.g.
    ``AIPackage-my-model-3`` -> prefix ``AIPackage-my-model``, n=``3``).
    """
    namespace = doc_namespace(doc_name, doc_uuid)
    pattern = re.compile(rf"^{re.escape(namespace)}#(?P<prefix>.+)-(?P<n>\d+)$")
    reserved = _numbers_of(doc_uuid).reserved
    for spdx_id in spdx_ids:
        match = pattern.match(spdx_id)
        if match:
            number = int(match.group("n"))
            reserved.setdefault(match.group("prefix"), set()).add(number)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def build_relationship(
    from_id: str | None,
    to_ids: list[str],
    rel_type: str,
    doc_name: str,
    doc_uuid: str,
    creation_info: spdx3.CreationInfo,
    rel_class: type[spdx3.Relationship] | None = None,
    id_suffix: str | None = None,
    *,
    id_width: int = 0,
    **kwargs: Any,
) -> spdx3.Relationship | None:
    """Helper to cleanly instantiate SPDX 3 Relationship objects, of
    *rel_class*, else the class *rel_type* is written as
    (:func:`~pitloom.core.relationship_class.relationship_class`); *id_width*
    as :func:`generate_spdx_id`'s *width*."""
    if from_id is None:
        return None

    spdx_id = generate_spdx_id(
        id_suffix or "Relationship",
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        width=id_width,
    )
    return (rel_class or relationship_class(rel_type))(
        spdxId=spdx_id,
        from_=from_id,
        to=to_ids,
        relationshipType=rel_type,
        creationInfo=creation_info,
        **kwargs,
    )
