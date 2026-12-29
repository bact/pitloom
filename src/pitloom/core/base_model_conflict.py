# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""The conflicts of a model's base models and of its relation to each: the
typed record of what became of the statements held
(:mod:`pitloom.core.base_model_statements`).

:func:`base_model_conflicts` derives each record once, when every source is
met, from what the SBOM links by: the fold of the model's base models
(:func:`~pitloom.core.base_models.model_bases`) and the relations of each
(:func:`~pitloom.core.base_models.base_relations`). So a record never says
of a base model what its relationship does not.

See also: :mod:`pitloom.assemble.spdx3._ai_conflicts` (which writes them)
and :mod:`pitloom.core.claim.conflict` (the record).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import replace
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_agrees
from pitloom.core.base_model_display import (
    BaseDetail,
    base_identity,
    same_base,
    statement_is_own,
)
from pitloom.core.base_model_key import base_model_identity
from pitloom.core.base_model_statements import (
    BaseStatement,
    settled_claims,
)
from pitloom.core.base_model_words import base_strength
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    RELATION_CONVERTED,
    ModelBases,
    base_relations,
    model_bases,
    stated_base_models,
)
from pitloom.core.claim.conflict import candidate_text
from pitloom.core.field_conflict import agreeing_of, broken_rules, claim_candidate
from pitloom.core.invalid_claim import given_claims
from pitloom.core.invocation import caller_claim
from pitloom.core.model_name_cap import cap_model_name
from pitloom.core.value_strength import Strength
from pitloom.log_masking import masked_text
from pitloom.messages import emit
from pitloom.messages.model_fields import MODEL_FIELD_INVALID_BASE_MODEL_RECORD

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = ["BaseConflicts", "base_model_conflicts"]

log = logging.getLogger(__name__)

#: The value and the ``value_type`` of the candidate whose source states
#: that there is no base model: an empty list, which no base model's text
#: is taken for.
EMPTY_LIST: Final = "[]"
EMPTY_LIST_TYPE: Final = "empty-list"
#: The rule by which a statement that there is no base model gave way to a
#: base model another source states.
RULE_NONE_GAVE_WAY: Final = cm.RULE_STRENGTH
#: The ``Note`` of such a statement, and of one naming the model itself.
NONE_NOTE: Final = "states that there is no base model, beside a linked one"
OWN_BASE_NOTE: Final = "names the model itself, never its own base model"
#: What the ``Note`` of a candidate says that another *rule* passed over
#: than the one the record names for its field.
PASSED_NOTE: Final = "passed over by {rule}"
#: The ``Note`` of a source's base model that a library caller's list leaves
#: out, where each base model that stands has the source's own claim: nothing
#: else of the record says who passed it over.
LEFT_OUT_NOTE: Final = "left out by the library caller"
#: What the ``Note`` of the ``base_model_relation`` entry says of the
#: relations tags state of a base model the model does not link to: no
#: relationship has them, so they are in no record.
UNLINKED_NOTE: Final = "{words} of the base model {base}, which is not linked"


def _noted(claim: cm.Claim, note: str) -> cm.Claim:
    """*claim* with *note* after the ``Note`` it has."""
    return replace(claim, note=f"{claim.note}, {note}" if claim.note else note)


def _named(base: str) -> str:
    """The base model *base* (or a word of relation) as a ``Note`` names it: the
    credential of a URL
    masked, as the check of an SBOM's values reads none in the words of a
    note, and cut as a model's name is
    (:func:`~pitloom.core.model_name_cap.cap_model_name`)."""
    return cap_model_name(masked_text(base))


def _bare(claim: cm.Claim) -> cm.Claim:
    """What tells *claim* from another of the same value: not the ``Note``
    of a comparison, the ``Change`` that says a list was cut at it, nor
    who agrees."""
    return replace(claim, value=None, note=None, change=None, agrees=())


class _Standing:
    """The statement *text* by *claim*, which stands in the SBOM, and the
    others that name the same (:meth:`add`)."""

    def __init__(self, text: str, claim: cm.Claim, file: str) -> None:
        self.text = text
        self.file = file
        self._claim = claim
        self._compared: str | None = None
        self._agrees: list[cm.Agreeing] = []
        self.agree(claim.agrees)

    def add(self, text: str, claim: cm.Claim) -> None:
        """Add the statement *text* by *claim*: itself, with the ``Note`` a
        comparison gave it, or a source that agrees."""
        if text == self.text and _bare(claim) == _bare(self._claim):
            self._compared = self._compared or claim.note
        else:
            self.agree(agreeing_of(claim))
        self.agree(claim.agrees)

    def agree(self, others: Iterable[cm.Agreeing]) -> None:
        """Add *others* to those that agree, each listed once."""
        self._agrees += [one for one in others if one not in self._agrees]

    @property
    def claim(self) -> cm.Claim:
        """The claim, with those that agree and break no rule (one that does
        is left out, :func:`~pitloom.core.agrees_left_out.kept_agrees`): with
        none, also with the ``Note`` of the comparison (that one source alone
        states it)."""
        claim = replace(self._claim, agrees=tuple(self._agrees))
        claim = kept_agrees(claim, self.file)
        if claim.note or claim.agrees:
            return claim
        return replace(claim, note=self._compared)


def _candidate(
    field: str, text: str, claim: cm.Claim, status: cm.CandidateStatus
) -> cm.Candidate:
    """The candidate of *field* that states *text*, ``""`` as the empty
    list."""
    if text:
        return claim_candidate(field, claim, text, status)
    return claim_candidate(field, claim, EMPTY_LIST, status, EMPTY_LIST_TYPE)


def _key(candidate: cm.Candidate) -> str:
    """What tells the statement of *candidate* from another's: all it
    writes of its source and value."""
    value = candidate.claim.value
    claim = replace(_bare(candidate.claim), value=value)
    return candidate_text(replace(candidate, claim=claim))


def _record(
    field: str,
    standing: Iterable[_Standing],
    passed: Iterable[tuple[str, cm.Claim]],
    file: str,
) -> cm.ConflictRecord:
    """The record of *field* in which each of *standing* stands, ``selected``
    when alone, else ``coexisting``, and each of *passed* was passed over,
    each statement once: of two that stand and are written alike, the first,
    with those that agree with either. One passed over for another reason
    than the rule of the field says so (:data:`PASSED_NOTE`), unless it
    names the model itself (:data:`OWN_BASE_NOTE`)."""
    stand: dict[str, _Standing] = {}
    for one in standing:
        key = _key(_candidate(field, one.text, one.claim, cm.COEXISTING))
        stand.setdefault(key, one).agree(one.claim.agrees)
    gone: dict[str, cm.Candidate] = {}
    for text, claim in passed:
        found = _candidate(field, text, kept_agrees(claim, file), cm.PASSED_OVER)
        gone.setdefault(_key(found), found)
    status: cm.CandidateStatus = cm.COEXISTING if len(stand) > 1 else cm.SELECTED
    kept = [_candidate(field, one.text, one.claim, status) for one in stand.values()]
    reasons = [_reason(kept, one) for one in gone.values()]
    rule = _rule(reasons)
    left = [
        one
        if reason == rule or OWN_BASE_NOTE in (one.claim.note or "")
        else replace(one, claim=_noted(one.claim, PASSED_NOTE.format(rule=reason)))
        for one, reason in zip(gone.values(), reasons, strict=True)
    ]
    return cm.ConflictRecord(
        field=field, candidates=(*kept, *left), rules=((field, rule),)
    )


def _states_no_base(candidate: cm.Candidate) -> bool:
    """Whether *candidate* states that there is no base model, or a
    placeholder."""
    if candidate.value_type == EMPTY_LIST_TYPE:
        return True
    return base_strength(candidate.claim.value or "", None) is Strength.PLACEHOLDER


def _reason(kept: list[cm.Candidate], gone: cm.Candidate) -> str:
    """The rule by which *gone* gave way to the candidates *kept*:
    ``no-rule`` when none stands; ``basis-order`` for a detected one beside
    a declared one; :data:`RULE_NONE_GAVE_WAY` for a statement of no base
    model (or a placeholder); else ``source-order``."""
    if not kept:
        return cm.RULE_NO_RULE
    if gone.claim.basis == cm.DETECTED and any(
        one.claim.basis == cm.DECLARED for one in kept
    ):
        return cm.RULE_BASIS_ORDER
    return RULE_NONE_GAVE_WAY if _states_no_base(gone) else cm.RULE_SOURCE_ORDER


def _rule(reasons: list[str]) -> str:
    """The one rule a record names for its field, of the *reasons* its
    candidates were passed over for (none: ``no-rule``, as each stands):
    ``basis-order``, else ``source-order``, else the reason they share."""
    for rule in (cm.RULE_BASIS_ORDER, cm.RULE_SOURCE_ORDER):
        if rule in reasons:
            return rule
    return reasons[0] if reasons else cm.RULE_NO_RULE


class _Bases:
    """The base models *model*, whose name compares as *own_key*, links to
    (:attr:`bases`), and which of them a statement names."""

    def __init__(self, model: AiModelMetadata, own_key: str) -> None:
        self.model = model
        self.own_key = own_key
        self.bases: ModelBases = model_bases(model, own_key)
        self._exact: dict[tuple[str, BaseDetail | None], tuple[int, ...]] = {}
        stated, fold = self.bases.stated, self.bases.fold
        for position, group in enumerate(fold.groups):
            self._exact.update(
                dict.fromkeys((stated[m][1] for m in group.members), (position,))
            )
        self._exact.update((stated[member][1], at) for member, at in fold.shared)

    def is_own(self, text: str, detail: BaseDetail | None) -> bool:
        """Whether the statement *text* names the model itself."""
        return statement_is_own(self.own_key, text.strip(), detail)

    def tagged(self, base: str) -> tuple[int, ...]:
        """The position of each base model a Hub tag's id *base* names, as
        :func:`~pitloom.core.base_models.base_relations` reads one."""
        keys = base_model_identity(base)
        groups = enumerate(self.bases.fold.groups)
        return tuple(at for at, one in groups if keys & one.identity.keys)

    def named_by(self, text: str, detail: BaseDetail | None) -> tuple[int, ...]:
        """The position of each base model the statement *text* names, as
        the fold has it, else by the identity of each
        (:func:`~pitloom.core.base_model_display.same_base`)."""
        statement = (text.strip(), detail)
        if statement in self._exact:
            return self._exact[statement]
        identity = base_identity(*statement)
        groups = enumerate(self.bases.fold.groups)
        return tuple(at for at, one in groups if same_base(identity, one.identity))

    def text(self, at: int) -> str:
        """The base model at position *at*, as first stated."""
        first = self.bases.fold.groups[at].members[0]
        return self.bases.stated[first][1][0]

    def standing(self) -> list[_Standing]:
        """The first statement of each base model linked to, with its claim
        of the model's entry."""
        groups = self.bases.fold.groups
        if not groups:
            return []
        texts = stated_base_models(self.model)
        entry = self.model.provenance.get(BASE_MODEL_FIELD, "")
        claims = settled_claims(entry, len(texts))
        first = [self.bases.stated[group.members[0]][0] for group in groups]
        file = self.model.shown_source
        return [_Standing(texts[index], claims[index], file) for index in first]


def _bases_record(linked: _Bases) -> cm.ConflictRecord:
    """The record of ``base_model`` of the statements held: each base model
    *linked* stands, with the source of each other statement that names it;
    every other statement was passed over (:func:`_left_out`). One that
    there is none stands when the model links to none."""
    standing = linked.standing()
    passed: list[tuple[str, cm.Claim]] = []
    none: list[_Standing] = []
    for one in linked.model.base_model_conflicts:
        claim = one.claim
        strength = base_strength(one.text, one.detail)
        if strength in (None, Strength.NONE):  # "" or "none"
            if standing:
                passed.append(("", _noted(claim, NONE_NOTE)))
            else:
                none = none or [_Standing("", claim, linked.model.shown_source)]
                none[0].add("", claim)
        elif linked.is_own(one.text, one.detail):
            passed.append((one.text, _noted(claim, OWN_BASE_NOTE)))
        elif strength is Strength.REAL and (
            named := linked.named_by(one.text, one.detail)
        ):
            for at in named:
                standing[at].add(one.text, claim)
        else:
            passed.append((one.text, claim))
    left = _left_out(standing, passed)
    file = linked.model.shown_source
    return _record(BASE_MODEL_FIELD, standing or none, left, file)


def _left_out(
    standing: list[_Standing], passed: list[tuple[str, cm.Claim]]
) -> list[tuple[str, cm.Claim]]:
    """The statements *passed* over, one that a library caller's list alone
    leaves out with :data:`LEFT_OUT_NOTE`: the caller only agrees with what
    is *standing* and states nothing else. Not one that another rule than
    ``source-order`` passed over."""
    claims = [one.claim for one in standing]
    agrees = any(one.kind == cm.KIND_CALLER for c in claims for one in c.agrees)
    if not agrees or any(claim.kind == cm.KIND_CALLER for claim in claims):
        return passed
    return [
        (text, _noted(claim, LEFT_OUT_NOTE))
        if base_strength(text, None) is Strength.REAL
        and claim.basis != cm.DETECTED
        and OWN_BASE_NOTE not in (claim.note or "")
        else (text, claim)
        for text, claim in passed
    ]


def _relation_claim(model: AiModelMetadata, word: str) -> cm.Claim:
    """The claim of the relation *word* that no statement held is of: of
    the model's entry, the model file's for ``converted``, else a card's;
    of an entry a library caller replaced, the caller's, given or made."""
    entry = model.provenance.get(BASE_MODEL_RELATION_FIELD)
    kind = cm.KIND_ARTIFACT_CONTENT if word == RELATION_CONVERTED else cm.KIND_CARD
    claims = given_claims(entry, BASE_MODEL_RELATION_FIELD)
    found = [claim for claim in claims if claim.kind == kind]
    given = [claim for claim in claims if claim.asserter == cm.SBOM_AUTHOR]
    found += [claim for claim in given if claim.value in (None, word)]
    return found[0] if found else caller_claim(BASE_MODEL_RELATION_FIELD)


def _relations_stated(
    linked: _Bases,
) -> list[tuple[str, BaseStatement, tuple[int, ...]]]:
    """Each statement held of a relation, a Hub tag's after every other's:
    the base model it is of, as stated, the statement and the position of
    each base model linked to that it names."""
    model = linked.model
    found = [
        (others.base, one, linked.named_by(others.base, one.detail))
        for others in model.base_model_relation_statements
        for one in others.statements
    ]
    return found + [
        (tagged.base, one, linked.tagged(tagged.base))
        for tagged in model.base_model_tag_relations
        for one in tagged.statements
    ]


def _relations_held(linked: _Bases) -> dict[int, list[BaseStatement]]:
    """Each statement held of the relation to a base model linked to
    (:func:`_relations_stated`), by its position."""
    held: dict[int, list[BaseStatement]] = {}
    for _, one, named in _relations_stated(linked):
        for at in named:
            held.setdefault(at, []).append(one)
    return dict(sorted(held.items()))


def _relation_record(
    linked: _Bases, held: Iterable[BaseStatement], relations: Iterable[str], at: int
) -> cm.ConflictRecord:
    """The record of ``base_model_relation`` of the statements *held*
    (:func:`_relations_held`) of the base model at position *at*: each of
    the *relations* its relationship has stands, by the first statement of
    it, else by the claim the model's entry has; every other statement
    agrees with one or was passed over. Each claim's ``Note`` says
    of which base model it is, as nothing else of the record does."""
    model = linked.model
    of = f"of the base model {_named(linked.text(at))}"
    stated = [(one.text, _noted(one.claim, of)) for one in held]
    standing: dict[str, _Standing] = {}
    for word in relations:
        first = next((claim for text, claim in stated if text == word), None)
        if first is None:
            first = _noted(_relation_claim(model, word), of)
        standing[word] = _Standing(word, first, model.shown_source)
    passed: list[tuple[str, cm.Claim]] = []
    for text, claim in stated:
        if text in standing:
            standing[text].add(text, claim)
        else:
            passed.append((text, claim))
    values = standing.values()
    return _record(BASE_MODEL_RELATION_FIELD, values, passed, model.shown_source)


class BaseConflicts(NamedTuple):
    """What became of the statements a model holds for a conflict: the
    *records*, the claim of each value that stands with no record, as
    every source names it, with those that agree (*agreed*), and one for each
    source of a relation to a base model not linked to (*unlinked*), with
    the note that names both (:data:`UNLINKED_NOTE`)."""

    records: list[cm.ConflictRecord]
    agreed: list[cm.Claim]
    unlinked: list[tuple[cm.Claim, str]]


def _unlinked(linked: _Bases) -> list[tuple[cm.Claim, str]]:
    """The claim of each source that states a relation to a base model the
    model does not link to, its first of that base model, whichever
    spellings of it are stated, as stated, and the note to add to it: each
    relation it states, once, and the base model."""
    found: list[tuple[frozenset[str], str, cm.Claim, dict[str, None]]] = []
    for base, one, named in _relations_stated(linked):
        if named:
            continue
        keys = base_model_identity(base)
        same = (
            words
            for others, _, claim, words in found
            if keys & others and _one_source(claim, one.claim)
        )
        words = next(same, None)
        if words is None:
            words = {}
            found.append((keys, base, one.claim, words))
        words[_named(one.text)] = None
    file = linked.model.shown_source
    return [
        (
            kept_agrees(claim, file),
            UNLINKED_NOTE.format(words=", ".join(words), base=_named(base)),
        )
        for _, base, claim, words in found
    ]


def _one_source(claim: cm.Claim, other: cm.Claim) -> bool:
    """Whether *claim* and *other* are of one source, wherever in it."""
    first, second = (
        one.source and replace(one.source, location=None) for one in (claim, other)
    )
    return first == second


def base_model_conflicts(model: AiModelMetadata, own_key: str) -> BaseConflicts:
    """What became of the statements *model* (settled, its name comparing as
    *own_key*) holds for a conflict: one record of its base models, and one
    of its relation to each base model it links to that sources state two
    relations of, whichever spellings of it they name; the relations to one
    it does not link to are in no record (*unlinked*). One base model left
    is no conflict (*agreed*); a record that breaks a rule of one is left
    out, with a ``WARNING:``."""
    found = BaseConflicts([], [], [])
    if not (
        model.base_model_conflicts
        or model.base_model_relation_statements
        or model.base_model_tag_relations
    ):
        return found
    linked = _Bases(model, own_key)
    records = [_bases_record(linked)] if model.base_model_conflicts else []
    found.unlinked.extend(_unlinked(linked))
    per_base = base_relations(model, linked.bases).per_base
    for at, held in _relations_held(linked).items():
        relations = per_base[at].relations
        if len({*relations, *(one.text for one in held)}) > 1:
            records.append(_relation_record(linked, held, relations, at))
    for record in records:
        if len(record.candidates) == 1:
            found.agreed.extend(one.claim for one in record.candidates if one.slot)
        elif problems := broken_rules(record):
            emit(
                log,
                MODEL_FIELD_INVALID_BASE_MODEL_RECORD,
                logging.WARNING,
                file=model.shown_source,
                provenance_field=record.field,
                broken_rules=problems,
            )
        else:
            found.records.append(record)
    return found
