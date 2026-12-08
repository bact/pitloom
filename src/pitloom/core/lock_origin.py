# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which lock/pin source gave a project's locked dependencies, as typed
facts, the claim made from them (:func:`lock_claim`) and the two texts:
the provenance string (:func:`lock_provenance`, the claim written in
today's form) and the seed text of the document id.

The claim is the project's own statement of the versions it uses:
``originator``, ``declared``, read, no technique; the source's kind is
``lock-file``, or ``pin-file`` for ``requirements.txt``. The ``Method``
word and ``Note: supersedes <file>`` are today's text, printed from the
:class:`~pitloom.core.legacy_entry.LegacyForm`.

See also: :mod:`pitloom.extract.lock.cascade` (which source wins),
:func:`pitloom.core.models.compute_doc_uuid` (what the seed text feeds).
"""

from __future__ import annotations

from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import LegacyForm, legacy_claim_entry

__all__ = ["LockOrigin", "lock_claim", "lock_provenance", "lock_seed_text"]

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
    """

    source: str
    method: str
    supersedes: str | None = None


def lock_claim(origin: LockOrigin) -> cm.Claim:
    """The claim that *origin*'s source states ``locked_dependencies``.

    Raises:
        pitloom.core.internal_error.InternalError: *origin*'s method is no
            lock source's (a constant of the cascade).
    """
    kind = _KIND_BY_METHOD.get(origin.method)
    if kind is None:
        raise InternalError(f"a lock source read by no known method: {origin.method}")
    return cm.Claim(
        field="locked_dependencies",
        source=cm.SourceRef(label=origin.source, kind=kind),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


def lock_provenance(origin: LockOrigin) -> str:
    """The ``provenance["locked_dependencies"]`` string of *origin*:
    :func:`lock_claim` as today's entry, ``Source: <file> | Method:
    <method>``, then ``Note: supersedes <file>`` when it replaced one.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`lock_claim`.
    """
    note = None if origin.supersedes is None else f"supersedes {origin.supersedes}"
    return legacy_claim_entry(lock_claim(origin), LegacyForm(origin.method, note=note))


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
