# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of a package's licence: one for all its sources, of
the main package and of a dependency alike (:func:`licence_record`).

The candidates in the declared licence slot are the licences declared, each
once, with the sources that agree with it (``agrees``); a statement of the
metadata that gave way to another, a value that names no licence and a
licence a text names without declaring it are ``passed-over``; the licence
concluded is ``selected`` in its own slot. ``source-order`` is on the claim
that order chose, and on no other.

See also: :mod:`pitloom.extract._license_root` (which statements stand),
:mod:`pitloom.extract._license_relation` (whether two differ) and
:mod:`pitloom.assemble.spdx3._license_record` (the record as written).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import combinations
from types import MappingProxyType
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import ordered_conflict
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.core.field_conflict import agreeing_of, claim_candidate
from pitloom.core.invocation import caller_claim
from pitloom.extract import _license_conclude as conclude
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_claims import (
    NAMING_REASONS,
    licenseid_tool,
    statement_claims,
    statement_facets,
)
from pitloom.extract._license_classify import classify_license, empty_blank_lines
from pitloom.extract._license_relation import (
    DIFFERS,
    UNKNOWN,
    VARIANT,
    holds_licence,
    relate,
)
from pitloom.extract._license_root_read import RootLicence, RootRead
from pitloom.extract._license_words import is_name_of

__all__ = ["Statements", "licence_key", "licence_record"]

#: The licence that excludes any licence (a grade of its own).
_NONE: Final = "NONE"

#: Why nothing is concluded, as the conflict record's own key: a source's
#: no-claim reason carried up keeps its constant; a reason not here is not
#: written.
_NO_CONCLUSION: Final[Mapping[str, str]] = MappingProxyType(
    {
        conclude.NO_STATEMENT: cm.NO_CONCLUSION_NO_STATEMENT,
        conclude.SEVERAL: cm.NO_CLAIM_SEVERAL_TEXTS,
        conclude.STATEMENTS_DIFFER: cm.NO_CONCLUSION_DIFFERS,
        conclude.RELATION_UNKNOWN: cm.NO_CONCLUSION_RELATION_UNKNOWN,
        conclude.NOTICE_NOT_AGREED: cm.NO_CONCLUSION_NOTICE_NOT_AGREED,
        conclude.TIE_UNBROKEN: cm.NO_CLAIM_TIE_UNBROKEN,
        conclude.NOT_COMBINED: cm.NO_CONCLUSION_NOT_COMBINED,
        conclude.STATEMENT_BLOCKS: cm.NO_CONCLUSION_STATEMENT_BLOCKS,
    }
)


class Statements(NamedTuple):
    """What the sources of one package say of its licence."""

    #: Each that is declared, in order.
    declared: Sequence[RootRead]
    #: Every one read for the conclusion, the files' with them.
    read: Sequence[RootRead] = ()
    #: The one the order of sources chose, when others gave way to it.
    kept: RootRead | None = None
    #: Those of the metadata that gave way to *kept*, a list of classifiers
    #: as its names, each a group of one source.
    gave_way: Sequence[Sequence[RootRead]] = ()
    #: What else the metadata states.
    others: Sequence[RootRead] = ()
    #: The values passed over that name no licence.
    nameless: Sequence[RootRead] = ()
    concluded: RootLicence | None = None
    #: Whether the declared ones, and the one a caller concludes, disagree.
    disagree: bool = False


@dataclass(frozen=True)
class _Side:
    """One licence of the record: its first statement, and its claim."""

    statement: typed.LicenseStatement
    claim: cm.Claim


def licence_key(value: str) -> tuple[str, str] | None:
    """The ``(kind, value)`` the licence *value* is one element by; ``None``
    when it states no licence."""
    found = classify_license(empty_blank_lines(value).strip(), warn=False)
    return None if found is None else (found.kind, found.value)


def _claim_of_entry(entry: str) -> cm.Claim | None:
    """The one claim the provenance *entry* keeps; ``None`` for words."""
    if isinstance(entry, LegacyEntry):
        return entry.claim
    if isinstance(entry, ClaimEntry) and len(entry.claims) == 1:
        return entry.claims[0]
    return None


def _side(read: RootRead) -> _Side:
    """*read* with its claim, that of its entry, or, with only words, the
    library caller's. A value read has what changed it from the form written;
    a licence text is ``matched``."""
    statement, entry = read.statement, read.licence.entry
    claim = _claim_of_entry(entry)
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
    return _Side(
        statement,
        replace(claim, field=cm.LICENSE_FIELD, element=None, value=value),
    )


def _place(claim: cm.Claim) -> tuple[str, str | None] | None:
    """The file or record *claim* is from: its fields are one statement."""
    source = claim.source
    return None if source is None else (source.label, source.container)


class _Licences:
    """The licences of one status, each once by :func:`licence_key`."""

    def __init__(self) -> None:
        self.sides: dict[tuple[str, str], _Side] = {}

    def add(self, read: RootRead) -> None:
        """Take *read* as a licence of its own, else as a source that agrees
        with the one it states; ``NOASSERTION`` is no claim."""
        key = licence_key(read.licence.value)
        if key is not None and key[0] != "noassertion" and not self.agree(read):
            self.sides[key] = _side(read)

    def agree(self, read: RootRead) -> bool:
        """Whether *read* states one of these; its source then agrees with
        that one's, unless it is the same file or record."""
        key = licence_key(read.licence.value)
        held = None if key is None else self.sides.get(key)
        if key is None or held is None:
            return False
        claim, own = held.claim, _side(read).claim
        entries = agreeing_of(own)
        if _place(own) != _place(claim) and not set(entries) <= set(claim.agrees):
            claim = replace(claim, agrees=(*claim.agrees, *entries))
            self.sides[key] = replace(held, claim=claim)
        return True


def _differs(read: RootRead, standing: Iterable[_Side]) -> bool:
    """Whether *read* differs from each licence *standing*, or cannot be
    compared: a family beside its member does not."""
    return all(
        relate(side.statement, read.statement).kind in (DIFFERS, UNKNOWN)
        for side in standing
    )


def _gave_way(found: Statements, standing: _Licences) -> list[_Side]:
    """The licences of the metadata that gave way and that no other source
    declares; one that does stands, and the metadata agrees with it (ruled
    2026-12-24)."""
    passed = _Licences()
    for group in found.gave_way:
        left = [read for read in group if not standing.agree(read)]
        apart = [r for r in left if _differs(r, standing.sides.values())]
        for read in apart or left:
            passed.add(read)
    for read in found.others:
        passed.agree(read)
    return list(passed.sides.values())


def _nameless(
    reads: Iterable[RootRead], standing: Iterable[_Side]
) -> list[cm.Candidate]:
    """Each value of *reads*, as written, shut out before any selection; not
    the name of a licence *standing*, less exact (``BSD``), which does not
    differ."""
    said = [side.statement for side in standing]
    found: dict[str, cm.Candidate] = {}
    for read in reads:
        value = (read.statement.written or "").strip()
        if value in found or any(is_name_of(value, one) for one in said):
            continue
        if value:
            made = claim_candidate(
                cm.LICENSE_FIELD, _side(read).claim, value, cm.PASSED_OVER
            )
            rule = cm.ELIGIBILITY_NOT_COMPARABLE
            found[value] = replace(made, eligibility_rule=rule)
    return list(found.values())


def _named_only(
    reads: Iterable[RootRead], beside: Sequence[str], only: Sequence[str] | None
) -> list[cm.Candidate]:
    """Each licence a text of *reads* names without declaring it, passed
    over: the detection is Pitloom's. Not one a licence *beside* it holds,
    which lost nothing, nor one of a text not in *only* (``None``: all)."""
    found: list[cm.Candidate] = []
    for read in reads:
        statement, source = read.statement, read.source
        reason = NAMING_REASONS.get(statement.outcome)
        if reason is None or source is None or read.declares:
            continue
        if only is not None and (statement.path or statement.label) not in only:
            continue
        for licence in statement.candidates:
            if any(holds_licence(one, licence) for one in beside):
                continue
            claim = replace(
                statement_facets(statement, source, licence, licenseid_tool()),
                asserter=cm.SBOM_TOOL,
                basis=cm.DETECTED,
                reason=reason,
            )
            one = claim_candidate(cm.LICENSE_FIELD, claim, licence, cm.PASSED_OVER)
            if one not in found:
                found.append(one)
    return found


def _concluded(licence: RootLicence | None) -> cm.Claim | None:
    """The claim of the *licence* concluded: Pitloom's, or a library
    caller's, whose words on it are its note."""
    if licence is None:
        return None
    key = licence_key(licence.value)
    claim = _claim_of_entry(licence.entry)
    if claim is None:
        claim = caller_claim(cm.LICENSE_FIELD, licence.entry.strip() or None)
    value = licence.value if key is None else key[1]
    return replace(claim, field=cm.LICENSE_FIELD, element=None, value=value)


def _grade(
    left: typed.LicenseStatement, right: typed.LicenseStatement
) -> cm.ConflictGrade | None:
    """The grade of two declared licences that may conflict: ``incompatible``
    for ``NONE`` against a licence and for two variants each spelt out
    that differ; ``compatible`` for any other two that differ; ``None``
    when Pitloom cannot tell (no conflict, or an unknown relation)."""
    if (left.expression == _NONE) != (right.expression == _NONE):
        return cm.INCOMPATIBLE
    relation = relate(left, right)
    if relation.kind != DIFFERS:
        return None
    spelt = left.variant_stated is True and right.variant_stated is True
    variant = relation.levels == (VARIANT,)
    return cm.INCOMPATIBLE if spelt and variant else cm.COMPATIBLE


def _grades(standing: Iterable[_Side]) -> tuple[cm.Grade, ...]:
    """The grade of each pair of those *standing* that Pitloom can grade,
    by their places."""
    found: list[cm.Grade] = []
    for (i, left), (j, right) in combinations(enumerate(standing), 2):
        grade = _grade(left.statement, right.statement)
        if grade is not None:
            found.append(cm.Grade((i, j), grade))
    return tuple(found)


def _why_none(
    found: Statements, conclusion: conclude.Conclusion, *, differ: bool
) -> str | None:
    """Why nothing is concluded: two that *differ*; one declared that names
    no licence Pitloom can compare; else what *conclusion* says, and
    ``not-combined`` where it has a licence, or finds a difference where there
    is none: several classifiers of one list, which does not say which
    apply."""
    if differ:
        return cm.NO_CONCLUSION_DIFFERS
    if not all(read.declares for read in found.declared):
        return cm.NO_CONCLUSION_RELATION_UNKNOWN
    reason = conclusion.reason
    if reason is None or (reason == conclude.STATEMENTS_DIFFER and not found.disagree):
        reason = conclude.NOT_COMBINED
    return _NO_CONCLUSION[reason]


def _in_declared_slot(
    standing: Iterable[_Side], kept: RootRead | None
) -> list[cm.Candidate]:
    """Those *standing* in the declared licence slot: ``selected`` when there
    is one and the order of sources chose it, else ``coexisting``. *kept* is
    the statement that order chose; each licence of its file or record has the
    rule."""
    sides = [side.claim for side in standing]
    place = None if kept is None else _place(_side(kept).claim)
    ruled = [place is not None and _place(claim) == place for claim in sides]
    status: cm.CandidateStatus = cm.SELECTED if ruled == [True] else cm.COEXISTING
    return [
        claim_candidate(
            cm.LICENSE_FIELD,
            replace(claim, rule=cm.RULE_SOURCE_ORDER) if chosen else claim,
            str(claim.value),
            status,
        )
        for claim, chosen in zip(sides, ruled, strict=True)
    ]


def licence_record(found: Statements) -> cm.ConflictRecord | None:
    """The conflict record of the licence of the package *found* is of, its
    candidates in the one order; ``None`` when its sources agree, or none
    declares a licence. The element of each licence that stands
    (``ref``) is the writer's to add."""
    standing = _Licences()
    for read in found.declared:
        standing.add(read)
    if not standing.sides:
        return None
    for read in found.others:
        standing.agree(read)
    gave_way = _gave_way(found, standing)
    sides = list(standing.sides.values())
    concluded = _concluded(found.concluded)
    values = [str(side.claim.value) for side in sides]
    conclusion, only = conclude.Conclusion(None), None
    if concluded is None:
        conclusion = conclude.conclude([read.statement for read in found.read])
        if conclusion.reason == conclude.STATEMENT_BLOCKS:
            only = conclusion.blocked_by
    else:
        values.append(str(concluded.value))
    passed = [
        claim_candidate(
            cm.LICENSE_FIELD, side.claim, str(side.claim.value), cm.PASSED_OVER
        )
        for side in gave_way
    ]
    passed += _nameless(found.nameless, sides) + _named_only(found.read, values, only)
    if not passed and not found.disagree:
        return None
    candidates = _in_declared_slot(sides, found.kept if gave_way else None) + passed
    grades = _grades(sides)
    rules: list[tuple[str, str]] = []
    if gave_way and any(one.claim.rule == cm.RULE_SOURCE_ORDER for one in candidates):
        rules.append((cm.DECLARED_LICENSE_SLOT, cm.RULE_SOURCE_ORDER))
    why = None
    if concluded is None:
        differ = bool(gave_way or (grades and found.disagree))
        why = _why_none(found, conclusion, differ=differ)
    else:
        slot = cm.CONCLUDED_LICENSE_SLOT
        candidates.append(cm.Candidate(claim=concluded, status=cm.SELECTED, slot=slot))
        if concluded.rule is not None:
            rules.append((slot, concluded.rule))
    if len(candidates) < 2:
        return None
    return ordered_conflict(
        cm.ConflictRecord(
            field=cm.LICENSE_FIELD,
            candidates=tuple(candidates),
            grades=grades,
            rules=tuple(sorted(rules)),
            no_conclusion=why,
        )
    )
