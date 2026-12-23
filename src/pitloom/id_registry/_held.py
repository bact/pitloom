# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which entries of an ID registry a name hits.

A name is written as an SBOM states it
(:func:`~pitloom.id_registry._types.stated_key`); a registry an earlier
Pitloom wrote may hold it as given, with the value of a ``code`` or
``model_key`` parameter, beside a newer entry under the masked name. The
newer is tried first; no entry is dropped. A path key is one spelling only.

See also: :mod:`pitloom.id_registry._registry` (the lookups).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from pitloom.id_registry._types import RegistryEntry, _element_key, stated_key

__all__ = ["held_entries", "held_entry"]


def held_entries(
    elements: Mapping[tuple[str, str], RegistryEntry],
    type_name: str,
    names: Iterable[str],
    *,
    path: bool = False,
) -> list[RegistryEntry]:
    """The entries of *names* under *type_name* in *elements*, in order:
    of each name as an SBOM states it, then of each as given; with *path*,
    the names are path keys, and each is looked up as given only."""
    given = list(names)
    stated = [] if path else [stated_key(type_name, name) for name in given]
    keys = [_element_key(type_name=type_name, name=n) for n in (*stated, *given)]
    return [elements[key] for key in dict.fromkeys(keys) if key in elements]


def held_entry(
    elements: Mapping[tuple[str, str], RegistryEntry],
    type_name: str,
    name: str,
    *,
    path: bool = False,
    sha256: str | None = None,
) -> RegistryEntry | None:
    """The first of :func:`held_entries` of *name* recording *sha256* (lower
    case), else the first; ``None`` without one."""
    held = held_entries(elements, type_name, (name,), path=path)
    same = (entry for entry in held if sha256 is not None and entry.sha256 == sha256)
    return next(same, held[0] if held else None)
