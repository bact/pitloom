# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The key harvest writes an element under, the keys it cannot pin, and the
elements it never writes (stale, or a Git LFS pointer's twin).

See also: :mod:`pitloom.id_registry._harvest` (its
``_import_sbom_element`` writes the keys this module predicts).
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Iterable, Mapping
from collections.abc import Set as AbstractSet
from typing import Any, NamedTuple

from pitloom.core.spdx_type import compact_type
from pitloom.core.unshown import UNSHOWN, key_shown, shows_token
from pitloom.export.hashes import sha256_of
from pitloom.id_registry._credentials import (
    id_holds_credentials,
    key_holds_credentials,
)
from pitloom.id_registry._types import (
    AI_PACKAGE_TYPE,
    FILE_TYPE,
    PACKAGE_TYPE,
    _element_key,
    model_name_key,
    package_key,
    stated_key,
)
from pitloom.logging_config import loggable
from pitloom.messages import emit
from pitloom.messages.id_registry_ids import NAME_HELD_LINE, REGISTRY_KEY_AMBIGUOUS

__all__ = [
    "GATED_TYPES",
    "DerivedKeys",
    "KeptPairs",
    "RecordedHashes",
    "RecordedKeys",
    "Skipped",
    "TWIN_DEBUG",
    "WrittenKey",
    "_ambiguous_keys",
    "_element_key_of",
    "_stale",
    "_written_key",
    "compact_type_of",
    "harvest_sha256",
    "pointer_twins",
    "say_ambiguous_keys",
    "shown_id",
    "shown_name",
    "unique_file_keys",
]

#: The types a lookup always gates on content: the only ones a run's harvest
#: records a SHA-256 for. Any other type's hash is ignored (a package's
#: Merkle root differs between a project and its wheel, and would flip the
#: entry).
GATED_TYPES = frozenset({AI_PACKAGE_TYPE, FILE_TYPE})

#: ``log.debug()`` format for a :func:`pointer_twins` element left out.
#: Arguments: its key's type and name, its id, the pointer's id.
TWIN_DEBUG = "ID registry: %s %s: element id %s not harvested: same oid as %s"

#: spdxId -> (compact type, raw key) a run's lookups recorded for it
#: (:meth:`~pitloom.id_registry.IdRegistrySession.recorded_keys`).
RecordedKeys = Mapping[str, tuple[str, str]]
#: spdxId -> the SHA-256 a run's harvest records for a file in place of the
#: one its element states: a Git LFS pointer's ``oid``
#: (:meth:`~pitloom.id_registry.IdRegistrySession.recorded_hashes`).
RecordedHashes = Mapping[str, str]
#: (spdxId, written key) pairs of elements harvest never writes (R-keep).
KeptPairs = AbstractSet[tuple[str, tuple[str, str]]]
#: spdxId -> (written key, the id of the element written under it) of each
#: element harvest never writes (:func:`_stale`, :func:`pointer_twins`).
Skipped = dict[str, tuple[tuple[str, str], str]]


class DerivedKeys(dict[str, tuple[str, str]]):
    """spdxId -> (compact type, raw key) derived, not recorded by a run's
    lookup (``id import``'s
    :func:`~pitloom.id_registry.import_keys.import_keys`, a run's
    fragment model): written like a recorded key, but R-keep and the stale
    rule apply as to a name. The ids in :attr:`recorded` are the run's
    recorded keys."""

    def __init__(
        self,
        items: Mapping[str, tuple[str, str]] | None = None,
        *,
        recorded: Iterable[str] = (),
    ) -> None:
        super().__init__(items or {})
        #: The spdxIds whose key a run's lookup recorded.
        self.recorded = frozenset(recorded)


class WrittenKey(NamedTuple):
    """The registry *key* an element is written under, and whether it is
    the run's *recorded* key (else the element's type and name, or a key
    ``id import`` derived)."""

    key: tuple[str, str]
    recorded: bool


def compact_type_of(obj: Any) -> str:
    """The SPDX 3 compact type name of *obj*
    (:func:`~pitloom.core.spdx_type.compact_type`; its class name as
    fallback)."""
    return compact_type(obj) or type(obj).__name__


def _element_key_of(obj: Any) -> tuple[str, str] | None:
    """*obj*'s own key, its type and name, or ``None`` when it has none
    (unnamed, no id, or no SPDX 3 compact type). A ``software_Package``'s
    name is its :func:`~pitloom.id_registry._types.package_key`, with the
    ``software_packageVersion`` it states (a value that is no string states
    none): the key a run's lookup of it records, so a harvest, ``id import``
    and a merged fragment write one key for one release. An ``ai_AIPackage``'s
    is its :func:`~pitloom.id_registry._types.model_name_key`, as a lookup by
    name is. Any but a file's as an SBOM states it
    (:func:`~pitloom.id_registry._types.stated_key`)."""
    name = getattr(obj, "name", None)
    if not name or not getattr(obj, "spdxId", None):
        return None
    type_name = compact_type_of(obj)
    if type_name == "object":
        return None
    if type_name == PACKAGE_TYPE:
        version = getattr(obj, "software_packageVersion", None)
        name = package_key(name, version if isinstance(version, str) else None)
    elif type_name == AI_PACKAGE_TYPE:
        name = model_name_key(name)
    return _element_key(type_name=type_name, name=stated_key(type_name, name))


def _written_key(obj: Any, keys: RecordedKeys | None) -> WrittenKey | None:
    """The key :func:`~pitloom.id_registry._harvest._import_sbom_element`
    writes *obj* under: the key *keys* holds for its spdxId when that is of
    *obj*'s own type and not empty (``recorded`` unless *keys* are
    :class:`DerivedKeys`); else :func:`_element_key_of`. ``None`` when *obj*
    has no key of its own."""
    own = _element_key_of(obj)
    if own is None or not keys:
        return None if own is None else WrittenKey(own, recorded=False)
    recorded = keys.get(str(obj.spdxId))
    if recorded is None or recorded[0] != own[0] or not recorded[1]:
        return WrittenKey(own, recorded=False)
    derived = isinstance(keys, DerivedKeys) and str(obj.spdxId) not in keys.recorded
    return WrittenKey(
        _element_key(type_name=own[0], name=recorded[1]), recorded=not derived
    )


def harvest_sha256(obj: Any, hashes: RecordedHashes | None) -> str | None:
    """The SHA-256 harvest reads for *obj*: a ``software_File``'s entry in
    *hashes* (its run recorded one: a Git LFS pointer's ``oid``), else the
    one *obj* states (:func:`~pitloom.export.hashes.sha256_of`). Every
    harvest reader of an element's hash goes through here, so they agree."""
    if hashes and compact_type_of(obj) == FILE_TYPE:
        recorded = hashes.get(str(getattr(obj, "spdxId", None)))
        if recorded is not None:
            return recorded
    return sha256_of(obj)


def _stale(
    objects: list[Any],
    keys: RecordedKeys | None,
    hashes: RecordedHashes | None = None,
) -> Skipped:
    """Each hashed :data:`GATED_TYPES` element with no recorded key whose
    key an element with a recorded key and another SHA-256 is written
    under: the run's own lookup is the current content, so the other is
    never written and blocks nothing. Hashes are read with *hashes*
    (:func:`harvest_sha256`)."""
    current: dict[tuple[str, str], tuple[str | None, str]] = {}
    unrecorded = []
    for obj in objects:
        written = _written_key(obj, keys)
        if written is None or written.key[0] not in GATED_TYPES:
            continue
        sha = harvest_sha256(obj, hashes)
        if written.recorded:
            current.setdefault(written.key, (sha, str(obj.spdxId)))
        elif sha is not None:
            unrecorded.append((str(obj.spdxId), written.key, sha))
    return {
        spdx_id: (key, current[key][1])
        for spdx_id, key, sha in unrecorded
        if key in current and current[key][0] != sha
    }


def pointer_twins(
    objects: Iterable[Any],
    keys: RecordedKeys | None,
    hashes: RecordedHashes | None,
) -> Skipped:
    """Each ``software_File`` with no recorded key (a merged fragment's)
    whose key a file of *hashes* (a Git LFS pointer, whose run states the
    pointer text's digest) is written under, with the SHA-256 recorded for
    it there (:func:`harvest_sha256`, the ``oid``): one content stated
    twice, as the merge keeps both elements. Never written, it blocks
    nothing, so the run's own element is written. None without *hashes*:
    a file that is no pointer is never a twin."""
    if not hashes:
        return {}
    files = [
        (obj, written)
        for obj in objects
        if compact_type_of(obj) == FILE_TYPE
        and (written := _written_key(obj, keys)) is not None
    ]
    pointers: dict[tuple[tuple[str, str], str | None], str] = {}
    for obj, written in sorted(files, key=lambda f: str(f[0].spdxId)):
        if written.recorded and (spdx_id := str(obj.spdxId)) in hashes:
            pointers.setdefault((written.key, hashes[spdx_id]), spdx_id)
    return {
        str(obj.spdxId): (written.key, holder)
        for obj, written in files
        if not written.recorded
        and (holder := pointers.get((written.key, harvest_sha256(obj, hashes))))
    }


def unique_file_keys(
    objects: Iterable[Any],
    keys: RecordedKeys | None,
    hashes: RecordedHashes | None = None,
) -> dict[str, str]:
    """SHA-256 (:func:`harvest_sha256`, with *hashes*) -> the
    :func:`_written_key` (with *keys*) of the one ``software_File`` of
    *objects* holding it, for each SHA-256 exactly one file holds: the key
    a model of those bytes is written under. A :func:`pointer_twins` file
    is the same file as its pointer, so it does not count."""
    objects = list(objects)
    twins = pointer_twins(objects, keys, hashes)
    files = [
        (sha, _written_key(obj, keys))
        for obj in objects
        if compact_type_of(obj) == FILE_TYPE
        and str(obj.spdxId) not in twins
        and (sha := harvest_sha256(obj, hashes)) is not None
    ]
    counts = Counter(sha for sha, _ in files)
    return {
        sha: key.key[1] for sha, key in files if counts[sha] == 1 and key is not None
    }


def _ambiguous_keys(
    objects: Iterable[Any],
    keys: RecordedKeys | None = None,
    *,
    kept: KeptPairs = frozenset(),
) -> frozenset[tuple[str, str]]:
    """Every key more than one of *objects* would be written under
    (:func:`_written_key`, with *keys*), file paths included. An element
    whose (spdxId, written key) is in *kept* is never written (R-keep), so
    it neither counts nor blocks another.

    One document holding two elements of one type and one written key --
    two bundled binaries of one name and version, two wheel members
    normalised to one path -- cannot be pinned by
    the registry: writing either id would make the next run hand it to
    whichever element claims the key first, which is not the one
    harvested. Two elements of one name but distinct recorded keys are
    not ambiguous.

    A run's auto-harvest
    (:func:`pitloom.assemble._generators_shared._sync_registry`) first
    leaves out the elements that never look the registry up (a non-PEP 508
    dependency string named like the project, a phantom named like the
    project or a dependency), so they neither count nor get written, and
    the one element that looks the name up is written. ``id import`` has
    no such record and passes every element.
    """
    counts: Counter[tuple[str, str]] = Counter()
    for obj in objects:
        found = _written_key(obj, keys)
        if found is not None and (str(obj.spdxId), found.key) not in kept:
            counts[found.key] += 1
    return frozenset(key for key, count in counts.items() if count > 1)


def shown_name(type_name: str, name: str) -> str:
    """The *name* of a key of *type_name* as a ``DEBUG`` line or a list of keys
    shows it: ``repr()``'d, or as the other lines show one that holds a credential
    (:func:`~pitloom.core.unshown.key_shown`)."""
    if key_holds_credentials(type_name, name) or shows_token(name, name):
        name = key_shown(name)
        if name == UNSHOWN:
            return name
    return repr(name)


def shown_id(spdx_id: str) -> str:
    """The element id *spdx_id* as a ``DEBUG`` line shows it: one that holds a
    credential by the rule of :func:`shown_name`."""
    if id_holds_credentials(spdx_id) or shows_token(spdx_id, spdx_id):
        spdx_id = key_shown(spdx_id)
    return loggable(spdx_id)


def say_ambiguous_keys(
    log: logging.Logger,
    outcome: str,
    keys: Iterable[tuple[str, str]],
    *,
    debug: bool = False,
) -> None:
    """The one line on *log* naming the :func:`_ambiguous_keys` *keys* left
    out (``registry-key-ambiguous``): ``ID registry: <outcome> (name held by
    several elements): <type> '<name>', ...``, sorted, each name by
    :func:`shown_name`. ``id import``'s is an ``INFO:``; a run's auto-harvest
    says it at DEBUG (*debug*), with no code."""
    listed = tuple(f"{key[0]} {shown_name(*key)}" for key in sorted(keys))
    if debug:
        text = NAME_HELD_LINE.render({"outcome": outcome, "entities": listed})
        log.debug("%s", text)
    else:
        emit(
            log,
            REGISTRY_KEY_AMBIGUOUS,
            logging.INFO,
            line=NAME_HELD_LINE,
            outcome=outcome,
            entities=listed,
        )
