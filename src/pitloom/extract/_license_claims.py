# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence statement read alone as a record of the claim model.

:func:`statement_claims` turns one licence statement read alone
(:class:`~pitloom.extract._license_statement.LicenseStatement`) into the
``originator`` claim of the licence it declares (or of the family of
licences it names, ``BSD License``), or, when it declares
none, a source outcome ``inconclusive`` (read, no claim) with its reason.
A read value carries the steps LicenseID took from what was written, from
the reading the statement holds (no second lookup).

Every typed value is mapped to a constant of the vocabularies. A typed
value with no constant is never dropped silently nor forced into one: it
is listed in :data:`UNMAPPED` and reported, each time it is met, in
:attr:`ClaimRecords.unmapped`.

The policy of where an outcome is recorded (always for a file of the
root, for a dependency only when the file acted) is the caller's: these
functions give one for every statement. :func:`conclusion_claims` gives the
records of the statements of one element with the ``sbom-tool`` claim of the
licence concluded from them.

See also: :mod:`pitloom.extract._license_root_record` (the conflict record
of the statements of one package),
:mod:`pitloom.extract._license_change` (the change facets),
:mod:`pitloom.extract._license_entries` (the claims of today's writers),
:mod:`pitloom.core.claim` (the vocabularies and records) and
:mod:`pitloom.extract._license_statement` (the typed result read here).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from typing import Final, NamedTuple

from pitloom.core import claim as vocab
from pitloom.core.claim import (
    Claim,
    MethodClass,
    SourceOutcome,
    SourceRef,
)
from pitloom.core.internal_error import InternalError
from pitloom.core.project import project_relative_or_fallback
from pitloom.extract import _license_conclude as conclude
from pitloom.extract import _license_rules as rules
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_change import value_change
from pitloom.extract._license_notice import is_licence_file_name
from pitloom.extract._license_relation import statement_family
from pitloom.extract._licenseid_tool import licenseid_tool


class Unmapped(NamedTuple):
    """A typed value with no constant in the vocabularies: *what* names
    the typed vocabulary or the fact missing, *value* the typed value, and
    *label* the statement it came from, when one did."""

    what: str
    value: str
    label: str | None = None


class ClaimRecords(NamedTuple):
    """The records of a statement, or of the statements of one element:
    the *claims* (each declared licence, then the one concluded), the
    *outcomes* of the sources read that gave no claim, and every typed
    value met with no constant (*unmapped*)."""

    claims: tuple[Claim, ...] = ()
    outcomes: tuple[SourceOutcome, ...] = ()
    unmapped: tuple[Unmapped, ...] = ()


#: How a statement was read, as a method class: ``read`` is the default
#: and never written (method.md), so ``None``.
_METHODS: Final[Mapping[str, MethodClass | None]] = MappingProxyType(
    {typed.READ: None, typed.MATCHED: vocab.MATCHED}
)

#: The reason of a statement read that declares none and names licences;
#: its values are :data:`pitloom.core.claim.NAMING_NO_CLAIM_REASONS`.
NAMING_REASONS: Final[Mapping[str, str]] = MappingProxyType(
    {
        typed.NOTICE: vocab.NO_CLAIM_PARTIAL_NOTICE,
        typed.TIE: vocab.NO_CLAIM_TIE_UNBROKEN,
        typed.NEAR_MISS: vocab.NO_CLAIM_NEAR_MISS,
        typed.SEVERAL_TEXTS: vocab.NO_CLAIM_SEVERAL_TEXTS,
    }
)

#: The rule of a conclusion, as a constant of the conclusion rules.
_CONCLUSION_RULES: Final[Mapping[str, str]] = MappingProxyType(
    {
        rules.VARIANT_DEFAULT: vocab.CONCLUSION_VARIANT_DEFAULT,
        conclude.NARROWED: vocab.CONCLUSION_NARROWED,
        rules.TEXT_VARIANT: vocab.CONCLUSION_TEXT_VARIANT,
        rules.STATED_TWIN: vocab.CONCLUSION_STATED_TWIN,
        rules.STATED_TIE: vocab.CONCLUSION_STATED_TIE,
        rules.STATED_AGREES: vocab.CONCLUSION_STATED_AGREES,
        conclude.STATEMENTS_AGREE: vocab.CONCLUSION_STATEMENTS_AGREE,
        conclude.SOLE_STATEMENT: vocab.CONCLUSION_SOLE_STATEMENT,
    }
)

#: Every typed value with no constant. A statement not read (blank, a
#: placeholder, a database that cannot be used) and a licence file that
#: matches nothing (a custom text, not built) give no record.
UNMAPPED: Final[tuple[Unmapped, ...]] = (
    Unmapped("outcome", typed.NOT_READ),
    Unmapped("licence-file-outcome", typed.NO_MATCH),
)


def statement_source(statement: typed.LicenseStatement) -> SourceRef:
    """The source of *statement* when the caller names none: a file by its
    path, ``package-file``; a value by its label, with no kind (the
    statement does not say which file holds it). The path is written in
    POSIX form, and by its name alone when it is absolute: a label never
    differs between machines or operating systems."""
    if statement.path is not None:
        path = Path(statement.path)
        label = project_relative_or_fallback(path.as_posix(), path.name)
        return SourceRef(label=label, kind=vocab.KIND_PACKAGE_FILE)
    return SourceRef(label=statement.label)


def statement_facets(
    statement: typed.LicenseStatement, source: SourceRef, value: str, tool: str
) -> Claim:
    """The ``originator`` claim of *value*, read or matched from *source*
    as *statement* was: a match of the element's own text is ``declared``
    too, with its technique and *tool*."""
    method = _METHODS[statement.method]
    matched = method == vocab.MATCHED
    return Claim(
        field=vocab.LICENSE_FIELD,
        source=source,
        asserter=vocab.ORIGINATOR,
        method=method,
        technique=vocab.TECHNIQUE_LICENSE_TEXT if matched else None,
        tool=tool if matched else None,
        basis=vocab.DECLARED,
        value=value,
    )


def _change(
    claim: Claim, statement: typed.LicenseStatement, tool: str | None
) -> tuple[Claim, tuple[Unmapped, ...]]:
    """*claim*, the read value of *statement*, with the steps LicenseID
    took from the value as written, by *tool* (the resolver's own when
    ``None``): from the reading the statement carries, the answer that
    made the value. A written value with no reading is reported, with the
    statement's label, when it differs from the value."""
    value, written = str(claim.value), str(statement.written)
    if statement.resolution is None:
        if written == value:
            return claim, ()
        return claim, (Unmapped("change", written, statement.label),)
    changed = value_change(written, value, statement.resolution, tool)
    return replace(claim, **changed._asdict()), ()


def _no_claim(statement: typed.LicenseStatement) -> Unmapped | str:
    """The reason of *statement*, read with no licence declared; the typed
    value reported when it has none."""
    outcome = statement.outcome
    if outcome in NAMING_REASONS:
        return NAMING_REASONS[outcome]
    if outcome == typed.NO_MATCH:
        if statement.path is None:
            return vocab.NO_CLAIM_NAMES_NO_LICENSE
        if not is_licence_file_name(statement.path):
            return vocab.NO_CLAIM_NO_MATCH
        return Unmapped("licence-file-outcome", outcome, statement.label)
    return Unmapped("outcome", outcome, statement.label)


def statement_claims(
    statement: typed.LicenseStatement,
    *,
    source: SourceRef | None = None,
    tool: str | None = None,
    element: str | None = None,
) -> ClaimRecords:
    """The records of *statement*, about *element*: the ``originator``
    claim of the licence it declares, or of the family it names
    (:func:`~pitloom.extract._license_relation.statement_family`), or the
    outcome ``inconclusive`` with its reason when it does neither.
    *source* is where it was read (:func:`statement_source` when ``None``:
    a value's kind is then reported missing); *tool* the one ``Tool`` of
    its match and change steps (when ``None``: :func:`licenseid_tool` for
    a match, the resolver's own for a change)."""
    unmapped: tuple[Unmapped, ...] = ()
    if source is None:
        source = statement_source(statement)
        if source.kind is None:
            unmapped = (Unmapped("source-kind", statement.label, statement.label),)
    expression = statement.expression or statement_family(statement)
    if expression is not None:
        claim = statement_facets(
            statement, source, expression, tool or licenseid_tool()
        )
        claim = replace(claim, element=element)
        if claim.method is None and statement.written is not None:
            claim, more = _change(claim, statement, tool)
            unmapped += more
        return ClaimRecords(claims=(claim,), unmapped=unmapped)
    reason = _no_claim(statement)
    if isinstance(reason, Unmapped):
        return ClaimRecords(unmapped=(*unmapped, reason))
    outcome = SourceOutcome(
        source=source, outcome=vocab.OUTCOME_INCONCLUSIVE, reason=reason
    )
    outcome = replace(outcome, element=element)
    return ClaimRecords(outcomes=(outcome,), unmapped=unmapped)


def _concluded_claim(
    conclusion: conclude.Conclusion, element: str | None
) -> tuple[Claim | None, tuple[Unmapped, ...]]:
    """The ``sbom-tool`` claim of the licence concluded, composed from the
    originator's statements, with its rule; ``None`` when none is."""
    if conclusion.expression is None:
        return None, ()
    rule = _CONCLUSION_RULES.get(str(conclusion.rule))
    unmapped = () if rule is not None else (Unmapped("rule", str(conclusion.rule)),)
    claim = Claim(
        field=vocab.LICENSE_FIELD,
        element=element,
        asserter=vocab.SBOM_TOOL,
        method=vocab.SYNTHESIZED,
        basis=vocab.INFERRED,
        rule=rule,
        value=conclusion.expression,
    )
    return claim, unmapped


def conclusion_claims(
    statements: Sequence[typed.LicenseStatement],
    conclusion: conclude.Conclusion,
    *,
    sources: Sequence[SourceRef] | None = None,
    tool: str | None = None,
    element: str | None = None,
) -> ClaimRecords:
    """The records of the *statements* of one *element* and of their
    *conclusion* (:func:`~pitloom.extract._license_conclude.conclude` of
    them): each statement's (:func:`statement_claims`), the concluded claim
    last. *sources*, one per statement, and *tool* as for
    :func:`statement_claims`.

    Raises:
        pitloom.core.internal_error.InternalError: *sources* is not one
            per statement.
    """
    if sources is not None and len(sources) != len(statements):
        raise InternalError("licence claims: one source per statement expected")
    refs: Sequence[SourceRef | None] = sources or [None] * len(statements)
    parts = [
        statement_claims(s, source=r, tool=tool, element=element)
        for s, r in zip(statements, refs, strict=True)
    ]
    concluded, unmapped = _concluded_claim(conclusion, element)
    claims = tuple(c for p in parts for c in p.claims)
    return ClaimRecords(
        claims=claims + ((concluded,) if concluded is not None else ()),
        outcomes=tuple(o for p in parts for o in p.outcomes),
        unmapped=(*(u for p in parts for u in p.unmapped), *unmapped),
    )


__all__ = [
    "NAMING_REASONS",
    "UNMAPPED",
    "ClaimRecords",
    "Unmapped",
    "conclusion_claims",
    "licenseid_tool",
    "statement_claims",
    "statement_facets",
    "statement_source",
]
