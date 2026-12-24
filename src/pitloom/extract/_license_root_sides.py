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

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.core.field_conflict import agreeing_of
from pitloom.core.invocation import caller_claim
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_claims import (
    licenseid_tool,
    statement_claims,
    statement_facets,
)
from pitloom.extract._license_classify import classify_license, empty_blank_lines
from pitloom.extract._license_relation import (
    SAME,
    SILENT,
    each_term,
    names_no_licence,
    relate,
)
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_words import is_name_of, names_another_licence

__all__ = [
    "Licences",
    "Side",
    "claim_of_entry",
    "is_said",
    "licence_key",
    "lists_the_terms",
    "names_a_term",
    "names_none",
    "place_of",
    "side_of",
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


def claim_of_entry(entry: str) -> cm.Claim | None:
    """The one claim the provenance *entry* keeps; ``None`` for words."""
    if isinstance(entry, LegacyEntry):
        return entry.claim
    if isinstance(entry, ClaimEntry) and len(entry.claims) == 1:
        return entry.claims[0]
    return None


def side_of(read: RootRead) -> Side:
    """*read* with its claim, that of its entry, or, with only words, the
    library caller's. A value read has what changed it from the form written;
    a licence text is ``matched``."""
    statement, entry = read.statement, read.licence.entry
    claim = claim_of_entry(entry)
    source = read.source or (None if claim is None else claim.source)
    if source is not None and statement.method == typed.MATCHED:
        claim = statement_facets(statement, source, "", licenseid_tool())
    elif claim is None:
        claim = caller_claim(cm.LICENSE_FIELD, entry.strip() or None)
    key = licence_key(read.licence.value)
    value = read.licence.value if key is None else key[1]
    if statement.written is not None and statement.expression is not None:
        for made in statement_claims(statement, source=source).claims:
            claim = replace(
                claim,
                # a claim names one tool: the one that read the value goes
                # before the one that changed it
                change=None if claim.tool else made.change,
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

    def add(self, read: RootRead) -> None:
        """Take *read* as a licence of its own, else as a source that agrees
        with the one it states; ``NOASSERTION`` is no claim."""
        key = licence_key(read.licence.value)
        if key is not None and key[0] != "noassertion" and not self.agree(read):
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
        if place_of(own) != place_of(claim) and not set(entries) <= set(claim.agrees):
            claim = replace(claim, agrees=(*claim.agrees, *entries))
            self.sides[key] = replace(held, claim=claim)

    def chosen_by(self, kept: RootRead) -> tuple[set[tuple[str, str]], bool]:
        """Those of the file or record of *kept*, the statement the order of
        sources chose, or of its value, which a source before it may state;
        else, *named*, the one its value is a less exact name of
        (``MIT/X11``), which its source then agrees with."""
        place, own = place_of(side_of(kept).claim), licence_key(kept.licence.value)
        if place is None:
            return set(), False
        found = {
            key
            for key, side in self.sides.items()
            if key == own or place_of(side.claim) == place
        }
        if found:
            return found, False
        written = kept.statement.written or ""
        named = {k for k, s in self.sides.items() if is_name_of(written, s.statement)}
        for key in named:
            self._agree_with(key, kept)
        return named, bool(named)


def is_said(read: RootRead, standing: Iterable[Side]) -> bool:
    """Whether a licence *standing* says all that *read* does: a family
    beside its member. Not one term of an expression of several."""
    relations = (relate(side.statement, read.statement) for side in standing)
    return any(one.kind in (SAME, SILENT) and one.term is None for one in relations)


def names_a_term(statement: typed.LicenseStatement, read: RootRead) -> bool:
    """Whether *read* states one term of the expression of *statement*, or
    its family, in a more or a less exact form."""
    terms = each_term(statement)
    return any(relate(one, read.statement).kind in (SAME, SILENT) for one in terms)


def lists_the_terms(group: Sequence[RootRead], standing: Iterable[Side]) -> bool:
    """Whether *group*, one source's classifiers, names the terms of one
    licence *standing*, an expression of several, and nothing else."""
    for side in standing:
        terms = each_term(side.statement)
        said = (any(names_a_term(term, read) for read in group) for term in terms)
        if len(terms) > 1 and all(said):
            if all(names_a_term(side.statement, read) for read in group):
                return True
    return False


def names_none(read: RootRead, standing: Iterable[Side]) -> bool:
    """Whether *read* is a value that names no licence but, less exact, one
    of those *standing* (``Dual``; ``BSD`` beside ``BSD-3-Clause``). Of two
    names of one licence (``GPL``, ``GPL+``), each names one."""
    if not read.is_value or read.is_broken:
        return False
    said = [side.statement for side in standing]
    names = [one for one in said if names_no_licence(one)]
    if any(is_name_of(read.statement.written or "", one) for one in names):
        return False
    return not names_another_licence(read.statement, said)
