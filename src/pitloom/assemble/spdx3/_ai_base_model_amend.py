# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""How an enrichment fragment amends the relationships to the base models
its base document drew: it restates each one an enrichment run learned a
relation of (a model card's ``base_model_relation``), with only that
relation, and the merge folds it into the base document's
(:mod:`pitloom.assemble.spdx3._fragments_relationships`).

A relationship is one with another only when both name the same ends, so
the base model's package is found by the id the base document gives it: its
base models are drawn again, as they were before the run, in that
document's id sequence. The fragment holds a copy of that package, equal to
the base document's, which the merge folds away: a base document that does
not hold it (another project, a base model that is itself a model of the
project) then gains the package, never a reference to nothing.

See also: :mod:`pitloom.assemble.spdx3._ai_base_model` (the drawing) and
:mod:`pitloom.assemble.spdx3._document_enrichment` (the fragment).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import (
    base_name,
    find_or_create_base_pkg,
    lineage_edges,
)
from pitloom.assemble.spdx3._ai_base_model_stated import stated_of
from pitloom.assemble.spdx3._ai_package import _LineageContext
from pitloom.assemble.spdx3._display_text import BASE_MODEL
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import (
    ModelBases,
    base_relations,
    model_bases,
    stated_base_models,
    stated_relations,
)

__all__ = ["restated_lineage"]

if TYPE_CHECKING:
    from typing import TypeAlias

    #: An element of the fragment and its label in a statement.
    Element: TypeAlias = tuple[str, spdx3.Element]


def _before_run(
    model: AiModelMetadata, first: int, related: Mapping[int, str]
) -> AiModelMetadata:
    """*model* as it was before the run that added its base models from
    index *first* on and stated the relation *related* of earlier ones."""
    relations = {
        index: tuple(word for word in words if word != related.get(index))
        for index, words in model.base_model_relations_at.items()
        if index < first
    }
    return dataclasses.replace(
        model,
        base_models=stated_base_models(model)[:first],
        base_model_details={
            index: detail
            for index, detail in model.base_model_details.items()
            if index < first
        },
        base_model_relations_at=relations,
    )


def _learned(
    model: AiModelMetadata,
    base: AiModelMetadata,
    drawn: ModelBases,
    run: dict[int, tuple[str, ...]],
) -> list[tuple[str, ...]]:
    """What the run states (*run*, the words of each statement by its
    index) of each base model of *drawn*, those of the model before it
    (*base*), and *base* does not: of every statement that names it, the
    run's own spellings of it too; sorted."""
    folded = model_bases(model, own_name_key(model))
    stated = stated_relations(
        dataclasses.replace(model, base_model_relations_at=run), folded
    )
    words_at: dict[int, set[str]] = {i: set(words) for i, words in run.items()}
    for words, group in zip(stated, folded.fold.groups, strict=True):
        for member in group.members:
            words_at.setdefault(folded.stated[member][0], set()).update(words)
    held = base_relations(base, drawn).per_base
    return [
        tuple(
            sorted(
                set().union(
                    *(words_at.get(drawn.stated[m][0], ()) for m in group.members)
                )
                - set(related.relations)
            )
        )
        for group, related in zip(drawn.fold.groups, held, strict=True)
    ]


def _base_ids(
    base: AiModelMetadata, drawn: ModelBases, ctx: _LineageContext
) -> list[str]:
    """The id of the package of each base model of *drawn* (*base*'s), each
    drawn again in *ctx*, a context of the base document's id sequence, in
    the base document's order. Nothing is said: the base document said it."""
    # Each statement from the last on would be said.
    stated = {one.at: one for one in stated_of(base, len(base.base_models or ()))}
    bases = [stated[index] for index, _ in drawn.stated]
    ids: list[str] = []
    for group in drawn.fold.groups:
        located = None if group.located is None else bases[group.located]
        named = base_name(bases[group.lead], located)
        found = find_or_create_base_pkg(
            named, ctx, base, group.identity, frozenset(ids)
        )
        ids.append(found[0])
    return ids


def _copy_of(stub_id: str, base_ctx: _LineageContext, ctx: _LineageContext) -> Element:
    """A copy, in the fragment of *ctx*, of the package *stub_id* that
    *base_ctx* drew, equal to it but for its creation."""
    stub = cast(spdx3.ai_AIPackage, base_ctx.exporter.object_set.find_by_id(stub_id))
    copy = spdx3.ai_AIPackage(
        spdxId=stub_id,
        name=stub.name,
        creationInfo=ctx.creation_info,
        externalRef=list(stub.externalRef),
    )
    if stub.comment:
        copy.comment = stub.comment
    ctx.exporter.add_package(copy)
    return (BASE_MODEL, copy)


def restated_lineage(
    from_id: str,
    model: AiModelMetadata,
    held: int | None,
    related: Mapping[int, str],
    contexts: tuple[_LineageContext, Callable[[], _LineageContext]],
) -> list[Element]:
    """The relationships from the package *from_id* to each base model the
    base document drew that say what an enrichment run learned of it: a
    ``descendantOf`` with the comment ``derivation: <word>`` (and an
    adapter's ``dependsOn``), each with an id of the fragment's own, and a
    copy of the package they name; labelled. *held* is the index of the
    first base model the run added (``None``: it added none), *related* the
    relation it stated of earlier ones. *contexts*: the fragment's, and
    what makes one of the base document's id sequence, called only when
    there is something to restate."""
    count = len(stated_base_models(model))
    first = count if held is None else held
    run = {i: words for i, words in model.base_model_relations_at.items() if i >= first}
    run.update((index, (word,)) for index, word in related.items())
    if not run or not first:
        return []
    base = _before_run(model, first, related)
    drawn = model_bases(base, own_name_key(model))
    learned = _learned(model, base, drawn, run)
    if not any(learned):
        return []
    ctx = contexts[0]
    base_ctx = contexts[1]()
    created: list[Element] = []
    for stub_id, words in zip(_base_ids(base, drawn, base_ctx), learned, strict=True):
        if words:
            created.append(_copy_of(stub_id, base_ctx, ctx))
            created += lineage_edges(from_id, stub_id, words, ctx)
    return created
