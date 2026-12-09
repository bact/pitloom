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
``Rule: explicit-pin`` when that version stood over a candidate it
disagreed with, which the conflict record names (ruled 2026-12-09: only
where two candidates were in hand). A version read from the environment
Pitloom runs in (``importlib.metadata``) is ``sbom-tool``, ``measured``,
``derived``, ``environment-inspection`` (ruled 2026-12-09); no source, no
entry.

No entry for the requirement text: no element holds it (ruled 2026-12-08:
an entry is about a value the SBOM holds). An entry of today's form, set
by a library caller (no claims), is copied as given, and a version a lock
of that form gave keeps today's note.

See also: :func:`pitloom.assemble.spdx3.deps.add_dependencies` (the
writer), :mod:`pitloom.assemble.spdx3._dep_groups` (where a version came
from).
"""

from __future__ import annotations

import dataclasses
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._dep_groups import DependencyGroup
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_LOCK,
    VERSION_FROM_PIN,
)
from pitloom.assemble.spdx3.provenance import INSTALLED_DEPENDENCY_SOURCE
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.stand_in_values import UNKNOWN_VERSION

__all__ = [
    "DEPENDENCY",
    "dependency_entries",
    "environment_version_claim",
    "is_lock_listing",
    "set_package_version",
]

#: The field of how a package came to be listed (singular, ruled
#: 2026-12-09).
DEPENDENCY: Final = "dependency"
#: The source kinds of a list a lock or pin file gives.
_LOCK_KINDS: Final = frozenset({cm.KIND_LOCK_FILE, cm.KIND_PIN_FILE})
#: The key of a lock record that holds its version.
_LOCK_VERSION_KEY: Final = "version"
#: Today's notes of a version from a lock of today's form, and from the
#: environment.
_LOCK_NOTE: Final = "Version resolved: Project lock file"
#: The technique of a version read from an installed environment.
_ENVIRONMENT_INSPECTION: Final = "environment-inspection"


def _claims(entry: str) -> tuple[cm.Claim, ...] | None:
    """The claims *entry* keeps, ``None`` for an entry of today's form."""
    if isinstance(entry, ClaimEntry):
        return entry.claims
    return None


def _source(claim: cm.Claim) -> cm.SourceRef:
    """*claim*'s source.

    Raises:
        pitloom.core.internal_error.InternalError: It has none (every claim
            an entry keeps has one).
    """
    if claim.source is None:
        raise InternalError("a dependency list's claim with no source")
    return claim.source


def is_lock_listing(entry: str) -> bool:
    """Whether *entry*, the entry of a dependency list, is a lock or pin
    file's: every claim it keeps is of such a source."""
    claims = _claims(entry)
    if not claims:
        return False
    for claim in claims:
        if _source(claim).kind not in _LOCK_KINDS:
            return False
    return True


def _edge(listing: str, package: str) -> str:
    """The ``dependency`` entry of *package*, listed by *listing*: a lock
    or pin file's claim with ``Package: <package>``; any other entry as it
    is."""
    claims = _claims(listing)
    if claims is None or not is_lock_listing(listing):
        return listing
    return claims_entry(
        *(dataclasses.replace(c, field=DEPENDENCY, package=package) for c in claims)
    )


def _lock_version(entry: str, package: str, rule: str | None) -> str:
    """The ``version`` entry of *package* from the lock whose entry is
    *entry*: each claim at its record's version (a lock file's ``version``
    key; a pin file names none), with *rule*; today's note for an entry
    with no claims."""
    claims = _claims(entry)
    if claims is None:
        return _LOCK_NOTE
    found = []
    for claim in claims:
        source = _source(claim)
        if source.kind == cm.KIND_LOCK_FILE:
            source = dataclasses.replace(source, location=_LOCK_VERSION_KEY)
        found.append(
            dataclasses.replace(
                claim,
                field="version",
                source=source,
                package=package,
                rule=rule,
                note=None,
            )
        )
    return claims_entry(*found)


def _pin_version(listing: str, rule: str | None) -> str | None:
    """The ``version`` entry of an exact pin of a requirement of *listing*,
    the declared list's entry: its one claim, ``parsed``, with *rule*;
    ``None`` when it keeps several claims (which file holds the pin is not
    known) or none."""
    claims = _claims(listing)
    if claims is None or len(claims) != 1:
        return None
    return claims_entry(
        dataclasses.replace(
            claims[0], field="version", method=cm.PARSED, technique=None, rule=rule
        )
    )


def _version(group: DependencyGroup, listing: str, lock_entry: str) -> str | None:
    """The ``version`` entry of *group*, listed by *listing*; *lock_entry*
    is the entry of the lock of a declared list; ``None`` for none. The
    claim is of the string whose version the package takes
    (:attr:`~pitloom.assemble.spdx3._dep_groups.DependencyGroup.standing`),
    with ``Rule: explicit-pin`` when that string's version stood over a
    candidate it disagreed with (its conflict candidates)."""
    if is_lock_listing(listing):
        return _lock_version(listing, group.name, None)
    standing = group.standing
    if standing is None:
        return None
    rule = None
    if standing.conflict is not None:
        rule = cm.RULE_EXPLICIT_PIN
    way = standing.version_from
    if way == VERSION_FROM_PIN:
        return _pin_version(listing, rule)
    if way == VERSION_FROM_LOCK:
        return _lock_version(lock_entry, group.name, rule)
    return claims_entry(
        environment_version_claim(group.name, INSTALLED_DEPENDENCY_SOURCE)
    )


def environment_version_claim(package: str, label: str) -> cm.Claim:
    """The claim that the version of *package* was read from the
    environment *label* names (``installed metadata``, ``pipdeptree``):
    ``sbom-tool``, ``measured``, ``derived``, ``environment-inspection``."""
    return cm.Claim(
        field="version",
        source=cm.SourceRef(label=label, kind=cm.KIND_ENVIRONMENT),
        package=package,
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=_ENVIRONMENT_INSPECTION,
        basis=cm.MEASURED,
    )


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
    or its lock's); *lock_entry* the entry of the lock of a declared list.

    Raises:
        pitloom.core.internal_error.InternalError: A claim breaks a rule of
            the claim model (a writer's constant).
    """
    entries = {DEPENDENCY: _edge(listing, group.name)}
    version = _version(group, listing, lock_entry)
    if version is not None:
        entries["version"] = version
    return entries
