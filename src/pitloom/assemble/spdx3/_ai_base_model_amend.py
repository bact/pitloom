# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""How an enrichment fragment amends the relationships to the base models
its base document drew: it restates each one an enrichment run learned a
relation of (a model card's ``base_model_relation``), with only that
relation.

The fragment does not hold the base document, so it never says which of its
packages a base model is: it draws a stub of its own, under an id of its
own, with all that identifies the base model (its name, locator, version and
organisation, as the model stated them before the run). The merge joins the
stub to the base model of that identity the same model has in the base
document, and the relationship then to the base document's
(:mod:`pitloom.assemble.spdx3._fragments_base_stubs`). In a document that
has none, stub and relationship stay: what they state is true there too.

See also: :mod:`pitloom.assemble.spdx3._ai_base_model` (the drawing) and
:mod:`pitloom.assemble.spdx3._document_enrichment` (the fragment).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from typing import TYPE_CHECKING

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import (
    add_detail,
    base_name,
    find_or_create_base_pkg,
    lineage_edges,
)
from pitloom.assemble.spdx3._ai_base_model_stated import Stated, stated_of
from pitloom.assemble.spdx3._ai_package import _LineageContext
from pitloom.assemble.spdx3._display_text import BASE_MODEL
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_fold import BaseGroup
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_models import (
    ModelBases,
    base_relations,
    model_bases,
    stated_base_models,
    stated_relations,
)
from pitloom.export.spdx3_json import require_spdx_id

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


def _draw_stub(
    base: AiModelMetadata, bases: list[Stated], group: BaseGroup, ctx: _LineageContext
) -> tuple[str, list[Element]]:
    """Draw in the fragment of *ctx* a stub of the base model that the
    statements of *group* (indices into *bases*, those of *base*) name, by
    its lead and at its locator: never one the fragment holds already (a
    base model the run added is another); return its id and what was created,
    labelled."""
    held = frozenset(
        require_spdx_id(obj)
        for obj in ctx.exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage)
    )
    located = None if group.located is None else bases[group.located]
    named = base_name(bases[group.lead], located)
    stub_id, stub = find_or_create_base_pkg(named, ctx, base, group.identity, held)
    created: list[Element] = [] if stub is None else [(BASE_MODEL, stub)]
    return stub_id, created + add_detail(stub_id, ctx, base)


def restated_lineage(
    from_id: str,
    model: AiModelMetadata,
    held: int | None,
    related: Mapping[int, str],
    ctx: _LineageContext,
) -> list[Element]:
    """The relationships from the package *from_id* to each base model the
    base document drew that say what an enrichment run learned of it: a
    ``descendantOf`` with the comment ``derivation: <word>`` (and an
    adapter's ``dependsOn``), and the stub each names, in the fragment of
    *ctx*; labelled. *held* is the index of the first base model the run
    added (``None``: it added none), *related* the relation it stated of
    earlier ones."""
    first = len(stated_base_models(model)) if held is None else held
    run = {i: words for i, words in model.base_model_relations_at.items() if i >= first}
    run.update((index, (word,)) for index, word in related.items())
    if not run or not first:
        return []
    base = _before_run(model, first, related)
    drawn = model_bases(base, own_name_key(model))
    # Each statement from the last on would be said: the base document said it.
    stated = {one.at: one for one in stated_of(base, first)}
    bases = [stated[index] for index, _ in drawn.stated]
    created: list[Element] = []
    learned = _learned(model, base, drawn, run)
    for group, words in zip(drawn.fold.groups, learned, strict=True):
        if words:
            stub_id, made = _draw_stub(base, bases, group, ctx)
            created += made + lineage_edges(from_id, stub_id, words, ctx)
    return created
