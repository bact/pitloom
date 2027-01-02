# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence that the sources of a package state, and what tells whether
another statement says no more.

See also: :mod:`pitloom.extract._license_root_record` (the conflict record
made of these) and :mod:`pitloom.extract._license_relation`.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.field_conflict import agreeing_of
from pitloom.core.invocation import caller_claim
from pitloom.core.licence_claims import licence_claims
from pitloom.core.license_text_ref import empty_blank_lines
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_claims import statement_claims
from pitloom.extract._license_classify import classify_license
from pitloom.extract._license_declared import DeclaredLicences, is_name_of
from pitloom.extract._license_many import Agreeing, first_of_each
from pitloom.extract._license_relation import (
    SAME,
    SILENT,
    each_term,
    names_no_licence,
    relate,
)
from pitloom.extract._license_root_read import DECLARED_KEY, LICENCE_ARGUMENTS, RootRead

__all__ = [
    "Beside",
    "Licences",
    "Side",
    "licence_key",
    "names_a_term",
    "place_of",
    "side_of",
    "standing_key",
]


@dataclass(frozen=True)
class Side:
    """One licence of the record: its first statement, and its claim."""

    statement: typed.LicenseStatement
    claim: cm.Claim


def licence_key(value: str) -> tuple[str, str] | None:
    """The ``(kind, value)`` the licence *value* is one element by; ``None``
    when it states no licence."""
    found = classify_license(empty_blank_lines(value).strip(), warn=False)
    return None if found is None else (found.kind, found.value)


def standing_key(value: str) -> tuple[str, str] | None:
    """:func:`licence_key` of a *value* that can stand in a record; ``None``
    for ``NOASSERTION`` too, which is no claim."""
    key = licence_key(value)
    return None if key is None or key[0] == "noassertion" else key


def _claim_of_entry(entry: str) -> cm.Claim | None:
    """The claim of its licence the provenance *entry* keeps
    (:func:`~pitloom.core.licence_claims.licence_claims`); ``None`` when there
    is no entry."""
    if not entry.strip():
        return None
    return licence_claims(entry, LICENCE_ARGUMENTS[DECLARED_KEY], DECLARED_KEY)[0]


def side_of(read: RootRead) -> Side:
    """*read* with its claim: that of its entry, else a library caller's: what
    a reader of Pitloom states has an entry that keeps its claim. A value read
    has what changed it from the form written."""
    statement, entry = read.statement, read.licence.entry
    claim = _claim_of_entry(entry)
    source = read.source or (None if claim is None else claim.source)
    if claim is None:
        claim = caller_claim(cm.LICENSE_FIELD, argument=LICENCE_ARGUMENTS[DECLARED_KEY])
    key = licence_key(read.licence.value)
    value = read.licence.value if key is None else key[1]
    if statement.written is not None and statement.expression is not None:
        for made in statement_claims(read.alone, source=source).claims:
            changed_by = made.change and made.change.tool
            claim = replace(
                claim,
                # a claim names one tool: the one that changed the value goes
                # before the build backend that gave it
                tool=None if changed_by else claim.tool,
                change=made.change,
                superseded=made.superseded,
                resolutions=made.resolutions,
                expansions=made.expansions,
            )
    return Side(
        statement,
        replace(claim, field=cm.LICENSE_FIELD, element=None, value=value),
    )


def place_of(claim: cm.Claim) -> tuple[str, str | None] | None:
    """The file or record *claim* is from: its fields are one statement."""
    source = claim.source
    return None if source is None else (source.label, source.container)


class Licences:
    """The licences of one status, each once by :func:`licence_key`."""

    def __init__(self) -> None:
        self.sides: dict[tuple[str, str], Side] = {}
        #: The sources that agree with each: its claim's list, and that as a set.
        self._held: dict[
            tuple[str, str], tuple[tuple[cm.Agreeing, ...], set[cm.Agreeing]]
        ] = {}

    def add(self, read: RootRead) -> None:
        """Take *read* as a licence of its own, else as a source that agrees
        with the one it states; ``NOASSERTION`` is no claim."""
        key = standing_key(read.licence.value)
        if key is not None and not self.agree(read):
            self.sides[key] = side_of(read)

    def agree(self, read: RootRead) -> bool:
        """Whether *read* states one of these; its source then agrees with
        that one's, unless it is the same file or record."""
        key = licence_key(read.licence.value)
        if key is None or key not in self.sides:
            return False
        self._agree_with(key, read)
        return True

    def _agree_with(self, key: tuple[str, str], read: RootRead) -> None:
        held = self.sides[key]
        claim, own = held.claim, side_of(read).claim
        entries = agreeing_of(own)
        if place_of(own) == place_of(claim):
            return
        # a set kept, not built for each source: a licence may have very many
        listed, seen = self._held.get(key, ((), set()))
        if listed is not claim.agrees:  # a side of its own since
            seen = set(claim.agrees)
        if not seen.issuperset(entries):
            seen.update(entries)
            claim = replace(claim, agrees=(*claim.agrees, *entries))
            self.sides[key] = replace(held, claim=claim)
        self._held[key] = claim.agrees, seen

    def chosen_by(self, kept: RootRead) -> tuple[set[tuple[str, str]], bool]:
        """Those of the file or record of *kept*, the statement the order of
        sources chose; else, *named*, the one its value is a less exact name of
        (``MIT/X11``), which its source then agrees with."""
        place = place_of(side_of(kept).claim)
        found = {k for k, side in self.sides.items() if place_of(side.claim) == place}
        if found:
            return found, False
        written = kept.statement.written or ""
        named = {k for k, s in self.sides.items() if is_name_of(written, s.statement)}
        for key in named:
            self._agree_with(key, kept)
        return named, bool(named)


def names_a_term(statement: typed.LicenseStatement, read: RootRead) -> bool:
    """Whether *read* states one term of the expression of *statement*, or
    its family, in a more or a less exact form."""
    terms = each_term(statement)
    return any(relate(one, read.statement).kind in (SAME, SILENT) for one in terms)


class Beside:
    """The licences *standing*, for each other statement of the package that
    is compared with them."""

    def __init__(self, standing: Iterable[Side]) -> None:
        self._said: Final = [side.statement for side in standing]
        self._declared: Final = DeclaredLicences(self._said)
        self._nameless: Final = DeclaredLicences(filter(names_no_licence, self._said))
        self._agreeing: Final = Agreeing(self._said)

    def says(self, read: RootRead) -> bool:
        """Whether one says all that *read* does: a family beside its member.
        Not one term of an expression of several."""
        return self._agreeing.has(read.statement)

    def is_named_by(self, value: str) -> bool:
        """Whether *value* is the name of one, less exact (``BSD``)."""
        return self._declared.are_named_by(value)

    def lists_the_terms(self, group: Sequence[RootRead]) -> bool:
        """Whether *group*, one source's classifiers, names the terms of one,
        an expression of several, and nothing else."""
        reads = [group[i] for i in first_of_each([one.statement for one in group])]
        for said in self._said:
            terms = each_term(said)
            if len(terms) < 2 or not all(names_a_term(said, read) for read in reads):
                continue
            if all(any(names_a_term(term, read) for read in reads) for term in terms):
                return True
        return False

    def names_none(self, read: RootRead) -> bool:
        """Whether *read* is a value that names no licence but, less exact, one
        of these (``Dual``; ``BSD`` beside ``BSD-3-Clause``). Of two names of
        one licence (``GPL``, ``GPL+``), each names one."""
        if not read.is_value or read.is_broken:
            return False
        if self._nameless.are_named_by(read.statement.written or ""):
            return False
        return not self._declared.has_not(read.statement)
