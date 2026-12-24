# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency package's SHA-256: which lock hash is its own, and the
``verified_using`` entry of the hash written, which names the file entry of
the lock or of the index's answer it was read from (ruled 2026-12-09).

See also: :mod:`pitloom.assemble.spdx3._dep_claims` (the other entries),
:mod:`pitloom.extract.lock` (the readers of a lock's hashes).
"""

from __future__ import annotations

import dataclasses

from packaging.utils import canonicalize_name
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._dep_claims import is_lock_listing
from pitloom.assemble.spdx3._dep_version_record import claim_source, entry_claims_of
from pitloom.core import claim as cm
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.field_origin import json_pointer
from pitloom.core.invalid_claim import caller_entry
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.locked_hash import HashCandidate, LockedHash
from pitloom.export.spdx3_json import sha256_hash
from pitloom.extract.lock.common import is_same_version
from pitloom.extract.remote.pypi_url import PYPI_JSON_API

__all__ = [
    "index_hash_entry",
    "locked_hash_entry",
    "trusted_lock_hash",
    "write_hash",
]


def trusted_lock_hash(
    package: str,
    version: str,
    hashes: dict[str, LockedHash],
    versions: dict[str, str] | None,
) -> LockedHash | None:
    """The hash of *hashes* that is of *package*'s *version*, or ``None``.

    *versions* is ``None`` for the packages only the lock names: their
    version is the lock's by construction. For a declared one it holds the
    locked versions, and a name absent from it is not lock-resolved, or was
    left out as a genuine conflict; one whose version is not *version* (an
    exact pin stands over the lock) has a hash of another artefact."""
    name = canonicalize_name(package)
    if versions is not None:
        locked_version = versions.get(name)
        if locked_version is None or not is_same_version(version, locked_version):
            return None
    return hashes.get(name)


def write_hash(
    dep_package: spdx3.software_Package,
    digest: str,
    entry: str | None,
    entries: dict[str, str] | None,
) -> None:
    """Write *digest* as *dep_package*'s SHA-256, and *entry* (``None``:
    nothing says where it came from) as its entry in *entries*."""
    dep_package.verifiedUsing = [sha256_hash(digest)]
    if entries is not None and entry is not None:
        entries[VERIFIED_USING_FIELD] = entry


def locked_hash_entry(lock_entry: str, package: str, locked: LockedHash) -> str | None:
    """The ``verified_using`` entry of *package*'s hash *locked*, from the
    lock whose entry is *lock_entry*: the claim of the lock at the digest's
    place, ``other-party`` (the lock's record of an artefact another party
    published), ``declared``; ``None`` for an entry with no claims (a
    library caller's of today's form)."""
    if not is_lock_listing(lock_entry):
        return None
    return caller_entry(
        *(
            cm.Claim(
                field=VERIFIED_USING_FIELD,
                source=dataclasses.replace(
                    claim_source(claim), location=locked.location
                ),
                package=package,
                asserter=cm.OTHER_PARTY,
                basis=cm.DECLARED,
            )
            for claim in entry_claims_of(lock_entry) or ()
        ),
        of="locked_dependencies",
    )


def index_hash_entry(package: str, found: HashCandidate) -> str:
    """The ``verified_using`` entry of *package*'s hash *found* in the PyPI
    JSON API's answer: ``other-party``, ``detected`` (the index computed it
    from the file it holds)."""
    return claims_entry(
        cm.Claim(
            field=VERIFIED_USING_FIELD,
            source=cm.SourceRef(
                label=PYPI_JSON_API,
                kind=cm.KIND_REGISTRY,
                location="#" + json_pointer(*found.where),
            ),
            package=package,
            asserter=cm.OTHER_PARTY,
            basis=cm.DETECTED,
        )
    )
