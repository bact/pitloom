# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The unifications of a merge, as its ``unification`` Annotations state them.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the merge, which
records them) and :mod:`pitloom.assemble.spdx3.fragments` (which writes them).
"""

from __future__ import annotations

__all__ = ["UnificationEvents", "record_unification"]

#: A recorded fragment-unification event: survivor id -> criterion ->
#: ``{"unified": set of dropped distinct ids, "fragments": set of origin paths}``.
UnificationEvents = dict[str, dict[str, dict[str, set[str]]]]


def record_unification(
    events: UnificationEvents,
    survivor_id: str,
    criterion: str,
    dropped_id: str,
    fragment_file: str,
) -> None:
    """Record one unification event under its survivor and criterion."""
    rec = events.setdefault(survivor_id, {}).setdefault(
        criterion, {"unified": set(), "fragments": set()}
    )
    rec["unified"].add(dropped_id)
    rec["fragments"].add(fragment_file)
