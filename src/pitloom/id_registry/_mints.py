# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ids a mint of a Loom ID registry must not give again.

:attr:`IdRegistry.elements` is public and may be set without a mint, so a mint
reads the whole table. A pass that mints for thousands of files and alone
writes the table meanwhile reads it once (:func:`many_mints`).

See also: :mod:`pitloom.id_registry._registry` (``IdRegistry._mint_id``),
:mod:`pitloom.id_registry._generate` (the pass).
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pitloom.id_registry._registry import IdRegistry

__all__ = ["ids_held", "many_mints"]


def ids_held(registry: IdRegistry) -> set[str]:
    """Every id the table of *registry* holds, each reserved
    (:meth:`IdRegistry.reserve_id`); within :func:`many_mints`, the set kept
    since its start, to which a mint adds its own."""
    if registry.held_in_pass is not None:
        return registry.held_in_pass
    held: set[str] = set()
    for entry in registry.elements.values():
        registry.reserve_id(entry.spdx_id)
        held.add(entry.spdx_id)
    return held


@contextlib.contextmanager
def many_mints(registry: IdRegistry) -> Iterator[None]:
    """Read the table of *registry* once for every mint in the block, which
    puts no id in the table but by a mint. An id that leaves the table in the
    block stays in the set, so no mint gives it again, one above
    :data:`~pitloom.id_registry._counters.RESERVE_CEILING` too, which no counter
    keeps."""
    registry.held_in_pass = ids_held(registry)
    try:
        yield
    finally:
        registry.held_in_pass = None
