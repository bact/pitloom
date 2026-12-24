# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""The relations to its base models a library caller states of a model: told
apart from the ones Pitloom read, each with the caller's claim, and what a
source states instead held for the conflict record.

A caller states a relation of one base model (``base_model_relations_at``),
of every one (``base_model_relation``), or in the place of a Hub tag's
(``base_model_relations``). The model's ``base_model_relation`` entry then
has the claim of no source whose word it does not use.

See also: :mod:`pitloom.core.base_model_caller` (the base models, whose step
this is part of) and :mod:`pitloom.core.base_model_conflict` (the record).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pitloom.core import claim as cm
from pitloom.core.base_model_display import ReadBases
from pitloom.core.base_model_key import base_model_identity, own_name_key
from pitloom.core.base_model_statements import BaseStatement, RelationStatements
from pitloom.core.base_models import (
    BASE_MODEL_RELATION_FIELD,
    CARD_RELATION_UNAPPLIED_NOTES,
    RELATION_CONVERTED,
    BaseRelations,
    ModelBases,
    base_relations,
    hub_relation,
    model_bases,
    stated_bases,
)
from pitloom.core.claim.entry import entry_claims
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = [
    "callers_relations",
    "drop_relation_claims",
    "hold_file_relations",
    "settle_relations",
]


def _claims_of(entry: str | None) -> tuple[cm.Claim, ...]:
    """The claims of a provenance *entry*; none of one that is no claim."""
    return (entry_claims(entry) or ()) if isinstance(entry, cm.ClaimText) else ()


def _entry(model: AiModelMetadata) -> tuple[cm.Claim, ...]:
    """The claims of *model*'s ``base_model_relation`` entry."""
    return _claims_of(model.provenance.get(BASE_MODEL_RELATION_FIELD))


def _own_claims(model: AiModelMetadata) -> list[cm.Claim]:
    """The claims of *model*'s ``base_model_relation`` entry a library caller
    gave, whoever they say asserts it: each Pitloom neither read
    (``base_models_read``) nor holds a statement by, that is no card's
    stated of no base model and no registry's (a Hub tag that names a
    placeholder is held nowhere)."""
    read = model.base_models_read
    known = list(_claims_of(None if read is None else read.relation_entry))
    known += [
        one.claim
        for of in (
            *model.base_model_tag_relations,
            *model.base_model_relation_statements,
        )
        for one in of.statements
    ]
    sources = [claim.source for claim in known if claim.asserter != cm.SBOM_AUTHOR]
    return [
        claim
        for claim in _entry(model)
        if claim.asserter == cm.SBOM_AUTHOR
        or (
            claim.kind != cm.KIND_REGISTRY
            and claim.source not in sources
            and claim.note not in CARD_RELATION_UNAPPLIED_NOTES
        )
    ]


def _drawn_tags(
    model: AiModelMetadata, bases: ModelBases, related: list[BaseRelations]
) -> list[tuple[cm.Claim | None, bool]]:
    """Of each base model of *bases* that has a relation (*related*) of
    *model*'s ``base_model_relations``, in order: the claim of the first Hub
    tag held that names it (``None``: none is held), and whether that tag,
    not a library caller, states the relation. Of a model no tag is held of,
    the one its entry has a registry's claim for is a tag's."""
    tags = model.base_model_relations or {}
    held = [
        (base_model_identity(of.base), one)
        for of in model.base_model_tag_relations
        for one in of.statements
    ]
    entered = any(one.kind == cm.KIND_REGISTRY for one in _entry(model))
    found: list[tuple[cm.Claim | None, bool]] = []
    for group, one_of in zip(bases.fold.groups, related, strict=True):
        if one_of.tag is None:
            continue
        keys = group.identity.keys
        first = next((one for named, one in held if named & keys), None)
        if first is None:
            found.append((None, entered and not held))
        else:
            read = first.text == hub_relation(tags[one_of.tag])
            found.append((first.claim, read))
    return found


def _tag_claims(
    held: tuple[cm.Claim, ...], drawn: list[tuple[cm.Claim | None, bool]]
) -> dict[int, cm.Claim]:
    """Of the claims *held* of a ``base_model_relation`` entry, each Hub
    tag's that stays, by its index: one of a tag *drawn*
    (:func:`_drawn_tags`), else, for one whose tag is not, the first tag
    drawn that has no claim."""
    read = [claim for claim, of_tag in drawn if of_tag]
    if not read:
        return {}
    at = [i for i, claim in enumerate(held) if claim.kind == cm.KIND_REGISTRY]
    if None in read:
        return {i: held[i] for i in at}
    sources = [claim.source for claim in read if claim is not None]
    kept = {i: held[i] for i in at if held[i].source in sources}
    named = [claim.source for claim in kept.values()]
    free = (one for one in read if one is not None and one.source not in named)
    for i in at:
        if i not in kept and (claim := next(free, None)) is not None:
            kept[i] = claim
    return kept


def drop_relation_claims(model: AiModelMetadata) -> None:
    """Leave out of *model* each claim of a relation that is stated of no
    base model it still states: a model file's (``converted``) when none
    has that relation, a card's when none has another, a library caller's
    when none has any, a Hub tag's when no base model has that tag's (the
    claim of a tag one has takes its place: :func:`_tag_claims`). A claim
    recorded of no base model stays."""
    held = _entry(model)
    if not held:
        return
    words = set().union(*model.base_model_relations_at.values())
    bases = model_bases(model, own_name_key(model))
    drawn = _drawn_tags(model, bases, base_relations(model, bases).per_base)
    tags = _tag_claims(held, drawn)
    callers = words or model.base_model_relation or not all(read for _, read in drawn)
    own = _own_claims(model)
    kept: list[cm.Claim] = []
    for at, claim in enumerate(held):
        if claim in own:
            stated = bool(callers)
        elif claim.kind == cm.KIND_CARD:
            unapplied = claim.note in CARD_RELATION_UNAPPLIED_NOTES
            stated = unapplied or bool(words - {RELATION_CONVERTED})
        elif claim.kind == cm.KIND_REGISTRY:
            stated = at in tags
        else:
            stated = RELATION_CONVERTED in words
        if stated:
            kept.append(tags.get(at, claim))
    if kept == list(held):
        return
    del model.provenance[BASE_MODEL_RELATION_FIELD]
    if kept:
        model.provenance[BASE_MODEL_RELATION_FIELD] = claims_entry(*kept)


def _held_words(model: AiModelMetadata, texts: set[str]) -> set[str]:
    """The relations of the base model stated as *texts* that are no news:
    of a card's or a caller's statement held of it, or as Pitloom read
    them."""
    words = {
        one.text
        for stated in model.base_model_relation_statements
        if stated.base in texts
        for one in stated.statements
    }
    read = model.base_models_read
    if read is not None:
        for at, stated_words in read.relations.items():
            if read.texts[at] in texts:
                words.update(stated_words)
    return {hub_relation(word) for word in words}


def callers_relations(model: AiModelMetadata) -> list[tuple[int, str]]:
    """Each relation of a base model *model* links to that a library caller
    states: the index of the base model's first statement, and the word.
    That is each neither the Hub tag's drawn (:func:`_drawn_tags`) nor held
    with its claim (:func:`_held_words`)."""
    if not (
        model.base_model_relations_at
        or model.base_model_relation
        or model.base_model_relations
    ):
        return []
    bases = model_bases(model, own_name_key(model))
    texts = [text for text, _ in stated_bases(model)]
    tags = model.base_model_relations or {}
    per_base = base_relations(model, bases).per_base
    drawn = iter(_drawn_tags(model, bases, per_base))
    found: list[tuple[int, str]] = []
    for at, related in enumerate(per_base):
        members = [*bases.fold.groups[at].members]
        members += [member for member, named in bases.fold.shared if at in named]
        stated = [bases.stated[member][0] for member in members]
        held = _held_words(model, {texts[index] for index in stated})
        if related.tag is not None and next(drawn)[1]:
            held.add(hub_relation(tags[related.tag]))
        found += [(stated[0], word) for word in related.relations if word not in held]
    return found


def settle_relations(model: AiModelMetadata) -> None:
    """Hold each relation a library caller states of a base model of
    *model* with the caller's claim: the one the caller gave in the
    ``base_model_relation`` entry (:func:`_own_claims`; one whose ``Value`` is
    another word states another relation), else
    :func:`~pitloom.core.invocation.caller_claim` (the caller's own words as
    the ``Note``), added to the entry."""
    found = callers_relations(model)
    if not found:
        return
    held = _entry(model)
    own = _own_claims(model)
    entry = model.provenance.get(BASE_MODEL_RELATION_FIELD, "")
    made = caller_claim(
        BASE_MODEL_RELATION_FIELD, None if held else entry.strip() or None
    )
    bases = stated_bases(model)
    for at, word in found:
        given = (
            one for one in own if one.value is None or hub_relation(one.value) == word
        )
        claim = next(given, None)
        if claim is None:
            claim = made
            own.append(made)
            held = (*held, made)
            model.provenance[BASE_MODEL_RELATION_FIELD] = claims_entry(*held)
        text, detail = bases[at]
        model.base_model_relation_statements += (
            RelationStatements(text, (BaseStatement(word, claim, detail),)),
        )


def hold_file_relations(model: AiModelMetadata, read: ReadBases) -> None:
    """Hold the ``converted`` a model file states, as it was *read*, of each
    base model a library caller states another relation of, with the file's
    claim: the model's entry has it no more."""
    claims = _claims_of(read.relation_entry)
    of_file = (one for one in claims if one.kind == cm.KIND_ARTIFACT_CONTENT)
    claim = next(of_file, None)
    if claim is None or model.base_model_relations_at == read.relations:
        return
    texts = [text for text, _ in stated_bases(model)]
    left = {
        texts[at]
        for at, words in model.base_model_relations_at.items()
        if RELATION_CONVERTED in words and at < len(texts)
    }
    model.base_model_relation_statements += tuple(
        RelationStatements(
            read.texts[at],
            (BaseStatement(RELATION_CONVERTED, claim, read.details.get(at)),),
        )
        for at, words in read.relations.items()
        if RELATION_CONVERTED in words and read.texts[at] not in left
    )
