# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Typed claims written as provenance entries, by one of two printers.

An area whose output is flipped writes its claims in the claim form:
:func:`claim_entry` checks the claim and gives its claim string, marked
(:class:`~pitloom.core.claim.ClaimText`), which the encoders write under
``fields`` of a ``fields/2`` statement and on the ``Metadata
provenance/2:`` comment line; :func:`record_claim` writes it under the
claim's field; :func:`claims_entry` writes one or more claims of one field
and keeps them (a location of several keys, a field two files state), and
:func:`stand_in_mark` the mark of a stand-in value (no claim). An area
made output-neutral first (typed claims still
printed in today's strings, before the pull request that flips it) gives
:func:`legacy_claim_entry` a :class:`LegacyForm`, the parts of today's
string the claim's facets cannot give back (the old ``Method`` word, the
old ``Field`` text, the old ``Evidence`` level, a ``Note``, the old
``Source`` label and ``File`` where the claim names its source another
way): it checks
the claim and the legacy mapping's rows and composes today's string
through
:func:`~pitloom.core.provenance.provenance_source`,
:func:`~pitloom.core.provenance.provenance_segment` and
:func:`~pitloom.core.evidence.evidence_segment`;
:func:`record_legacy_claim` writes it. :func:`relabel_entry` rewrites the
source label of an entry of either form, and :func:`place_entry` names a
file read inside an archive or a repository as each form names it.

See also: :mod:`pitloom.core.claim` (the claim model and the legacy
mapping) and :mod:`pitloom.core.evidence` (:func:`record_fact`, whose
``entry`` takes a :func:`claim_entry` result).
"""

from __future__ import annotations

import dataclasses
import enum
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.claim import entry as ce
from pitloom.core.claim.technique_names import TECHNIQUE_MERKLE_ROOT
from pitloom.core.claim.text_edit import contained_claim_text
from pitloom.core.evidence import NOT_MEASURED, evidence_segment
from pitloom.core.internal_error import InternalError
from pitloom.core.provenance import provenance_segment, provenance_source

__all__ = [
    "NO_FIELD",
    "PLAIN_FORM",
    "LegacyForm",
    "LegacySource",
    "NoField",
    "claim_entry",
    "claims_entry",
    "legacy_claim_entry",
    "legacy_claim_source",
    "needs_source",
    "place_entry",
    "record_claim",
    "record_legacy_claim",
    "relabel_entry",
    "stand_in_entry",
    "stand_in_mark",
    "states_same_fact",
]


class NoField(enum.Enum):
    """The type of :data:`NO_FIELD`: a signal apart from every string, so an
    empty ``Field`` text (a key of length 0 read from a file) is still
    written."""

    NO_FIELD = "no Field segment"


#: :attr:`LegacyForm.field` for an entry written with no ``Field`` segment,
#: whatever the claim's location.
NO_FIELD: Final = NoField.NO_FIELD


@dataclass(frozen=True)
class LegacySource:
    """The old ``Source`` label and ``File`` of an entry whose claim names
    its source another way (a file of a repository, under today's one
    label for the whole host).

    Attributes:
        label: The old ``Source`` label, written in place of the claim's.
        file: The old ``File`` text, written in place of the claim's
            container; ``None`` for no ``File`` segment.
    """

    label: str
    file: str | None = None


@dataclass(frozen=True)
class LegacyForm:
    """The parts of today's entry a claim's facets do not give back.

    Attributes:
        method: The old ``Method`` word, written as given; ``None`` for no
            ``Method`` segment.
        field: The old ``Field`` text, written as given (an empty one too);
            ``None`` for the claim's location (no segment when it is
            ``None``), :data:`NO_FIELD` for no segment.
        evidence: The old ``Evidence`` level, with the claim's reason for
            ``not_measured``; ``None`` for no ``Evidence`` segment.
        note: The old ``Note`` text (``supersedes poetry.lock``), written
            as given; ``None`` for no ``Note`` segment.
        source: The old ``Source`` label and ``File``; ``None`` for the
            claim's label and container.
    """

    method: str | None = None
    field: str | NoField | None = None
    evidence: str | None = None
    note: str | None = None
    source: LegacySource | None = None


#: The form of an entry with no ``Method``, ``Evidence`` or ``Note``, and
#: the claim's location as its ``Field``.
PLAIN_FORM: Final = LegacyForm()


def _agrees(row: cm.LegacyMapping, claim: cm.Claim) -> bool:
    """Whether *claim* has every facet *row* sets (the class as the claim
    has it, ``read`` when unwritten)."""
    pairs = (
        (row.asserter, claim.asserter),
        (row.basis, claim.basis),
        (row.method_class, cm.effective_method(claim.asserter, claim.method)),
        (row.technique, claim.technique),
        (row.source_kind, claim.kind),
        (row.rule, claim.rule),
    )
    return all(want is None or want == got for want, got in pairs)


def states_same_fact(entry: dict[str, str], claim: cm.Claim) -> bool:
    """Whether *entry*, a parsed entry of today's form, and *claim* state
    one fact: the same source label, and the entry's ``Method`` and
    ``Evidence`` words (each when given) each with a legacy mapping row
    the claim agrees with (as :func:`legacy_claim_entry` checks a claim it
    prints). A location is not compared: the claim form drops a bracketed
    qualifier or a "how read" text (P-4)."""
    source = claim.source
    if source is None or entry.get("source") != source.label:
        return False
    for family, key in (("method", "method"), ("evidence", "evidence")):
        word = entry.get(key)
        if word is not None and not any(
            _agrees(row, claim) for row in cm.legacy_lookup(family, word)
        ):
            return False
    return True


def _checked_source(claim: cm.Claim, form: LegacyForm) -> cm.SourceRef:
    """*claim*'s source, once the claim breaks no rule and agrees with a
    legacy row of *form*'s ``Method`` and of its ``Evidence``.

    Raises:
        pitloom.core.internal_error.InternalError: It does not (every facet
            checked is a constant of the writer).
    """
    problems = cm.claim_problems(claim)
    if problems:
        codes = ", ".join(p.code for p in problems)
        raise InternalError(f"a claim written as a legacy entry breaks: {codes}")
    for family, legacy in (("method", form.method), ("evidence", form.evidence)):
        rows = () if legacy is None else cm.legacy_lookup(family, legacy)
        if legacy is not None and not any(_agrees(row, claim) for row in rows):
            raise InternalError(f"a claim's facets fit no legacy {family} {legacy!r}")
    if claim.reason is not None and form.evidence != NOT_MEASURED:
        raise InternalError("a claim's reason needs the legacy evidence not_measured")
    if claim.source is None:
        raise InternalError("a legacy entry needs a claim with a source")
    return claim.source


def legacy_claim_source(claim: cm.Claim, form: LegacyForm) -> cm.SourceRef:
    """*claim*'s source, once the claim is checked as
    :func:`legacy_claim_entry` checks one it prints: for a printer of
    today's form that composes its own segments
    (:mod:`pitloom.core.legacy_licence_entry`).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`legacy_claim_entry`.
    """
    return _checked_source(claim, form)


def _field_text(source: cm.SourceRef, form: LegacyForm) -> str | None:
    """The ``Field`` text of the entry (a location of several keys joined
    by ``", "``), ``None`` for no segment."""
    if form.field is NO_FIELD:
        return None
    if form.field is None:
        return cm.location_text(source.location)
    return form.field


def legacy_claim_entry(claim: cm.Claim, form: LegacyForm) -> str:
    """*claim* as today's provenance entry: ``Source`` (the label as read,
    sanitised), ``File`` (the container), both *form*'s when it gives a
    :class:`LegacySource`, ``Package`` (the claim's
    package), ``Field``, ``Method``, ``Value`` (the claim's value),
    ``Note`` (*form*'s), then ``Evidence`` with ``Reason``, each present as
    *form* and the claim give it.

    Raises:
        pitloom.core.internal_error.InternalError: The claim breaks a rule
            of :func:`pitloom.core.claim.claim_problems`, or a facet it has
            differs from every legacy row of *form*'s ``Method`` or
            ``Evidence`` (a row is compared on the facets it sets), or it
            has a reason without ``not_measured``, or no source.
    """
    source = _checked_source(claim, form)
    if form.source is None:
        entry = provenance_source(source.label, file=source.container)
    else:
        entry = provenance_source(form.source.label, file=form.source.file)
    if claim.package is not None:
        entry = provenance_segment(entry, "Package", claim.package)
    field = _field_text(source, form)
    if field is not None:
        entry = provenance_segment(entry, "Field", field)
    if form.method is not None:
        entry = provenance_segment(entry, "Method", form.method)
    if claim.value is not None:
        entry = provenance_segment(entry, "Value", claim.value)
    if form.note is not None:
        entry = provenance_segment(entry, "Note", form.note)
    if form.evidence is not None:
        entry = f"{entry} | {evidence_segment(form.evidence, claim.reason)}"
    return entry


def record_legacy_claim(
    provenance: dict[str, str], claim: cm.Claim, form: LegacyForm
) -> None:
    """Write *claim* in *provenance* under its field, as
    :func:`legacy_claim_entry` gives it, replacing what was there.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`legacy_claim_entry`.
    """
    provenance[claim.field] = legacy_claim_entry(claim, form)


def needs_source(claim: cm.Claim) -> bool:
    """Whether an entry of *claim* must name its source. Two need none: a
    Merkle root of an element's own files, and a licence concluded from the
    element's statements (it names the ``Rule`` that decided)."""
    concluded = claim.method == cm.SYNTHESIZED and claim.rule is not None
    return not (concluded or claim.technique == TECHNIQUE_MERKLE_ROOT)


def _checked(claim: cm.Claim) -> cm.Claim:
    """*claim*, once it breaks no rule and has a source where it needs one
    (:func:`needs_source`).

    Raises:
        pitloom.core.internal_error.InternalError: It does not (every
            facet checked is a constant of the writer).
    """
    problems = cm.claim_problems(claim)
    if problems:
        codes = ", ".join(p.code for p in problems)
        raise InternalError(f"a claim written as an entry breaks: {codes}")
    if claim.source is None and needs_source(claim):
        raise InternalError("a claim entry needs a claim with a source")
    return claim


def claim_entry(claim: cm.Claim) -> cm.ClaimText:
    """*claim* as its provenance entry in the claim form: its claim string,
    marked (:func:`pitloom.core.claim.claim_text`).

    Raises:
        pitloom.core.internal_error.InternalError: The claim breaks a rule
            of :func:`pitloom.core.claim.claim_problems`, or has no source
            (every facet checked is a constant of the writer).
    """
    return cm.claim_text(_checked(claim))


def claims_entry(*claims: cm.Claim, held: Iterable[cm.Claim] = ()) -> ce.ClaimEntry:
    """*claims*, one or more of one field (two files that each state a
    part of it, or the parts of a table), as one provenance entry in the
    claim form that keeps them (:class:`pitloom.core.claim.ClaimEntry`):
    its JSON record is each claim's, a list for several. *held*: the claims
    the field's entry has already, before them and as they are: one a library
    caller wrote by hand may break a rule, which is no fault of Pitloom's.

    Raises:
        pitloom.core.internal_error.InternalError: There is none, or one of
            *claims* breaks a rule of
            :func:`pitloom.core.claim.claim_problems` or has no source.
    """
    found = (*held, *(_checked(claim) for claim in claims))
    if not found:
        raise InternalError("a claims entry needs a claim")
    return ce.ClaimEntry.of(found)


def record_claim(provenance: dict[str, str], claim: cm.Claim) -> None:
    """Write *claim* in *provenance* under its field, as
    :func:`claim_entry` gives it, replacing what was there. A fact ranked
    against an entry already held goes through
    :func:`pitloom.core.evidence.record_fact` with ``entry=claim_entry(...)``
    instead.

    Raises:
        pitloom.core.internal_error.InternalError: As :func:`claim_entry`.
    """
    provenance[claim.field] = claim_entry(claim)


def stand_in_entry(stand_in: cm.StandIn, label: str) -> str:
    """*stand_in*, no claim, as today's entry: ``Source: <label> | Method:
    <the old word of its technique>`` (``synthetic environment root``), for
    an area not yet flipped.

    Raises:
        pitloom.core.internal_error.InternalError: Its technique has not
            exactly one old word in the registry.
    """
    entry = cm.TECHNIQUES_BY_NAME.get(stand_in.technique)
    if entry is None or len(entry.was) != 1:
        raise InternalError(f"a stand-in with no one old word: {stand_in.technique}")
    return provenance_segment(provenance_source(label), "Method", entry.was[0])


def stand_in_mark(stand_in: cm.StandIn) -> ce.StandInText:
    """The mark of *stand_in*, no claim, held under its field: written in
    the ``stand_in`` map of a ``fields/2`` statement
    (:class:`pitloom.core.claim.StandInText`)."""
    return ce.stand_in_text(stand_in)


def relabel_entry(
    entry: str, old: str, new: str, own: cm.SourceRef | None = None
) -> str:
    """*entry* with its source label *old* written as *new*: a claim string
    (:class:`pitloom.core.claim.ClaimText`) through
    :func:`pitloom.core.claim.relabel_claim_text` (as *own* names the
    file, label and ``Listed``, when given), a string of today's form
    when it is ``Source: <old>`` exactly or starts with it and ``" |"``.
    Any other entry comes back unchanged: text inside a value that looks
    like the label is never touched."""
    if isinstance(entry, cm.ClaimText):
        if own is not None:
            return cm.relabel_claim_text(entry, old, own.label, own.listed)
        return cm.relabel_claim_text(entry, old, new)
    copied = provenance_source(old)
    if entry == copied or entry.startswith(copied + " |"):
        return provenance_source(new) + entry[len(copied) :]
    return entry


def place_entry(
    entry: str,
    old: str,
    name: str,
    inside: cm.SourceRef | None,
    own: cm.SourceRef | None = None,
) -> str:
    """*entry* of a file read under the label *old*, named as its form
    names a file: a claim string by *inside* (its path inside what holds
    it as the label, that as the ``Container``), else by *own* (a file on
    disk: its NFC name and its ``Listed``), else by *name*; an entry of
    today's form by *name*, the file's own (:func:`relabel_entry`). An
    entry that keeps its claims (:class:`pitloom.core.claim.ClaimEntry`)
    keeps them, each of *old* named so."""
    if isinstance(entry, ce.ClaimEntry):
        target = inside or own or cm.SourceRef(label=name)
        return ce.ClaimEntry.of(tuple(_placed(c, old, target) for c in entry.claims))
    if inside is None or not isinstance(entry, cm.ClaimText):
        return relabel_entry(entry, old, name, own)
    moved = cm.relabel_claim_text(entry, old, inside.label)
    if inside.container is None:
        return moved
    return contained_claim_text(moved, inside.label, inside.container)


def _placed(claim: cm.Claim, old: str, target: cm.SourceRef) -> cm.Claim:
    """*claim*, its source named by *target*'s label (and container, when
    it has one) when its label is *old*; else *claim* itself."""
    source = claim.source
    if source is None or source.label != old:
        return claim
    container = source.container
    if target.container is not None:
        container = target.container
    moved = dataclasses.replace(
        source, label=target.label, container=container, listed=target.listed
    )
    return dataclasses.replace(claim, source=moved)
