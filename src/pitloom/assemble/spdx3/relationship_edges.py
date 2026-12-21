# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The shape of a table from a stated word (a dataset's role, how a model
was derived from its base, a tool's weight match) to the relationships
written for it, per output format version, and the one rule that merges
the edges of several words: :class:`EdgeSpec`, :func:`table_edges` and
the one comment builder, :func:`prefixed_comment`
(``<prefix><word>[, <word>...]``).

A comment is written only where the version has no exact type for the
word: it names the word, after a prefix a tool can match. Why the type
written is the nearest true one is in the documentation and the format-gap
ledger, not in the comment.

A table also holds a :data:`PROPOSED` column: the exact type for a word
that the written version has none for, as a later SPDX version has it or
as Pitloom proposes it. It is the ideal, never written.

See also: :mod:`pitloom.assemble.spdx3.model_derivations` (model to base
model), :mod:`pitloom.assemble.spdx3.model_matches` (model to a model its
weights match) and :mod:`pitloom.assemble.spdx3.dataset_roles` (model to
dataset).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Final, TypeAlias

__all__ = [
    "PROPOSED",
    "SPDX_3_0_1",
    "EdgeSpec",
    "EdgeTable",
    "named_edge",
    "ordered_words",
    "prefixed_comment",
    "table_edges",
]

#: The output format version a table column is for.
SPDX_3_0_1: Final = "spdx-3.0.1"
#: The column of the exact type for a word the written version has none
#: for (a later SPDX version's, or one Pitloom proposes): never written.
PROPOSED: Final = "proposed"


@dataclass(frozen=True)
class EdgeSpec:
    """One relationship to write between a model and a related element: its
    *rel_type*, whether it runs from the related element to the model
    (*reverse*), the *comment* naming what the type does not say (``None``
    where the type is exact) and, for a lifecycle-scoped relationship, its
    *scope*."""

    rel_type: str
    reverse: bool = False
    comment: str | None = None
    scope: str | None = None


#: A table: (word, output format version) -> the edges to write, in order.
EdgeTable: TypeAlias = Mapping[tuple[str, str], tuple[EdgeSpec, ...]]


def prefixed_comment(prefix: str, words: Iterable[str]) -> str | None:
    """*prefix* then *words*, comma-separated; ``None`` when none."""
    listed = list(words)
    return prefix + ", ".join(listed) if listed else None


def named_edge(rel_type: str, prefix: str, word: str) -> EdgeSpec:
    """An edge of *rel_type* whose comment names *word* (the type does not
    say it)."""
    return EdgeSpec(rel_type, comment=prefixed_comment(prefix, [word]))


def ordered_words(stated: Iterable[str], table: EdgeTable) -> list[str]:
    """*stated*, each once, a blank one left out: the words of *table* in
    its order, then any other as spelt, sorted."""
    words = tuple(dict.fromkeys(word for word, _ in table))
    held = {word for word in stated if word.strip()}
    return [w for w in words if w in held] + sorted(held.difference(words))


def table_edges(
    words: Iterable[str],
    table: EdgeTable,
    version: str,
    prefix: str,
    other: Callable[[str], EdgeSpec],
) -> list[EdgeSpec]:
    """The edges for the stated *words* in *version*: each word's from
    *table*, in :func:`ordered_words` order (a word not in it: *other* of
    it); two of one type, direction and scope are one edge, its comment
    naming (:func:`prefixed_comment`) every word whose edge has one."""
    merged: dict[tuple[str, bool, str | None], tuple[EdgeSpec, list[str]]] = {}
    for word in ordered_words(words, table):
        for spec in table.get((word, version)) or (other(word),):
            held = merged.setdefault(
                (spec.rel_type, spec.reverse, spec.scope), (spec, [])
            )
            if spec.comment is not None:
                held[1].append(word)
    return [
        replace(spec, comment=prefixed_comment(prefix, named)) if named else spec
        for spec, named in merged.values()
    ]
