# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance entries of a package of a project's dependency list, in
the claim form.

``dependency`` (the singular of the reader's ``dependencies``): how the
package came to be listed (ruled 2026-12-09:
the claim of an edge sits on the dependency package). A declared package
copies the main package's claim of its declared list as it is; a package
only a lock or pin file lists has that file's claim, its record named by
``Package``.

``version``: the claim of the source that gave the version. An exact pin
of the requirement is ``parsed`` out of the declared list's claim; a lock
gives its record's ``version``, read (a pin file has no key to name).
``Rule: explicit-pin`` when that version stood over a candidate, which the
conflict record names (ruled 2026-12-09: only where two candidates were in
hand); ``Agrees`` names the lock where it gave the version of a pin that
stood over a range. A version read from the environment
Pitloom runs in (``importlib.metadata``) is ``sbom-tool``, ``measured``,
``derived``, ``environment-inspection`` (ruled 2026-12-09); no source, no
entry.

No entry for the requirement text: no element holds it (ruled 2026-12-08:
an entry is about a value the SBOM holds). An entry of today's form, set
by a library caller (no claims), is copied as given; a declared package's
version from a lock of that form names the caller, and a package only such a
lock lists has no ``version`` entry.

See also: :func:`pitloom.assemble.spdx3.deps.add_dependencies` (the
writer), :mod:`pitloom.assemble.spdx3._dep_version_record` (the ``version``
entry), :mod:`pitloom.assemble.spdx3._dep_groups` (where a version came
from).
"""

from __future__ import annotations

import dataclasses
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._dep_groups import DependencyGroup
from pitloom.assemble.spdx3._dep_version_record import (
    VERSION_FIELD,
    claim_source,
    entry_claims_of,
    lock_version_entry,
    version_entry,
)
from pitloom.assemble.spdx3.deps_installed import VERSION_FROM_PIN
from pitloom.core import claim as cm
from pitloom.core.dependency_claims import DEPENDENCY
from pitloom.core.invalid_claim import caller_entry
from pitloom.core.lock_origin import LOCKED_DEPENDENCIES
from pitloom.core.stand_in_values import UNKNOWN_VERSION

__all__ = [
    "DEPENDENCY",
    "dependency_entries",
    "is_lock_listing",
    "lock_listing",
    "set_package_version",
]

#: The source kinds of a list a lock or pin file gives.
_LOCK_KINDS: Final = frozenset({cm.KIND_LOCK_FILE, cm.KIND_PIN_FILE})


def is_lock_listing(entry: str) -> bool:
    """Whether *entry*, the entry of a dependency list, is a lock or pin
    file's: every claim it keeps is of such a source."""
    claims = entry_claims_of(entry)
    if not claims:
        return False
    for claim in claims:
        if claim_source(claim).kind not in _LOCK_KINDS:
            return False
    return True


def _is_locked_list(entry: str) -> bool:
    """Whether *entry* is the entry of a list of locked packages: a lock or
    pin file's (:func:`is_lock_listing`), or that of a library caller that
    gave the list
    (:func:`~pitloom.assemble.spdx3.deps_installed.caller_list_entry`)."""
    claims = entry_claims_of(entry) or ()
    return is_lock_listing(entry) or LOCKED_DEPENDENCIES in {c.field for c in claims}


def lock_listing(listing: str, lock_entry: str) -> str:
    """The entry of the lock the packages of *listing* are locked by:
    *listing* itself when it is a lock's, else *lock_entry*."""
    return listing if is_lock_listing(listing) else lock_entry


def _edge(listing: str, group: DependencyGroup) -> str:
    """The ``dependency`` entry of *group*'s package, listed by *listing*: a
    lock or pin file's claim, or a locked list's, with ``Package: <name>``;
    of a list read from two files, the claims of the files that state the
    package (:func:`_stating`); any other entry as it is."""
    claims = entry_claims_of(listing)
    if claims is None:
        return listing
    if not _is_locked_list(listing):
        stating = _stating(group)
        return caller_entry(*stating, of="dependencies") if stating else listing
    return caller_entry(
        *(dataclasses.replace(c, field=DEPENDENCY, package=group.name) for c in claims),
        of=LOCKED_DEPENDENCIES,
    )


def _stating(group: DependencyGroup) -> list[cm.Claim]:
    """The claims of the strings of *group*, each once; none when one of
    the strings has none of its own."""
    if not all(declared.claims for declared in group.declared):
        return []
    return list(dict.fromkeys(c for d in group.declared for c in d.claims))


def set_package_version(package: spdx3.software_Package, version: str) -> None:
    """Write *version* as *package*'s ``software_packageVersion``; nothing
    for the stand-in ``unknown`` (no source gave a version)."""
    if version != UNKNOWN_VERSION:
        package.software_packageVersion = version


def dependency_entries(
    group: DependencyGroup, listing: str, lock_entry: str
) -> dict[str, str]:
    """The provenance entries of the package of *group*: ``dependency``
    and, when a source gave its version, ``version``. *listing* is the
    entry of the list that names it (the main package's ``dependencies``,
    or its lock's), *lock_entry* the entry of the lock of a declared
    list.

    Raises:
        pitloom.core.internal_error.InternalError: A claim breaks a rule of
            the claim model (a writer's constant).
    """
    entries = {DEPENDENCY: _edge(listing, group)}
    standing = group.standing
    pinned = standing is not None and standing.version_from == VERSION_FROM_PIN
    if pinned and _is_locked_list(listing):
        version: str | None = lock_version_entry(listing, group.name)
    else:
        version = version_entry(group, listing, lock_entry)
    if version is not None and group.version != UNKNOWN_VERSION:
        entries[VERSION_FIELD] = version
    return entries
