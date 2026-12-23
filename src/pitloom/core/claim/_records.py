# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The records of the claim model, typed by its vocabularies.

:class:`Claim` is one value recorded for one field of one element, with
its facets (the "Keys" of the design's README); :class:`SourceRef`,
:class:`ChangeSteps` and :class:`Agreeing` are parts of it.
:class:`StandIn` is a value Pitloom makes where a format requires one and
no source gives it: no claim.
:class:`SourceOutcome` is what happened when Pitloom went to one source.
:class:`ConflictRecord`, with :class:`Candidate` and :class:`Grade`, is
the record of several claims for one field.

In every record ``None`` means "not written" and an empty tuple "none
given": ``method=None`` is distinct from ``method="read"``. The records
hold values only; the checks, the defaults and the string form are in
the sibling modules.

The writers of content facts build a :class:`Claim` and its
:class:`SourceRef` (written through :mod:`pitloom.core.legacy_entry`,
the content facts in the claim form), and the parser of a claim string
builds them for its readers; the model scanner builds a
:class:`SourceOutcome` for a model file it did not read
(:mod:`pitloom.core.claim._outcome`, its string); nothing Pitloom runs
builds the other records yet.

See also: :mod:`pitloom.core.claim._vocab` (the vocabularies),
:mod:`pitloom.core.claim._check`, :mod:`pitloom.core.claim._defaults`,
:mod:`pitloom.core.claim._string`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pitloom.core.claim._vocab import (
    ELIGIBILITY_RULES,
    LICENSE_FIELD,
    Asserter,
    Basis,
    CandidateStatus,
    ChangeKind,
    ConflictGrade,
    MethodClass,
    SourceKind,
    StandInTechnique,
)
from pitloom.core.claim._vocab_outcome import Outcome
from pitloom.core.internal_error import InternalError

__all__ = [
    "Agreeing",
    "Candidate",
    "ChangeSteps",
    "Claim",
    "ConflictRecord",
    "Grade",
    "SourceOutcome",
    "SourceRef",
    "StandIn",
]


@dataclass(frozen=True, kw_only=True)
class SourceRef:
    """Where Pitloom read a value: *label* (key ``Source``), its *kind*
    (``Kind``), *location* inside it (``Location``) and the *container*
    that holds it (``Container``: an archive, repository or directory).
    *listed* (``Listed``) is the name of a file on disk as its directory
    lists it, set only when it differs from *label*, its NFC form
    (:func:`pitloom.core.source_path.source_names`); never the name of an
    archive member, a URL or a label the caller gave.

    A value read from several keys of one file has the keys read, in the
    order read, as a tuple *location* (``source.md``, rule 4): a list in
    the record, joined by ``", "`` in the string
    (:func:`~pitloom.core.claim._source_keys.location_text`).
    One key stays a string."""

    label: str
    kind: SourceKind | None = None
    location: str | tuple[str, ...] | None = None
    container: str | None = None
    listed: str | None = None

    def one_location(self) -> str | None:
        """:attr:`location` of one address, for a writer that takes one key.

        Raises:
            pitloom.core.internal_error.InternalError: It is several keys.
        """
        if isinstance(self.location, tuple):
            raise InternalError("a location of several keys where one is read")
        return self.location


@dataclass(frozen=True, kw_only=True)
class ChangeSteps:
    """How a recorded value differs from what was written: *written*, the
    value as written (``Written``); *kinds*, the step kinds in the order
    applied (``Change``); *tool*, the tool and version that applied a
    ``respelled`` or ``expanded`` step (``Tool``, one key with
    :attr:`Claim.tool` in the string). One with neither *written* nor a
    kind is never made (:attr:`Claim.change` is then ``None``): it writes
    no ``Written`` and no ``Change``, and the checks report it (R13)."""

    written: str | None = None
    kinds: tuple[ChangeKind, ...] = ()
    tool: str | None = None


@dataclass(frozen=True, kw_only=True)
class Agreeing:
    """One source that gave the same value as the claim that stands, with
    the key names of a claim record: *source* (its label), *kind*,
    *asserter* and *basis*, and where the source's value was matched
    *method*, *technique* and *tool*. The claim string writes the label
    alone (``Agrees``); the record holds every facet set."""

    source: str
    kind: SourceKind | None = None
    asserter: Asserter | None = None
    basis: Basis | None = None
    method: MethodClass | None = None
    technique: str | None = None
    tool: str | None = None


@dataclass(frozen=True, kw_only=True)
# pylint: disable-next=too-many-instance-attributes
class Claim:
    """One value recorded for one *field* of one *element*.

    *field* and *element* (an SPDX id, or ``None`` when not known yet)
    say what the claim is about and are not written in the claim string.
    The other fields are its keys: *source* (``Source``, ``Kind``,
    ``Location``, ``Container``; ``None`` for a claim with no source),
    *package* (``Package``), *asserter*, *method* (the class), *technique*,
    *tool*, *reference* (``Reference``: what identifies the reference set
    of a ``matched`` value, when it ships apart from the tool and the
    format has no property for it), *basis*, *agrees* (``Agrees``: each
    source that gave the same value, none for a claim nothing agreed
    with), *reason* (a reason
    value, checked against the registry), *budget*, *count*, *change*
    (``Written``, ``Change`` and the step's ``Tool``), *superseded*
    (``Superseded``), *rule* (a selection or conclusion rule, checked
    against the registry), *value*, *note*; for a licence only,
    *resolutions* and *expansions*, the values of ``Resolution-<n>`` and
    ``Expansion-<n>`` in the order of *n* from 1."""

    field: str
    element: str | None = None
    source: SourceRef | None = None
    package: str | None = None
    asserter: Asserter | None = None
    method: MethodClass | None = None
    technique: str | None = None
    tool: str | None = None
    reference: str | None = None
    basis: Basis | None = None
    reason: str | None = None
    budget: str | None = None
    count: str | None = None
    change: ChangeSteps | None = None
    superseded: str | None = None
    rule: str | None = None
    value: str | None = None
    note: str | None = None
    resolutions: tuple[str, ...] = ()
    expansions: tuple[str, ...] = ()
    agrees: tuple[Agreeing, ...] = ()

    @property
    def kind(self) -> SourceKind | None:
        """The source's kind, or ``None`` when there is no source or no
        kind is written."""
        return None if self.source is None else self.source.kind


@dataclass(frozen=True, kw_only=True)
class StandIn:
    """A value Pitloom writes where a format requires one and no source
    gives it: no claim, so no asserter, basis or source; marked by its
    ``stand-in-`` *technique*. *field* and *element* as for
    :class:`Claim`; *value*, the stand-in written (``unknown``)."""

    field: str
    technique: StandInTechnique
    value: str
    element: str | None = None


@dataclass(frozen=True, kw_only=True)
class SourceOutcome:
    """What happened when Pitloom went to one *source* for an *element*:
    the *outcome* and, for one that is recorded other than ``used``, the
    *reason* (a reason value, checked against the registry), and a *note*
    (free text, key ``Note``)."""

    source: SourceRef
    outcome: Outcome
    reason: str | None = None
    note: str | None = None
    element: str | None = None


@dataclass(frozen=True, kw_only=True, init=False)
class Candidate:
    """One candidate of a conflict record: its *claim*, whole, with a
    value, and what the record says of it. The claim's ``field`` is the
    record's and its ``element`` ``None`` (:attr:`ConflictRecord.element`
    names it); its ``rule`` and ``reason`` are the claim's own: the rule by
    which its value was arrived at (``variant-default``), the no-claim
    reason of the source that named it (``near-miss``).

    The candidate's own: its *status*; the *slot* it fills (``None``: no
    slot, so ``passed-over``); *ref*, the spdxId of the element that holds
    the value; *value_type* (``version``, ``specifier``); *fragment*, the
    fragment file a candidate of a record the merge makes came from (the
    source's own container stays in the claim); *eligibility_rule*, the rule
    that shut it out before any selection (``not-comparable``). The rule of
    a slot is in :attr:`ConflictRecord.rules`. Each is a key of the
    statement, flat beside the claim's.

    *flat* is the call of ``pitloom.extract._license_claims_conflict`` only,
    until it passes *claim*: the facets of a licence claim in place of the
    claim, an eligibility rule under ``rule``."""

    claim: Claim
    status: CandidateStatus
    slot: str | None = None
    ref: str | None = None
    value_type: str | None = None
    fragment: str | None = None
    eligibility_rule: str | None = None

    # pylint: disable-next=too-many-arguments
    def __init__(
        self,
        *,
        status: CandidateStatus,
        claim: Claim | None = None,
        slot: str | None = None,
        ref: str | None = None,
        value_type: str | None = None,
        fragment: str | None = None,
        eligibility_rule: str | None = None,
        **flat: Any,
    ) -> None:
        if claim is None:
            if flat.get("rule") in ELIGIBILITY_RULES:
                eligibility_rule = flat.pop("rule")
            claim = Claim(field=LICENSE_FIELD, **flat)
        elif flat:
            raise InternalError(f"a claim and its facets: {sorted(flat)}")
        own = {
            "claim": claim,
            "status": status,
            "slot": slot,
            "ref": ref,
            "value_type": value_type,
            "fragment": fragment,
            "eligibility_rule": eligibility_rule,
        }
        for name, value in own.items():
            object.__setattr__(self, name, value)


@dataclass(frozen=True)
class Grade:
    """The *grade* of one *pair* of candidates, each named by its place in
    :attr:`ConflictRecord.candidates`."""

    pair: tuple[int, int]
    grade: ConflictGrade


@dataclass(frozen=True, kw_only=True)
class ConflictRecord:
    """The record of several claims for one *field* of one *element*:
    every *candidate*, the *grades* of the pairs Pitloom graded, the
    *rules* of each slot as ``(slot, rule)`` pairs (the map ``rule`` of
    the statement), and *no_conclusion*, the conflict record's own key for
    why nothing is concluded (not a ``Reason``). A slot is named by
    Pitloom's own word: the field name for a field with one slot,
    :data:`~pitloom.core.claim._vocab.DECLARED_LICENSE_SLOT` and
    :data:`~pitloom.core.claim._vocab.CONCLUDED_LICENSE_SLOT` for a
    licence. *schema* and *kind* are the Annotation's. The statement keys
    are singular (``candidate``, ``grade``, ``rule``:
    :mod:`pitloom.core.claim._conflict_json`)."""

    field: str
    candidates: tuple[Candidate, ...]
    element: str | None = None
    grades: tuple[Grade, ...] = ()
    rules: tuple[tuple[str, str], ...] = ()
    no_conclusion: str | None = None
    schema: str | None = None
    kind: str | None = None
