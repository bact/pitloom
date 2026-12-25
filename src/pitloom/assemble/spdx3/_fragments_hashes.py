# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Digest comparison for SPDX 3 fragment unification.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the merge) and
:mod:`pitloom.assemble.spdx3._fragments_ids` (the rename a conflict causes).
"""

from __future__ import annotations

import logging

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.export.hashes import sha256_of
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.messages.fragment_merges import (
    warn_hash_conflict,
)

log = logging.getLogger(__name__)


def _hash_values(obj: spdx3.SHACLObject) -> dict[str, set[str]]:
    """*obj*'s ``verifiedUsing`` digests: algorithm -> lowercase values."""
    found: dict[str, set[str]] = {}
    for h in getattr(obj, "verifiedUsing", None) or []:
        value = getattr(h, "hashValue", None)
        algorithm = getattr(h, "algorithm", None)
        if value and algorithm:
            name = str(algorithm).rpartition("/")[2]
            found.setdefault(name, set()).add(str(value).lower())
    return found


def hash_conflict(a: spdx3.SHACLObject, b: spdx3.SHACLObject) -> str | None:
    """The first algorithm (by name) for which *a* and *b* both carry
    digests and share none, else ``None``: the same id and algorithm with
    different content is two artefacts. Case and other algorithms do not
    conflict; an element with no digest never does."""
    ours, theirs = _hash_values(a), _hash_values(b)
    for algorithm in sorted(ours.keys() & theirs.keys()):
        if ours[algorithm].isdisjoint(theirs[algorithm]):
            return algorithm
    return None


class NamedDigests:
    """The SHA-256 digests of the elements of a document, by type and name."""

    def __init__(self) -> None:
        #: The two smallest: the smallest that is not a given one is in them.
        self._held: dict[tuple[type, str], list[str]] = {}

    def note(self, obj: spdx3.Element, digest: str) -> None:
        """Add *digest*, the one of *obj*, an element of the document."""
        if obj.name:
            held = self._held.setdefault((type(obj), str(obj.name)), [])
            held[:] = sorted({*held, digest})[:2]

    def warn_if_other(self, obj: spdx3.Element) -> None:
        """Log a warning when an element noted shares the type and ``name`` of
        *obj*, not its SHA-256: of several, the smallest digest is named, as
        the elements of a document have no order."""
        digest = sha256_of(obj)
        held = self._held.get((type(obj), str(obj.name or "")), ())
        other = next((one for one in held if one != digest), None)
        if digest is None or other is None:
            return
        warn_hash_conflict(
            log,
            spdx_id=require_spdx_id(obj),
            element_type=type(obj).__name__,
            name=str(obj.name),
            digest=digest,
            other_digest=other,
        )
