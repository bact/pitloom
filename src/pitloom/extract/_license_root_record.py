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

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from itertools import chain, combinations, product
from types import MappingProxyType
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import ordered_conflict
from pitloom.core.field_conflict import claim_candidate
from pitloom.core.invocation import caller_claim
from pitloom.extract import _license_conclude as conclude
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_claims import (
    NAMING_REASONS,
    licenseid_tool,
    statement_facets,
)
from pitloom.extract._license_relation import (
    DIFFERS,
    VARIANT,
    holds_licence,
    relate,
)
from pitloom.extract._license_root_read import (
    CONCLUDED_KEY,
    LICENCE_ARGUMENTS,
    RootLicence,
    RootRead,
    same_words,
)
from pitloom.extract._license_root_sides import (
    Licences,
    Side,
    claim_of_entry,
    is_said,
    licence_key,
    lists_the_terms,
    names_a_term,
    names_none,
    place_of,
    side_of,
)
from pitloom.extract._license_ungraded import are_graded
from pitloom.extract._license_variant import variant_twins
from pitloom.extract._license_words import is_name_of

__all__ = ["Group", "Statements", "conflict_grade", "licence_record"]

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

#: What a conclusion says of the classifiers of one list, which do not differ.
_OF_A_LIST: Final = frozenset(
    (conclude.STATEMENTS_DIFFER, conclude.NO_STATEMENT, conclude.RELATION_UNKNOWN)
)


class Group(NamedTuple):
    """One statement of the metadata, a list of classifiers as each of them;
    *conflicts*, whether it gave way in a conflict that its reader found."""

    reads: Sequence[RootRead]
    conflicts: bool


class Statements(NamedTuple):
    """What the sources of one package say of its licence."""

    #: Each that is declared, in order.
    declared: Sequence[RootRead]
    #: Every one read for the conclusion, the files' with them.
    read: Sequence[RootRead] = ()
    #: The one the order of sources chose, when others gave way to it.
    kept: RootRead | None = None
    #: All that the metadata states, in the order of its sources.
    metadata: Sequence[Group] = ()
    #: The values passed over that name no licence.
    nameless: Sequence[RootRead] = ()
    concluded: RootLicence | None = None
    #: Whether the reader found a conflict, so concludes nothing.
    conflict: bool = False
    #: Whether the declared ones, and the one a caller concludes, disagree.
    disagree: bool = False


def _is_apart(read: RootRead, kept: RootRead | None) -> bool:
    """Whether *read* states or names a licence that *kept* does not; of the
    file or record of *kept*, not a term of it, nor one beside words that its
    reader could not tell apart from it (``MIT`` beside ``MIT or BSD``)."""
    if not (read.declares or read.is_value):
        return False
    if kept is None or place_of(side_of(read).claim) != place_of(side_of(kept).claim):
        return True
    if not kept.declares:
        return False
    return not names_a_term(kept.statement, read)


def _gave_way(found: Statements, standing: Licences) -> tuple[Licences, list[RootRead]]:
    """The licences of the metadata that gave way and that no other source
    declares; one that does stands, and the metadata agrees with it (ruled
    2026-12-24). And the values that name none, of those in a conflict."""
    passed = Licences()
    nameless: list[RootRead] = []
    sides = standing.sides.values()
    for reads, conflicts in found.metadata:
        left = [read for read in reads if not standing.agree(read)]
        none = [read for read in left if names_none(read, sides)]
        left = [read for read in left if read not in none]
        apart = [read for read in left if not is_said(read, sides)]
        if conflicts:
            nameless += none
        elif lists_the_terms(reads, sides):
            continue
        else:
            apart = [one for one in apart if _is_apart(one, found.kept)]
        for read in apart or (left if conflicts else ()):
            passed.add(read)
    return passed, nameless


def _words(value: str) -> str:
    """*value*, less what tells no two texts apart: letter case, spaces."""
    return same_words(value).casefold()


def _nameless(
    reads: Iterable[RootRead],
    standing: Iterable[Side] = (),
    held: Iterable[Side] = (),
) -> list[cm.Candidate]:
    """Each value of *reads*, as first written, shut out before any
    selection, one for all of the same :func:`_words`; not one the record
    *held* already, nor the name of a licence *standing*, less exact
    (``BSD``), which does not differ."""
    said = [side.statement for side in standing]
    there = {_words(str(side.claim.value)) for side in held}
    found: dict[str, cm.Candidate] = {}
    for read in reads:
        value = (read.statement.written or "").strip()
        words = _words(value)
        if words in ("", *there, *found) or any(is_name_of(value, one) for one in said):
            continue
        made = claim_candidate(
            cm.LICENSE_FIELD, side_of(read).claim, value, cm.PASSED_OVER
        )
        found[words] = replace(made, eligibility_rule=cm.ELIGIBILITY_NOT_COMPARABLE)
    return list(found.values())


def _values_of_none(found: Statements, standing: Collection[Side]) -> list[RootRead]:
    """Every value stated that names no licence, beside those *standing*."""
    values = (read for group in found.metadata for read in group.reads)
    return [*(v for v in values if names_none(v, standing)), *found.nameless]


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
    claim = claim_of_entry(licence.entry, CONCLUDED_KEY)
    if claim is None:
        argument = LICENCE_ARGUMENTS[CONCLUDED_KEY]
        claim = caller_claim(cm.LICENSE_FIELD, argument=argument)
    value = licence.value if key is None else key[1]
    return replace(claim, field=cm.LICENSE_FIELD, element=None, value=value)


def conflict_grade(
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


def _grades(standing: Collection[Side]) -> tuple[cm.Grade, ...]:
    """The grade of each pair of those *standing* that Pitloom can grade,
    by their places; none when they are too many."""
    if not are_graded(standing):
        return ()
    found: list[cm.Grade] = []
    for (i, left), (j, right) in combinations(enumerate(standing), 2):
        grade = conflict_grade(left.statement, right.statement)
        if grade is not None:
            found.append(cm.Grade((i, j), grade))
    return tuple(found)


def _is_own(statement: typed.LicenseStatement) -> bool:
    """Whether *statement* is one licence of its author's own, not spelt as
    a variant (``-only``), which differs from its twin."""
    said = statement.expression or ""
    if " " in said or variant_twins(said):
        return False
    return said.startswith("LicenseRef-")


def _has_a_grade(sides: Sequence[Side], grades: Sequence[cm.Grade]) -> bool:
    """Whether Pitloom can grade a pair of *sides*, whose *grades* are none
    when they are too many: they are then compared up to the first. Two
    licences of an author's own have no grade."""
    if are_graded(sides):
        return bool(grades)
    known = [side.statement for side in sides if not _is_own(side.statement)]
    own = [side.statement for side in sides if _is_own(side.statement)]
    pairs = chain(combinations(known, 2), product(known, own))
    return any(conflict_grade(*pair) is not None for pair in pairs)


def _why_none(
    found: Statements, conclusion: conclude.Conclusion, differ: bool
) -> str | None:
    """Why nothing is concluded: two that *differ*; one declared that names
    no licence Pitloom can compare; else what *conclusion* says, and
    ``not-combined`` where it has a licence, or finds a difference where there
    is none: several classifiers of one list, which does not say which
    apply. One licence beside a file's notice of another differs from it."""
    if differ:
        return cm.NO_CONCLUSION_DIFFERS
    if not all(read.declares for read in found.declared):
        return cm.NO_CONCLUSION_RELATION_UNKNOWN
    reason = conclusion.reason
    names = [read.licence.value for read in found.declared]
    several = len({licence_key(name) or name for name in names}) > 1
    if reason == conclude.NO_STATEMENT and several and found.disagree:
        # names of families, which no conclusion is made of
        reason = conclude.RELATION_UNKNOWN
    if reason is None or (several and reason in _OF_A_LIST and not found.disagree):
        reason = conclude.NOT_COMBINED
    return _NO_CONCLUSION[reason]


def _in_declared_slot(
    standing: Licences, chosen: Collection[tuple[str, str]]
) -> list[cm.Candidate]:
    """Those *standing* in the declared licence slot: ``selected`` when there
    is one and the order of sources chose it, else ``coexisting``. Each of
    *chosen*, those that order chose, has the rule."""
    alone = len(standing.sides) == 1 and bool(chosen)
    return [
        claim_candidate(
            cm.LICENSE_FIELD,
            replace(side.claim, rule=cm.RULE_SOURCE_ORDER)
            if key in chosen
            else side.claim,
            str(side.claim.value),
            cm.SELECTED if alone else cm.COEXISTING,
        )
        for key, side in standing.sides.items()
    ]


def _in_concluded_slot(claim: cm.Claim) -> cm.Candidate:
    slot = cm.LICENSE_CONCLUDED_SLOT
    return cm.Candidate(claim=claim, status=cm.SELECTED, slot=slot)


def _standing(found: Statements) -> Licences:
    """The licences declared, with each source that agrees with one."""
    standing = Licences()
    for read in found.declared:
        standing.add(read)
    stated = [read for group in found.metadata for read in group.reads]
    # a file's ``BSD`` beside a declared ``BSD`` is the same statement
    for read in (*stated, *found.nameless):
        standing.agree(read)
    return standing


def _passed_over(
    found: Statements,
    gave_way: Licences,
    beside: Iterable[cm.Claim],
    conclusion: conclude.Conclusion | None,
) -> tuple[list[cm.Candidate], bool]:
    """The licences that *gave_way*, and those a text only names
    (:func:`_named_only`), *beside* the claims that stand; of the texts
    that block the *conclusion*, when some do. Not what Pitloom detects in a
    text that is a candidate itself, which is no other source's; whether it
    left out one of those."""
    blocks = conclusion is not None and conclusion.reason == conclude.STATEMENT_BLOCKS
    only = conclusion.blocked_by if conclusion is not None and blocks else None
    passed = [
        claim_candidate(
            cm.LICENSE_FIELD, side.claim, str(side.claim.value), cm.PASSED_OVER
        )
        for side in gave_way.sides.values()
    ]
    values = [str(claim.value) for claim in beside]
    read = {one.source for one in found.read}
    others = (one for group in found.metadata for one in group.reads)
    texts = [*found.read, *(one for one in others if one.source not in read)]
    held = {same_words(one) for one in (*values, *(str(p.claim.value) for p in passed))}
    own = [one for one in texts if same_words(one.licence.value) in held]
    passed += _named_only((one for one in texts if one not in own), values, only)
    return passed, bool(_named_only(own, values, only))


def _chosen(
    kept: RootRead | None, standing: Licences
) -> tuple[set[tuple[str, str]], list[cm.Candidate]]:
    """Those *standing* that the order of sources chose, by *kept*; and *kept*
    itself when it is only a less exact name of one."""
    if kept is None:
        return set(), []
    chosen, by_name = standing.chosen_by(kept)
    return chosen, _nameless([kept]) if by_name else []


def licence_record(found: Statements) -> cm.ConflictRecord | None:
    """The conflict record of the licence of the package *found* is of, its
    candidates in the one order; ``None`` when its sources agree, none
    declares a licence, or all that gave way to a licence are values that name
    none (``Dual``). The element of each licence that stands (``ref``) is the
    writer's to add."""
    standing = _standing(found)
    gave_way, compared = _gave_way(found, standing)
    unread = bool(compared) and not any(read.declares for read in found.declared)
    chosen, named = _chosen(found.kept if gave_way.sides or unread else None, standing)
    sides = list(standing.sides.values())
    concluded = _concluded(found.concluded)
    beside = [side.claim for side in sides]
    conclusion = None
    if concluded is None:
        conclusion = conclude.conclude([read.statement for read in found.read])
    else:
        beside.append(concluded)
    passed, detected = _passed_over(found, gave_way, beside, conclusion)
    detected = detected and len(sides) > 1  # else no other source differs
    if not sides or not (passed or detected or found.disagree or unread):
        return None
    passed += named + _nameless(
        _values_of_none(found, sides), sides, [*sides, *gave_way.sides.values()]
    )
    candidates = _in_declared_slot(standing, chosen) + passed
    grades = _grades(sides)
    rules = [(cm.LICENSE_DECLARED_SLOT, cm.RULE_SOURCE_ORDER)] if chosen else []
    differ = bool(found.conflict and gave_way.sides) or (
        found.disagree and _has_a_grade(sides, grades)
    )
    if concluded is not None:
        candidates.append(_in_concluded_slot(concluded))
        if concluded.rule is not None:
            rules.append((cm.LICENSE_CONCLUDED_SLOT, concluded.rule))
    if len(candidates) < 2:
        return None
    return ordered_conflict(
        cm.ConflictRecord(
            field=cm.LICENSE_FIELD,
            candidates=tuple(candidates),
            grades=grades,
            rules=tuple(sorted(rules)),
            no_conclusion=(
                None if conclusion is None else _why_none(found, conclusion, differ)
            ),
        )
    )
