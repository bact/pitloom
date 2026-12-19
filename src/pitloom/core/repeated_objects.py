# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A list read from YAML can hold one object many times: an alias (``*a``)
is its anchor's object again, not a copy, so a card of a few hundred
kilobytes names one long text a hundred thousand times. A reader that
walks such a list item by item (strips, escapes or parses each) walks
:func:`first_of_each` of it instead, and its cost is bounded by the
card's size, not by the expansion.

See also: :mod:`pitloom.enrich.readme` (a local card's ``datasets`` and
``base_model``), :mod:`pitloom.extract.remote.huggingface_field` (a Hub
card's ``datasets`` and ``language``) and :mod:`pitloom.core.base_models`
(a card's base models, on both routes).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar, overload

__all__ = ["each_once", "first_of_each"]

_T = TypeVar("_T")


def first_of_each(items: Sequence[_T]) -> list[_T | None]:
    """*items* with each repeat of an object listed before it (the very
    object, ``is``) as ``None``: the item keeps its index, and a reader
    that leaves out an item that is no text leaves it out. A repeat of an
    object is a repeat of its value, which a reader keeping each value
    once would leave out anyway."""
    seen: set[int] = set()
    kept: list[_T | None] = []
    for item in items:
        if id(item) in seen:
            kept.append(None)
            continue
        seen.add(id(item))
        kept.append(item)
    return kept


@overload
def each_once(value: list[_T]) -> list[_T | None]: ...


@overload
def each_once(value: object) -> object: ...


def each_once(value: object) -> object:
    """A card's list *value* as :func:`first_of_each` gives it; any other
    value as it is."""
    return first_of_each(value) if isinstance(value, list) else value
