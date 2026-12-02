# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""First path segments of a ``huggingface.co`` URL that name no model's
owner: the areas of its other repositories and the site's own pages. One
list for every reader of a Hub URL. Lower case; a caller folds the segment.

No Pitloom imports.
"""

from __future__ import annotations

from typing import Final

__all__ = ["HUB_GIT_AREAS", "HUB_NOT_OWNERS"]

#: The areas whose repositories are Git repositories, not models: a Space,
#: a dataset, a kernel (``/spaces/<id>``, ``/datasets/<id>``, ``/kernels/<id>``).
HUB_GIT_AREAS: Final = frozenset({"spaces", "datasets", "kernels"})

#: Every first segment that is no repository owner and no one-part model
#: id: :data:`HUB_GIT_AREAS` and the site's own pages (names the Hub
#: reserves, so no owner has one).
HUB_NOT_OWNERS: Final = HUB_GIT_AREAS | frozenset(
    {
        *("api", "blog", "brand", "chat", "classrooms", "collections", "docs"),
        *("enterprise", "join", "languages", "learn", "login"),
        *("models", "new", "organizations", "papers", "playground", "posts"),
        *("pricing", "privacy", "search", "settings", "storage", "support"),
        *("tasks", "welcome"),
    }
)
