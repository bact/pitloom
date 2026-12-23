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
from pitloom.id_registry._key_case import model_key_case_variants
from pitloom.id_registry._registry import IdRegistry
from pitloom.id_registry._types import (
    PACKAGE_TYPE,
    _require_names,
    package_key,
    stated_key,
)
from pitloom.id_registry.keys import (
    Alias,
    LookupKey,
    alias_candidates,
    alias_tail,
)
from pitloom.messages import emit
from pitloom.messages.id_registry_ids import (
    ALIAS_HITS_LINE,
    ALIAS_TIE_LINE,
    CLAIM_LINE,
    IDENTITY_UNKNOWN_LINE,
    KEY_CASE_REUSED_HELD_LINE,
    KEY_CASE_REUSED_LINE,
    REGISTRY_CONFLICT,
    REGISTRY_ENTRY_MISSING_KEY_CASE,
    REGISTRY_IDENTITY_MISSING,
    REGISTRY_KEY_AMBIGUOUS,
    REGISTRY_KEY_MOVED,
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


def _info_key_case_reused(key: str, held: str, *, key_held: bool) -> None:
    """Log the one ``INFO:`` (``registry-entry-missing/key-case``) for a
    model looked up as *key* that reuses the id of *held*, its entry in
    another letter case recording its SHA-256; with *key_held*, *key*
    holds an entry too, which does not record it."""
    emit(
        log,
        REGISTRY_ENTRY_MISSING_KEY_CASE,
        logging.INFO,
        line=KEY_CASE_REUSED_HELD_LINE if key_held else KEY_CASE_REUSED_LINE,
        entity=key,
        entities=(held,),
    )


def _held_case_variant(
    registry: IdRegistry, key: str, sha256: str, name: str
) -> str | None:
    """The key *registry* holds the model *name* under that is *key*, its
    :func:`~pitloom.id_registry.model_name_key`, in another letter case and
    records *sha256*
    (:func:`~pitloom.id_registry._key_case.model_key_case_variants`): the
    same model, by its content, whether or not *key* holds an entry of
    other or no content (that one is left as it is). Of several, the one
    spelt as *name* (what a release that did not fold the key looked up);
    ``None`` for none, and for several when none is spelt so (nothing tells
    them apart)."""
    wanted = sha256.lower()
    held = model_key_case_variants(registry, key)
    found = [spelling for spelling, recorded in held.items() if recorded == wanted]
    if len(found) == 1:
        return found[0]
    return name if name in found else None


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
        #: (topic, key) pairs said once in this session (:meth:`first_said`).
        self._said: set[tuple[str, str]] = set()

    @property
    def registry(self) -> IdRegistry | None:
        """The underlying :class:`IdRegistry`, or ``None`` when none applies."""
        return self._registry

    def first_said(self, topic: str, key: str) -> bool:
        """Whether *topic* about *key* is said for the first time in this
        session; it is then marked said, so a caller says it once."""
        said = (topic, key) in self._said
        self._said.add((topic, key))
        return not said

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
            self._keys[claimed] = (PACKAGE_TYPE, stated_key(PACKAGE_TYPE, key))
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
        model_name: str | None = None,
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
        is a miss with one ``INFO:`` per type and key in this session; (4)
        only when all miss, with *sha256* and *model_name* (the name as
        given of a model whose ``lookup.key`` is its
        :func:`~pitloom.id_registry.model_name_key`; a key built any other
        way, a path as read included, gives none): the held key that is it
        in another letter case and records *sha256*
        (:func:`_held_case_variant`), with one ``INFO:`` when claimed; (5)
        a hit is claimed (see :meth:`_claim`); (6) a claimed id records
        ``lookup.key`` (:meth:`LookupKey.written`), or the held key it
        matched under ``LAYOUT`` and in (4), so a harvest rewrites that entry
        and adds none (see :meth:`recorded_keys`). With *sha256*, only an
        entry recording that hash is a hit, or in (1) and (2) one recording none with
        *pin_without_hash* (see :meth:`IdRegistry.lookup`); without it, no
        alias or other letter case is tried, and with *miss_hashed* an entry
        recording a hash misses. A claimed alias hit is counted
        (:meth:`info_layout_alias_hits`). *on_miss* is called on a miss,
        never on a rejected claim. Returns ``None`` without calling
        *on_miss* or recording when no registry is loaded.
        """
        registry = self._registry
        if registry is None:
            return None
        recorded = lookup.written(type_name)
        spdx_id = registry.lookup(
            type_name,
            _spellings((lookup.key,)),
            sha256=sha256,
            pin_without_hash=pin_without_hash,
            miss_hashed=miss_hashed,
            path=lookup.path,
        )
        aliased, cased = False, None
        if spdx_id is None and sha256 is not None:
            held = self._held_alias(registry, type_name, lookup, sha256)
            aliased = held is not None
            if held is None and model_name is not None:
                held = cased = _held_case_variant(
                    registry, lookup.key, sha256, model_name
                )
            if held is not None:
                spdx_id = registry.lookup(
                    type_name, (held,), sha256=sha256, path=cased is None
                )
                if cased is not None or lookup.alias is Alias.LAYOUT:
                    recorded = held
        if spdx_id is None:
            if on_miss is not None:
                on_miss()
            return None
        claimed = self._claim(claimant, spdx_id)
        if claimed is not None:
            self._keys[claimed] = (type_name, recorded)
            self._alias_hits += aliased
            if cased is not None:
                key_held = (
                    registry.get(type_name, lookup.key, path=lookup.path) is not None
                )
                _info_key_case_reused(lookup.key, cased, key_held=key_held)
        return claimed

    def _held_alias(
        self, registry: IdRegistry, type_name: str, lookup: LookupKey, sha256: str
    ) -> str | None:
        """The one :func:`_held_aliases` key of *lookup*; ``None`` for a
        lookup with no alias, for none, and for more than one, with one
        ``INFO:`` per type and key in this session."""
        if lookup.alias is Alias.NONE:
            return None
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
        self, claimant: str, type_name: str, lookup: LookupKey, *, sha256: str
    ) -> str | None:
        """Register *lookup*'s key under *type_name* with *sha256*
        (:meth:`~pitloom.id_registry.IdRegistry.register`) and claim the id
        for *claimant*, as a hit would be (see :meth:`_claim`): a later
        lookup hitting it in this session mints its own id.

        Raises:
            pitloom.core.internal_error.InternalError: no registry is
                loaded in this session.
        """
        if self._registry is None:
            raise InternalError("no ID registry loaded in this session")
        spdx_id = self._registry.register(
            type_name, lookup.key, sha256=sha256, path=lookup.path
        )
        return self._claim(claimant, spdx_id)

    def claimed_ids(self) -> list[str]:
        """Return every id claimed so far in this session, in claim order."""
        return list(self._claimed)
