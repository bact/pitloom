# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which lock/pin source gave a project's locked dependencies, as typed
facts, the claim made from them (:func:`lock_claim`), the outcomes of its
entries Pitloom does not support (:func:`lock_outcomes`), the conflict
records of its packages pinned at several versions (:func:`lock_conflicts`,
held, not written) and the two texts:
the provenance entry (:func:`lock_provenance`, the claim form) and the
seed text of the document id.

The claim is the project's own statement of the versions it uses:
``originator``, ``declared``, read, no technique; the source's kind is
``lock-file``, or ``pin-file`` for ``requirements.txt``; ``Note:
supersedes <file>`` when it replaced a lower-priority source.

See also: :mod:`pitloom.extract.lock.cascade` (which source wins),
:func:`pitloom.core.models.compute_doc_uuid` (what the seed text feeds).
"""

from __future__ import annotations

from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.locked_conflict import SeveralVersions, several_versions_conflicts

__all__ = [
    "LockOrigin",
    "lock_claim",
    "lock_conflicts",
    "lock_outcomes",
    "lock_provenance",
    "lock_seed_facts",
    "lock_seed_text",
]

#: The source kind of each ``Method`` word a lock source is read with.
_KIND_BY_METHOD: Final[dict[str, cm.SourceKind]] = {
    "resolved_lockfile": cm.KIND_LOCK_FILE,
    "pinned_requirements": cm.KIND_PIN_FILE,
}


class LockOrigin(NamedTuple):
    """The lock/pin source of a project's locked dependencies.

    Attributes:
        source: The source's name in the lock cascade (``"uv.lock"``).
        method: How it was read (``"resolved_lockfile"``,
            ``"pinned_requirements"``).
        supersedes: The lower-priority source whose result this one
            replaced, ``None`` when there was none.
        unsupported: The packages of its entries Pitloom does not support (a
            directory, path or VCS source, a version per marker), sorted,
            each once; empty when every entry was used.
        several_versions: Its packages pinned at several releases (no pin
            kept), sorted by PEP 503 name, each once; empty for none.
    """

    source: str
    method: str
    supersedes: str | None = None
    unsupported: tuple[str, ...] = ()
    several_versions: tuple[SeveralVersions, ...] = ()


def _lock_source(origin: LockOrigin) -> cm.SourceRef:
    """*origin*'s source: its file, of the kind its method reads.

    Raises:
        pitloom.core.internal_error.InternalError: *origin*'s method is no
            lock source's (a constant of the cascade).
    """
    kind = _KIND_BY_METHOD.get(origin.method)
    if kind is None:
        raise InternalError(f"a lock source read by no known method: {origin.method}")
    return cm.SourceRef(label=origin.source, kind=kind)


def lock_claim(origin: LockOrigin) -> cm.Claim:
    """The claim that *origin*'s source states ``locked_dependencies``,
    with ``Note: supersedes <file>`` when it replaced one.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`_lock_source`.
    """
    return cm.Claim(
        field="locked_dependencies",
        source=_lock_source(origin),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        note=None if origin.supersedes is None else f"supersedes {origin.supersedes}",
    )


def lock_provenance(origin: LockOrigin) -> ClaimEntry:
    """The ``provenance["locked_dependencies"]`` entry of *origin*:
    :func:`lock_claim` in the claim form.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`lock_claim`.
    """
    return claims_entry(lock_claim(origin))


def lock_outcomes(origin: LockOrigin) -> tuple[cm.SourceOutcome, ...]:
    """The outcome of *origin*'s source for each entry Pitloom does not
    support: ``partial``, reason ``entry-unsupported``, the package in
    ``Note``; none when every entry was used.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`_lock_source`.
    """
    source = _lock_source(origin)
    return tuple(
        cm.SourceOutcome(
            source=source,
            outcome=cm.OUTCOME_PARTIAL,
            reason=cm.REASON_ENTRY_UNSUPPORTED,
            note=package,
        )
        for package in origin.unsupported
    )


def lock_conflicts(origin: LockOrigin) -> tuple[cm.ConflictRecord, ...]:
    """The conflict record of each package *origin*'s source pins at
    several versions, on the field ``locked_dependency``
    (:func:`~pitloom.core.locked_conflict.several_versions_conflicts`, from
    :func:`lock_claim`); held, not written.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`lock_claim`.
    """
    if not origin.several_versions:
        return ()
    return several_versions_conflicts(lock_claim(origin), origin.several_versions)


def lock_seed_facts(origin: LockOrigin) -> str:
    """What *origin* is to add to the seed of the document id in place of
    :func:`lock_seed_text`: the kind and the label of its source, and no
    other. What it replaced, and the entries it could not use, are not in
    it: the locked dependencies are in the seed beside it.

    Not used yet: the ids of every document with a lock change with it.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`_lock_source`.
    """
    source = _lock_source(origin)
    return "\x00".join(("lock-source", str(source.kind), source.label))


def lock_seed_text(origin: LockOrigin) -> str:
    """The text *origin* adds to the seed of the document id.

    Frozen: an id input, so a change here changes every SPDX id of a
    document with a lock. It is written out here and shares nothing with
    :func:`lock_provenance`, whose labels may be reworded freely.

    Target (taxonomy code stage): this function is the only lock input of
    the seed; today a ``ProjectMetadata`` without a ``LockOrigin``, or
    whose provenance string a caller changed since, seeds from that
    string, and from nothing once the caller removed it (see
    :meth:`pitloom.core.project.ProjectMetadata.locked_dependencies_seed`).
    """
    text = f"Source: {origin.source} | Method: {origin.method}"
    if origin.supersedes is not None:
        text += f" | Note: supersedes {origin.supersedes}"
    return text
