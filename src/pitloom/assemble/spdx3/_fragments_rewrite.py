# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The element references of a fragment, rewritten to the elements that
survive the merge.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (which element
survives), :mod:`pitloom.assemble.spdx3._fragments_later_id` (a kept element
given another id).
"""

from __future__ import annotations

import functools
from collections.abc import Iterable, Sequence
from typing import Any, NamedTuple, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.export._spdx3_credentials import REFERENCE_FIELDS
from pitloom.export.spdx3_describe import property_names

__all__ = [
    "ENVELOPE_TYPES",
    "envelope_roots",
    "move_id",
    "references_of",
    "rewrite_references",
]

#: The envelope types of a fragment: kept apart from its elements.
ENVELOPE_TYPES: tuple[type, ...] = (spdx3.SpdxDocument, spdx3.Bom)


def move_id(
    object_set: spdx3.SHACLObjectSet, element: spdx3.Element, new_id: str
) -> None:
    """Give *element* of *object_set* the id *new_id*, which no object
    of the index has (one held inline is not in it).
    Its one entry of the index is moved: ``create_index`` reads every object,
    and a merge does this for each element that takes a later id."""
    by_id = object_set.obj_by_id
    if by_id.get(str(element.spdxId)) is element:
        del by_id[str(element.spdxId)]
    element.spdxId = new_id
    by_id[new_id] = element


@functools.cache
def _reference_names(names: tuple[str, ...]) -> tuple[str, ...]:
    """Those of *names*, the properties of a class, that refer to an element."""
    return tuple(name for name in names if name.rstrip("_") in REFERENCE_FIELDS)


class _Rewrite(NamedTuple):
    """One :func:`rewrite_references`: its *id_map*, the ids it maps to
    (*survivors*), its *mapped_only* and the objects *seen*."""

    id_map: dict[str, str]
    survivors: frozenset[str]
    mapped_only: bool
    seen: set[int]


def _as_id_ref(value: Any, how: _Rewrite) -> Any:
    """*value* with an element reference as the id string of the element
    that survives the merge; an object with no id is rewritten in place."""
    if isinstance(value, spdx3.Element) and value.spdxId:
        spdx_id = str(value.spdxId)
        return how.id_map.get(spdx_id, value if how.mapped_only else spdx_id)
    if isinstance(value, spdx3.SHACLObject):
        _to_id_refs(value, how)
    elif isinstance(value, str):
        return how.id_map.get(value, value)
    return value


def _list_to_id_refs(
    obj: spdx3.SHACLObject,
    pyname: str,
    items: list[Any],
    how: _Rewrite,
) -> None:
    """Rewrite the list *items* of *obj*'s *pyname* as :func:`_to_id_refs`
    does; a surviving id the rewrite repeats is kept once, at its first
    place."""
    rewritten = False
    for i, item in enumerate(items):
        new = _as_id_ref(item, how)
        if new is not item:
            items[i] = new
            rewritten = True
    if not rewritten:
        return
    met: set[str] = set()
    kept: list[Any] = []
    for item in items:
        if isinstance(item, str) and item in how.survivors:
            if item in met:
                continue
            met.add(item)
        kept.append(item)
    if len(kept) != len(items):
        setattr(obj, pyname, kept)


def rewrite_references(
    objects: Iterable[spdx3.SHACLObject],
    id_map: dict[str, str],
    *,
    mapped_only: bool = False,
) -> None:
    """Rewrite every element reference of each of *objects* in place as an
    id string through *id_map* (dropped id -> surviving id), as
    :func:`_to_id_refs` does; a nested object two of them share is
    rewritten once. With *mapped_only*, only one to an id of *id_map*: a
    link to another element follows it when it is renamed later."""
    if mapped_only and not id_map:
        return
    how = _Rewrite(id_map, frozenset(id_map.values()), mapped_only, set())
    for obj in objects:
        _to_id_refs(obj, how)


def _to_id_refs(obj: spdx3.SHACLObject, how: _Rewrite) -> None:
    """Rewrite *obj*'s element references in place as id strings through
    the id map of *how* (dropped id -> surviving id), nested objects with no id
    (``CreationInfo``, ``DictionaryEntry``) included: a reference to an
    element object of the fragment would otherwise be serialised as a second
    copy of it. A string is an id only in a field that names an element and
    as a ``customIdToUri`` value: a comment or an external identifier that
    equals a dropped id says what its author wrote, and stays."""
    if id(obj) in how.seen:
        return
    how.seen.add(id(obj))
    for pyname in _reference_names(property_names(obj)):
        value = getattr(obj, pyname, None)
        if isinstance(value, spdx3.ListProxy):
            _list_to_id_refs(obj, pyname, cast(list[Any], value), how)
            continue
        new = _as_id_ref(value, how)
        if new is not value:
            setattr(obj, pyname, new)
    if isinstance(obj, spdx3.simplelicensing_LicenseExpression):
        for entry in obj.simplelicensing_customIdToUri:
            if isinstance(entry, spdx3.DictionaryEntry) and entry.value:
                entry.value = _as_id_ref(entry.value, how)


def _reference_values(obj: spdx3.SHACLObject) -> list[tuple[str, Any]]:
    """The values that :func:`rewrite_references` rewrites in *obj*, each with
    its field: ids, elements and nested objects."""
    values: list[tuple[str, Any]] = []
    for pyname in _reference_names(property_names(obj)):
        value = getattr(obj, pyname, None)
        many = isinstance(value, spdx3.ListProxy)
        each = cast(list[Any], value) if many else [value]
        values += [(pyname, one) for one in each]
    if isinstance(obj, spdx3.simplelicensing_LicenseExpression):
        entries = obj.simplelicensing_customIdToUri
        values += [("value", getattr(entry, "value", None)) for entry in entries]
    return values


def references_of(element: spdx3.SHACLObject) -> set[tuple[str, str]]:
    """What *element* refers to, in the fields :func:`rewrite_references`
    rewrites, its nested objects with no id included: each field with the id
    of an element it names."""
    found: set[tuple[str, str]] = set()
    pending: list[spdx3.SHACLObject] = [element]
    seen: set[int] = set()
    while pending:
        obj = pending.pop()
        if id(obj) in seen:
            continue
        seen.add(id(obj))
        for field, value in _reference_values(obj):
            if isinstance(value, spdx3.Element) and value.spdxId:
                found.add((field, str(value.spdxId)))
            elif isinstance(value, spdx3.SHACLObject):
                pending.append(value)
            elif isinstance(value, str):
                found.add((field, value))
    return found


def envelope_roots(
    envelopes: Sequence[spdx3.SHACLObject], id_map: dict[str, str]
) -> list[str]:
    """The ids the fragment's own ``SpdxDocument``/``Sbom`` envelopes root,
    through *id_map*, less the envelopes themselves (they are not merged)."""
    envelope_ids = {str(getattr(e, "spdxId", None)) for e in envelopes}
    roots: list[str] = []
    for envelope in envelopes:
        for root in getattr(envelope, "rootElement", None) or []:
            root_id = str(root.spdxId if isinstance(root, spdx3.Element) else root)
            if root_id not in envelope_ids:
                roots.append(id_map.get(root_id, root_id))
    return list(dict.fromkeys(roots))
