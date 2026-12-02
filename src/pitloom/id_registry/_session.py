# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``IdRegistrySession``: one document's registry lookups, first-claimant-wins.

See also: :mod:`pitloom.id_registry._registry` for ``IdRegistry`` itself.
"""

from __future__ import annotations

import logging
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from types import MappingProxyType

from pitloom.core.bool_arguments import checked_bools
from pitloom.core.internal_error import InternalError
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.id_registry._registry import IdRegistry
from pitloom.id_registry._types import (
    AI_PACKAGE_TYPE,
    PACKAGE_TYPE,
    _require_names,
    package_key,
)
from pitloom.id_registry.keys import (
    Alias,
    LookupKey,
    alias_candidates,
    alias_tail,
    held_model_spelling,
)
from pitloom.messages import emit
from pitloom.messages.id_registry_ids import (
    ALIAS_HITS_LINE,
    ALIAS_TIE_LINE,
    CLAIM_LINE,
    IDENTITY_UNKNOWN_LINE,
    REGISTRY_CONFLICT,
    REGISTRY_IDENTITY_MISSING,
    REGISTRY_KEY_AMBIGUOUS,
    REGISTRY_KEY_MOVED,
    info_model_key_case,
)

log = logging.getLogger("pitloom.id_registry")

__all__ = ["IdRegistrySession", "info_identity_unknown", "warn_claim_collision"]


def info_identity_unknown() -> None:
    """Log the one ``INFO:`` (``registry-identity-missing``) for a package
    whose identity is unknown: it is neither looked up in nor recorded into
    the declared registry."""
    emit(log, REGISTRY_IDENTITY_MISSING, logging.INFO, line=IDENTITY_UNKNOWN_LINE)


def warn_claim_collision(spdx_id: str, first: str, second: str) -> None:
    """Log the one ``WARNING:`` (``registry-conflict``) for *spdx_id* wanted
    by *second* after *first* already took it; *second* mints its own id.
    The fields escape each value: a claimant names a path, or a package and
    its version, as read."""
    emit(
        log,
        REGISTRY_CONFLICT,
        logging.WARNING,
        line=CLAIM_LINE,
        spdx_id=spdx_id,
        entity=first,
        claimant=second,
    )


def _info_alias_tie(key: str, held: Sequence[str]) -> None:
    """Log the one ``INFO:`` (``registry-key-ambiguous``) for *key* matching
    more than one *held* layout alias with its content: none is reused."""
    emit(
        log,
        REGISTRY_KEY_AMBIGUOUS,
        logging.INFO,
        line=ALIAS_TIE_LINE,
        entity=key,
        entities=tuple(held),
    )


def _spellings(names: Sequence[str]) -> list[str]:
    """Each of *names* as given, then display-escaped when that differs: a
    registry imported from an SBOM holds a name as the SBOM shows it."""
    spellings: list[str] = []
    for name in names:
        shown = escape_display_controls(name)
        spellings.extend((name, shown) if shown != name else (name,))
    return spellings


def _aliased(lookup: LookupKey, key: str, held: str) -> bool:
    """Whether *held* is a layout alias of *key* (a spelling of *lookup*'s)
    in ``lookup.alias``'s direction, below ``lookup.base``: ``CANONICAL``,
    *held* is *key*'s :func:`~pitloom.id_registry.keys.alias_tail`;
    ``LAYOUT``, the reverse."""
    if lookup.alias is Alias.CANONICAL:
        return alias_tail(key, lookup.base) == held
    return alias_tail(held, lookup.base) == key


def _held_aliases(
    registry: IdRegistry, type_name: str, lookup: LookupKey, sha256: str
) -> list[str]:
    """The held keys of *type_name* recording *sha256* that are
    :func:`_aliased` to either spelling of *lookup*'s key, sorted."""
    held: set[str] = set()
    for spelling in _spellings((lookup.key,)):
        key = unicodedata.normalize("NFC", spelling)
        held.update(
            name
            for name in alias_candidates(
                registry, type_name, key, sha256, base=lookup.base
            )
            if _aliased(lookup, key, name)
        )
    return sorted(held)


def _case_variant_hit(
    registry: IdRegistry,
    key: str,
    *,
    sha256: str | None,
    pin_without_hash: bool,
    miss_hashed: bool,
) -> str | None:
    """The id of the model keyed by name as *key* held in another letter
    case (:func:`~pitloom.id_registry.keys.held_model_spelling`), gated as
    :meth:`IdRegistry.lookup` gates; on a hit, one ``INFO:``
    (``registry-key-moved``) naming both keys."""
    held = held_model_spelling(registry, key)
    if held is None:
        return None
    spdx_id = registry.lookup(
        AI_PACKAGE_TYPE,
        (held,),
        sha256=sha256,
        pin_without_hash=pin_without_hash,
        miss_hashed=miss_hashed,
    )
    if spdx_id is not None:
        info_model_key_case(log, key, held)
    return spdx_id


class IdRegistrySession:
    """One document's registry lookups, first-claimant-wins.

    Every element that would otherwise call ``registry.lookup`` directly,
    across an entire document build (files, directories, AI models, the
    project's own, dependency and phantom packages, deployed packages,
    loom fragments), instead goes through one shared session so a
    registry hit reused by two different elements is claimed by only the
    first -- see :meth:`lookup_key`, :meth:`lookup_package` and
    :meth:`lookup_id`.
    """

    def __init__(self, registry: IdRegistry | None) -> None:
        self._registry = registry
        #: spdxId -> the claimant key that first claimed it.
        self._claimed: dict[str, str] = {}
        #: spdxId -> (type name, raw key) it is harvested under.
        self._keys: dict[str, tuple[str, str]] = {}
        #: spdxId -> the SHA-256 harvest records for it, when not the one
        #: its element states (a Git LFS pointer's ``oid``).
        self._hashes: dict[str, str] = {}
        #: (type name, key) whose layout-alias tie was logged.
        self._ties: set[tuple[str, str]] = set()
        #: Claimed hits found through a layout alias.
        self._alias_hits = 0

    @property
    def registry(self) -> IdRegistry | None:
        """The underlying :class:`IdRegistry`, or ``None`` when none applies."""
        return self._registry

    def _claim(self, claimant: str, spdx_id: str) -> str | None:
        """Return *spdx_id* if nothing has claimed it yet in this session,
        recording the claim; otherwise log one collision ``WARNING:`` and
        return ``None`` (treated as a lookup miss by the caller, so it
        mints its own id instead).

        Two elements hitting one registry id happens when a stale entry
        outlives the element it named; reusing it for both would emit a
        duplicate spdxId. Only the first claimant (in the caller's
        iteration order, which must be deterministic) reuses it; each
        later one mints afresh.
        """
        first_claimant = self._claimed.get(spdx_id)
        if first_claimant is not None:
            warn_claim_collision(spdx_id, first_claimant, claimant)
            return None
        self._claimed[spdx_id] = claimant
        return spdx_id

    def lookup_id(
        self,
        claimant: str,
        type_name: str,
        names: Sequence[str],
        *,
        sha256: str | None = None,
        on_miss: Callable[[], None] | None = None,
    ) -> str | None:
        """Look up the id registered under *type_name* for the first of
        *names* that hits, claim it, and return it -- or ``None``.

        *names* (a package's or a directory's name) are tried in order,
        each as given, then display-escaped
        (:func:`~pitloom.core.untrusted_text.escape_display_controls`): a
        registry imported from an SBOM holds a name as the SBOM shows it,
        escaped. With *sha256*, only an entry recording that hash is a hit
        (see :meth:`~pitloom.id_registry.IdRegistry.lookup`). *on_miss* is
        called only when every name is a raw miss -- never when a hit
        exists but this session's claim is rejected (see :meth:`_claim`).
        Returns ``None`` immediately, without calling *on_miss*, when no
        registry is loaded in this session.
        """
        _require_names(names)
        if self._registry is None:
            return None
        spdx_id = self._registry.lookup(type_name, _spellings(names), sha256=sha256)
        if spdx_id is not None:
            return self._claim(claimant, spdx_id)
        if on_miss is not None:
            on_miss()
        return None

    def lookup_package(
        self, claimant: str, name: str, version: str | None
    ) -> str | None:
        """Look up the id registered for the package *name* at *version*,
        claim it, record its key for harvest, and return it -- or ``None``.

        The key is :func:`~pitloom.id_registry._types.package_key`: with
        the version a package states, else bare, and a bare key never hits
        a versioned entry or the reverse. It is tried as built, then built
        from the display-escaped name and version (a registry imported from
        an SBOM holds them as the SBOM shows them); a claimed hit records
        the key as built (see :meth:`recorded_keys`), the key a harvest of
        the element derives from its name and version. Ungated, as every
        package lookup."""
        if self._registry is None:
            return None
        key = package_key(name, version)
        shown = package_key(
            escape_display_controls(name),
            None if version is None else escape_display_controls(version),
        )
        spdx_id = self._registry.lookup(PACKAGE_TYPE, list(dict.fromkeys((key, shown))))
        if spdx_id is None:
            return None
        claimed = self._claim(claimant, spdx_id)
        if claimed is not None:
            self._keys[claimed] = (PACKAGE_TYPE, key)
        return claimed

    @checked_bools
    # pylint: disable-next=too-many-arguments
    def lookup_key(
        self,
        claimant: str,
        type_name: str,
        lookup: LookupKey,
        *,
        sha256: str | None = None,
        pin_without_hash: bool = False,
        miss_hashed: bool = False,
        on_miss: Callable[[], None] | None = None,
    ) -> str | None:
        """Look up the id registered under *type_name* for *lookup*, claim
        it, record the key it is harvested under, and return it -- or
        ``None``.

        In order: (1) ``lookup.key`` as given; (2) display-escaped
        (:func:`~pitloom.core.untrusted_text.escape_display_controls`), as
        :meth:`lookup_id` does; (3) only when both miss, ``lookup.alias`` is
        not ``NONE`` and *sha256* is given: the one held layout alias in
        ``lookup.alias``'s direction (either spelling, below
        ``lookup.base``) recording *sha256*
        (:func:`~pitloom.id_registry.keys.alias_candidates`); more than one
        is a miss with one ``INFO:`` per type and key in this session;
        (3b) a model keyed by name (``ai_AIPackage``, not ``lookup.path``):
        the entry held in another letter case (:func:`_case_variant_hit`);
        (4)
        a hit is claimed (see :meth:`_claim`); (5) a claimed id records
        ``lookup.key`` (raw), or under ``LAYOUT`` the held key it matched
        (see :meth:`recorded_keys`). With *sha256*, only an entry recording
        that hash is a hit, or in (1) and (2) one recording none with
        *pin_without_hash* (see :meth:`IdRegistry.lookup`); without it, no
        alias is tried, and with *miss_hashed* an entry recording a hash
        misses. A claimed alias hit is counted
        (:meth:`info_layout_alias_hits`). *on_miss* is called on a miss,
        never on a rejected claim. Returns ``None`` without calling
        *on_miss* or recording when no registry is loaded.
        """
        registry = self._registry
        if registry is None:
            return None
        key = lookup.key
        spdx_id = registry.lookup(
            type_name,
            _spellings((key,)),
            sha256=sha256,
            pin_without_hash=pin_without_hash,
            miss_hashed=miss_hashed,
        )
        aliased = False
        if spdx_id is None and lookup.alias is not Alias.NONE and sha256 is not None:
            held = self._held_alias(registry, type_name, lookup, sha256)
            if held is not None:
                spdx_id = registry.lookup(type_name, (held,), sha256=sha256)
                key = held if lookup.alias is Alias.LAYOUT else key
                aliased = True
        if spdx_id is None and type_name == AI_PACKAGE_TYPE and not lookup.path:
            spdx_id = _case_variant_hit(
                registry,
                key,
                sha256=sha256,
                pin_without_hash=pin_without_hash,
                miss_hashed=miss_hashed,
            )
        if spdx_id is None:
            if on_miss is not None:
                on_miss()
            return None
        claimed = self._claim(claimant, spdx_id)
        if claimed is not None:
            self._keys[claimed] = (type_name, key)
            self._alias_hits += aliased
        return claimed

    def _held_alias(
        self, registry: IdRegistry, type_name: str, lookup: LookupKey, sha256: str
    ) -> str | None:
        """The one :func:`_held_aliases` key of *lookup*; ``None`` for none,
        and for more than one, with one ``INFO:`` per type and key in this
        session."""
        found = _held_aliases(registry, type_name, lookup, sha256)
        if len(found) <= 1:
            return found[0] if found else None
        tie = (type_name, lookup.key)
        if tie not in self._ties:
            self._ties.add(tie)
            _info_alias_tie(lookup.key, found)
        return None

    def info_layout_alias_hits(self) -> None:
        """Log the one ``INFO:`` (``registry-key-moved``) counting this
        session's claimed hits found through a layout alias, if any."""
        if self._alias_hits:
            emit(
                log,
                REGISTRY_KEY_MOVED,
                logging.INFO,
                line=ALIAS_HITS_LINE,
                number=self._alias_hits,
            )

    def record_key(
        self, spdx_id: str, type_name: str, key: str, *, sha256: str | None = None
    ) -> None:
        """Record the raw (never display-escaped) *key* under *type_name*
        that *spdx_id*, minted after a miss, is harvested under. A key
        recorded by a hit (:meth:`lookup_key`) wins. *sha256*, when given,
        is the SHA-256 harvest records for *spdx_id* instead of the one its
        element states (see :meth:`recorded_hashes`). No-op when no
        registry is loaded."""
        if self._registry is not None:
            self._keys.setdefault(spdx_id, (type_name, key))
            if sha256 is not None:
                self._hashes[spdx_id] = sha256

    def recorded_keys(self) -> Mapping[str, tuple[str, str]]:
        """A read-only view of spdxId -> (type name, raw key) recorded by
        :meth:`lookup_key` and :meth:`record_key`; an id with no recorded
        key is absent."""
        return MappingProxyType(self._keys)

    def recorded_hashes(self) -> Mapping[str, str]:
        """A read-only view of spdxId -> the SHA-256 harvest records for it
        in place of the one its element states, given to :meth:`record_key`
        (a Git LFS pointer's ``oid``, whatever digest the SBOM states); an
        id with none is absent."""
        return MappingProxyType(self._hashes)

    def register_id(
        self, claimant: str, type_name: str, name: str, *, sha256: str
    ) -> str | None:
        """Register *name* under *type_name* with *sha256*
        (:meth:`~pitloom.id_registry.IdRegistry.register`) and claim the id
        for *claimant*, as a hit would be (see :meth:`_claim`): a later
        lookup hitting it in this session mints its own id.

        Raises:
            pitloom.core.internal_error.InternalError: no registry is
                loaded in this session.
        """
        if self._registry is None:
            raise InternalError("no ID registry loaded in this session")
        spdx_id = self._registry.register(type_name, name, sha256=sha256)
        return self._claim(claimant, spdx_id)

    def claimed_ids(self) -> list[str]:
        """Return every id claimed so far in this session, in claim order."""
        return list(self._claimed)
