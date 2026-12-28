# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency's version as the SBOM says it: the ``version`` entry of its
package, and the conflict record of that version when a declared string and
the lock, or the installed package, state another.

The version that stands is of the string
:attr:`~pitloom.assemble.spdx3._dep_groups.DependencyGroup.standing`: an
exact pin over the lock's version, or the lock's over a range it does not
meet, both by the rule ``explicit-pin`` (ruled 2026-12-09, step 5, Q2 A, the
owner accepting that a lock standing over a range is ``explicit-pin`` too).
Its claim is the package's entry (:func:`version_entry`) and, the same claim
with its value, the ``selected`` candidate (:func:`version_conflict`), so a
reader of either sees one claim. Where the lock gives the version of a pin
that stood over a range, the claim names the lock in ``agrees`` (ruled
2026-12-21, step 8 Q18 B).

The installed version stands over a range it does not meet where no lock
gives one: no project pinned it, so its rule is ``source-order``.

The value that stands is the pin's that gave no way to the lock, where one
did, else the standing string's; a lock's claim in the record has the
``Note`` of its own entry too (the lock it supersedes).

The candidates passed over: the lock's version, and each range
(``value_type`` ``specifier``; ruled: step 8, Q2 e), each with the spelling
of its own source. Strings that pin one release in two spellings are one
candidate, the one that stands.

See also: :mod:`pitloom.assemble.spdx3._dep_version_conflict` (what
disagrees), :mod:`pitloom.assemble.spdx3._dep_conflicts` (the Annotations)
and :mod:`pitloom.assemble.spdx3._dep_claims` (the package's entries).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from typing import Final

from pitloom.assemble.spdx3._dep_groups import Declared, DependencyGroup
from pitloom.assemble.spdx3._dep_version_conflict import VersionConflict
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_ENVIRONMENT,
    VERSION_FROM_LOCK,
    VERSION_FROM_PIN,
    caller_list_entry,
)
from pitloom.assemble.spdx3.provenance import INSTALLED_DEPENDENCY_SOURCE
from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_agrees
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.dependency_claims import environment_version_claim
from pitloom.core.field_conflict import (
    ConflictCandidate,
    FieldConflict,
    UntypedConflict,
    agreeing_of,
    claim_candidate,
    entry_role,
)
from pitloom.core.invalid_claim import caller_entry, invalid_entry
from pitloom.core.legacy_entry import claims_entry

__all__ = [
    "VERSION_FIELD",
    "claim_source",
    "entry_claims_of",
    "lock_version_entry",
    "version_conflict",
    "version_entry",
]

#: The field, and so the slot, of a dependency's version and its conflict
#: (ruled: step 8, Q2 e).
VERSION_FIELD: Final = "version"
#: The ``value_type`` of a range candidate (ruled: step 8, Q2 e).
_SPECIFIER: Final = "specifier"
#: The key of a lock record that holds its version.
_LOCK_VERSION_KEY: Final = "version"
_LOCKED: Final = "locked_dependencies"


def entry_claims_of(entry: str) -> tuple[cm.Claim, ...] | None:
    """The claims *entry* keeps, to copy to another entry or record, each
    less a bad entry of ``agrees`` (a library caller's own,
    :func:`~pitloom.core.agrees_left_out.kept_agrees`); ``None`` for an
    entry of today's form."""
    if isinstance(entry, ClaimEntry):
        return tuple(kept_agrees(claim) for claim in entry.claims)
    return None


def claim_source(claim: cm.Claim) -> cm.SourceRef:
    """*claim*'s source.

    Raises:
        pitloom.messages.CodedValueError: It has none, a library caller's
            (``claim-invalid/entry``).
    """
    if claim.source is None:
        raise invalid_entry(claim.field, "source-missing")
    return claim.source


def _lock_claims(entry: str, package: str) -> tuple[cm.Claim, ...]:
    """The claims of *package*'s version in the lock whose entry is *entry*:
    each at its record's version (a lock file's ``version`` key; a pin file
    names none), its note kept; none for an entry of today's form."""
    found = []
    for claim in entry_claims_of(entry) or ():
        source = claim_source(claim)
        if source.kind == cm.KIND_LOCK_FILE:
            source = dataclasses.replace(source, location=_LOCK_VERSION_KEY)
        found.append(
            dataclasses.replace(
                claim, field=VERSION_FIELD, source=source, package=package
            )
        )
    return tuple(found)


def _declared_claim(declared: Declared, listing: str) -> cm.Claim | None:
    """The claim of the version, or the range, of *declared*, a requirement
    of the declared list whose entry is *listing*: its own claim, one that
    two files state naming the second in ``agrees``, else the list's one
    claim; ``parsed``. ``None`` when the list keeps several claims and the
    string none (which file holds it is not known), or no claim."""
    own = declared.claims
    claims = own[:1] or entry_claims_of(listing) or ()
    if len(claims) != 1:
        return None
    agreeing = (found for claim in own[1:] for found in agreeing_of(claim))
    return dataclasses.replace(
        claims[0],
        field=VERSION_FIELD,
        method=cm.PARSED,
        technique=None,
        agrees=(*claims[0].agrees, *agreeing),
    )


def lock_version_entry(entry: str, package: str, rule: str | None = None) -> str:
    """The ``version`` entry of *package* from the lock whose entry is
    *entry*, with *rule*. The note of the lock's own entry is left to that
    entry. An entry that keeps no claim is a library caller's own words (every
    lock reader writes claims): the version is that caller's, as for a list
    given with no entry, and the words are not repeated in it.

    Raises:
        pitloom.messages.CodedValueError: A claim of *entry* breaks a rule
            (``claim-invalid/entry``)."""
    claims = _lock_claims(entry, package) or _lock_claims(
        caller_list_entry(_LOCKED), package
    )
    return caller_entry(
        *(dataclasses.replace(claim, rule=rule, note=None) for claim in claims),
        of=_LOCKED,
    )


def _overriding_pin(group: DependencyGroup) -> str | None:
    """The version of the first pin of *group* the lock's gave way to."""
    for declared in group.declared:
        if declared.conflict is not None and declared.conflict.constraint is None:
            return declared.version
    return None


def _met_lock(group: DependencyGroup) -> bool:
    """Whether a string of *group* disagrees with the lock's version."""
    return any(
        d.conflict is not None and not d.conflict.is_installed for d in group.declared
    )


def _rule_of(standing: Declared) -> str:
    """The rule by which the version of *standing* stands over a candidate."""
    if standing.version_from == VERSION_FROM_ENVIRONMENT:
        return cm.RULE_SOURCE_ORDER
    return cm.RULE_EXPLICIT_PIN


def _installed_entry(group: DependencyGroup, rule: str | None = None) -> str:
    """The entry of the installed version of *group*'s package, with *rule*."""
    claim = environment_version_claim(group.name, INSTALLED_DEPENDENCY_SOURCE)
    return claims_entry(dataclasses.replace(claim, rule=rule))


def _lock_agrees(group: DependencyGroup) -> bool:
    """Whether the lock agrees with a pin of *group* that stands: its version
    stood over a range and gave way to no pin."""
    standing = group.standing
    return (
        standing is not None
        and standing.version_from == VERSION_FROM_PIN
        and _met_lock(group)
        and _overriding_pin(group) is None
    )


def _agreeing_lock(group: DependencyGroup, lock_entry: str) -> tuple[cm.Agreeing, ...]:
    """The lock, as a source that agrees with the pin that stands
    (:func:`_lock_agrees`)."""
    if not _lock_agrees(group):
        return ()
    return tuple(
        agreeing
        for claim in _lock_claims(lock_entry, group.name)
        for agreeing in agreeing_of(claim)
    )


def version_entry(group: DependencyGroup, listing: str, lock_entry: str) -> str | None:
    """The ``version`` entry of *group*, a package of the declared list whose
    entry is *listing*; *lock_entry* is the entry of its lock; ``None`` for
    none. With its rule (:func:`_rule_of`) when the version stood over a
    candidate."""
    standing = group.standing
    if standing is None:
        return None
    disputed = any(d.conflict is not None for d in group.declared)
    rule = _rule_of(standing) if disputed else None
    if standing.version_from == VERSION_FROM_LOCK:
        return lock_version_entry(lock_entry, group.name, rule)
    if standing.version_from != VERSION_FROM_PIN:
        return _installed_entry(group, rule)
    claim = _declared_claim(standing, listing)
    if claim is None:
        return None
    agrees = (*claim.agrees, *_agreeing_lock(group, lock_entry))
    # One who parses nothing (a library caller's ``sbom-author``) has no method.
    if claim.asserter in (cm.SBOM_AUTHOR, cm.AI_AGENT):
        claim = dataclasses.replace(claim, method=None)
    # The lock's claim may be one that cannot agree (a library caller's).
    return caller_entry(
        dataclasses.replace(claim, rule=rule, agrees=agrees), of="dependencies"
    )


def _passed_over(
    group: DependencyGroup, listing: str, lock_entry: str
) -> Iterator[cm.Candidate | None]:
    """Each candidate of *group* that gave way, ``None`` for one whose entry
    keeps no one claim."""
    for declared in group.declared:
        if declared.conflict is None:
            continue
        other, constraint, _ = declared.conflict
        if constraint is None:
            claims = _lock_claims(lock_entry, group.name)
            claim = claims[0] if len(claims) == 1 else None
        else:
            claim = _declared_claim(declared, listing)
        yield (
            None
            if claim is None
            else claim_candidate(
                VERSION_FIELD,
                claim,
                other if constraint is None else constraint,
                cm.PASSED_OVER,
                None if constraint is None else _SPECIFIER,
            )
        )


def _other_entry(
    group: DependencyGroup, conflict: VersionConflict, lock_entry: str
) -> str:
    """The entry of the version of *conflict* that is not the declared
    list's: the lock's, or that of the installed package."""
    if conflict.is_installed:
        return _installed_entry(group)
    return lock_entry


def _as_conflict_1(
    group: DependencyGroup, listing: str, lock_entry: str
) -> UntypedConflict:
    """The conflict of *group* as ``conflict/1`` states it: for each string
    that disagrees, its version or range, then the lock's or the installed
    one, each once."""
    found: list[ConflictCandidate] = []
    for declared in group.declared:
        if declared.conflict is None:
            continue
        for value, entry in (
            (declared.conflict.constraint or declared.version, listing),
            (
                declared.conflict.other,
                _other_entry(group, declared.conflict, lock_entry),
            ),
        ):
            side: ConflictCandidate = {
                "value": value,
                "role": entry_role(entry),
                "source": entry,
            }
            if side not in found:
                found.append(side)
    return UntypedConflict(tuple(found))


def version_conflict(
    group: DependencyGroup, listing: str, lock_entry: str
) -> FieldConflict | None:
    """The one conflict of *group*'s version, ``None`` when nothing
    disagrees: a typed record, its ``selected`` candidate the claim of
    :func:`version_entry` with the version as its source spells it (the
    package has the spelling of its first string), and a lock's with its
    note. A list a library caller claims from a lock is no pin's own entry:
    that alone names no rule. Where an entry keeps no one claim (a library
    caller's: one of today's form, or of several claims), or the record
    breaks a rule of :func:`~pitloom.core.claim.conflict_problems`, the
    candidates as ``conflict/1`` states them, so none is lost."""
    standing = group.standing
    passed = list(_passed_over(group, listing, lock_entry))
    if standing is None or not passed:
        return None
    claims = entry_claims_of(version_entry(group, listing, lock_entry) or "") or ()
    typed = [found for found in passed if found is not None]
    locks = _lock_claims(lock_entry, group.name)
    if (
        (_met_lock(group) and not locks)
        or len(claims) != 1
        or len(typed) != len(passed)
    ):
        return _as_conflict_1(group, listing, lock_entry)
    claim = claims[0]
    if standing.version_from == VERSION_FROM_LOCK:
        claim = dataclasses.replace(claim, note=locks[0].note)
    value = _overriding_pin(group) or standing.version
    stands = claim_candidate(VERSION_FIELD, claim, value, cm.SELECTED)
    record = cm.ConflictRecord(
        field=VERSION_FIELD,
        candidates=(stands, *dict.fromkeys(typed)),
        rules=((VERSION_FIELD, _rule_of(standing)),),
    )
    if cm.conflict_problems(record):
        return _as_conflict_1(group, listing, lock_entry)
    return record
