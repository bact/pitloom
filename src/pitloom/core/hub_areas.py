# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""First path segments of a ``huggingface.co`` URL that name no model's
owner: the areas of its other repositories and the site's own pages. One
list for every reader of a Hub URL. Lower case; a caller folds the segment
(:func:`first_part_reserved`).

Imports only :mod:`pitloom.core.hub_repo_id`.
"""

from __future__ import annotations

import re
from typing import Final
from urllib.parse import urlsplit

from pitloom.core.hub_repo_id import is_hub_repo_id

__all__ = [
    "HUB_GIT_AREAS",
    "HUB_HOST_PATTERN",
    "HUB_NOT_OWNERS",
    "HUB_SITE_PAGES",
    "first_part_reserved",
    "hub_area_url_short",
    "is_hub_model_id",
]

#: The Hub's hosts (``huggingface.co``, its ``www.`` form and the ``hf.co``
#: short name), as a pattern to match in any case.
HUB_HOST_PATTERN: Final = r"(?:www\.)?(?:huggingface|hf)\.co"
_HUB_HOST: Final = re.compile(HUB_HOST_PATTERN, re.IGNORECASE)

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

#: The site's own pages (``/docs``, ``/learn``, ``/models``): no repository.
HUB_SITE_PAGES: Final = HUB_NOT_OWNERS - HUB_GIT_AREAS


def first_part_reserved(path: str) -> bool:
    """Whether the first part of the Hub path or id *path* (up to its first
    ``/``), folded, is in :data:`HUB_NOT_OWNERS`. Only ASCII is folded: the
    Kelvin sign is no ``k``."""
    first = path.split("/", 1)[0]
    return first.isascii() and first.lower() in HUB_NOT_OWNERS


def is_hub_model_id(name: str) -> bool:
    """Whether *name* is a Hub model's repository id: a repository id
    (:func:`~pitloom.core.hub_repo_id.is_hub_repo_id`) whose first part is
    no other repository area and no site page (:func:`first_part_reserved`)."""
    return is_hub_repo_id(name) and not first_part_reserved(name)


def hub_area_url_short(url: str) -> bool:
    """Whether *url* is a Hub URL of a repository area
    (:data:`HUB_GIT_AREAS`) that is short of ``<area>/<owner>/<name>``
    (``/kernels/<org>``, which the Hub answers with ``/<org>/kernels``, or
    ``/spaces``): no repository to clone. *url* is one ``urlsplit``
    parses."""
    parts = urlsplit(url.strip())
    segments = [part for part in parts.path.split("/") if part]
    return (
        _HUB_HOST.fullmatch(parts.hostname or "") is not None
        and bool(segments)
        and segments[0].lower() in HUB_GIT_AREAS
        and len(segments) < 3
    )
