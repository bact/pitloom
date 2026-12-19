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
from urllib.parse import unquote, urlsplit

from pitloom.core.hub_repo_id import is_hub_repo_id

__all__ = [
    "HUB_BASE_URL",
    "HUB_GIT_AREAS",
    "HUB_HOST_PATTERN",
    "HUB_NOT_OWNERS",
    "HUB_ONE_PART_URL_RE",
    "HUB_SITE_PAGES",
    "HUB_URL_FLAGS",
    "first_part_reserved",
    "hub_area_url_short",
    "hub_url_dot_segment",
    "is_hub_git_area",
    "is_hub_host",
    "is_hub_model_id",
]

#: The Hub's canonical base URL: a model's page is ``<this>/<id>``.
HUB_BASE_URL: Final = "https://huggingface.co"
#: The Hub's hosts (``huggingface.co``, its ``www.`` form and the ``hf.co``
#: short name), as a pattern that matches them in any ASCII case, its flags
#: inline: a Unicode lookalike (``huggıngface.co``, with U+0131) is none.
HUB_HOST_PATTERN: Final = r"(?ai:(?:www\.)?(?:huggingface|hf)\.co)"
#: The flags of every pattern matching a Hub URL: any case, ASCII only (with
#: Unicode case folding, ``ı`` matches ``i`` and ``ſ`` matches ``s``).
HUB_URL_FLAGS: Final = re.IGNORECASE | re.ASCII
_HUB_HOST: Final = re.compile(HUB_HOST_PATTERN)
#: A Hub URL of one path part (a trailing ``/``, a query or a fragment
#: aside), the part its group: ``/gpt2``. Use it with ``fullmatch``.
HUB_ONE_PART_URL_RE: Final = re.compile(
    rf"https?://{HUB_HOST_PATTERN}/([^/?#]+)/?(?:[?#].*)?", HUB_URL_FLAGS
)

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


def is_hub_host(host: str) -> bool:
    """Whether *host* is one of the Hub's hosts (:data:`HUB_HOST_PATTERN`),
    in any ASCII case. *host* is a URL's whole ``netloc`` or its ``hostname``: a
    netloc with a port or credentials is no Hub host."""
    return _HUB_HOST.fullmatch(host) is not None


def _ascii_folded(part: str) -> str:
    """*part* in lower case when it is all ASCII, else as given, so it
    matches none of the (ASCII) names here: ``str.lower`` folds the Kelvin
    sign (U+212A) to ``k``, which the Hub does not."""
    return part.lower() if part.isascii() else part


def is_hub_git_area(part: str) -> bool:
    """Whether the Hub path part *part*, ASCII-folded, is one of
    :data:`HUB_GIT_AREAS` (``spaces``, ``Datasets``; not ``\u212aernels``)."""
    return _ascii_folded(part) in HUB_GIT_AREAS


def first_part_reserved(path: str) -> bool:
    """Whether the first part of the Hub path or id *path* (up to its first
    ``/``), ASCII-folded, is in :data:`HUB_NOT_OWNERS`."""
    return _ascii_folded(path.split("/", 1)[0]) in HUB_NOT_OWNERS


def is_hub_model_id(name: str) -> bool:
    """Whether *name* is a Hub model's repository id: a repository id
    (:func:`~pitloom.core.hub_repo_id.is_hub_repo_id`) whose first part is
    no other repository area and no site page (:func:`first_part_reserved`)."""
    return is_hub_repo_id(name) and not first_part_reserved(name)


#: The Hub's page kinds after a repository's id (``<id>/tree/<rev>``,
#: ``<id>/blob/<rev>/<file>``): what follows is no part of the id.
_HUB_PAGE_KINDS: Final = frozenset(
    {"tree", "blob", "resolve", "raw", "commit", "commits", "edit"}
)


def _repository_parts(segments: list[str]) -> list[str]:
    """The parts of the Hub repository path *segments* (the area first)
    before the first page kind (:data:`_HUB_PAGE_KINDS`) that has a part
    after it: ``spaces/o/tree/main`` is ``spaces/o``, while a repository
    named ``tree`` (``spaces/o/tree``) keeps it. A Space or kernel has an
    owner part, and a dataset's may have one, so a page kind is looked for
    from the name position (index 2): ``spaces/tree/foo`` and
    ``datasets/raw/data`` are owners named ``tree`` and ``raw``, while
    ``datasets/squad/tree/main`` is the one-part ``datasets/squad``."""
    for index in range(2, len(segments) - 1):
        if segments[index] in _HUB_PAGE_KINDS:
            return segments[:index]
    return segments


def hub_area_url_short(url: str) -> bool:
    """Whether *url* is a Hub URL of a repository area
    (:data:`HUB_GIT_AREAS`, :func:`is_hub_git_area`) that names no
    repository to clone: the area alone (``/spaces``), or a Space or kernel
    short of ``<area>/<owner>/<name>`` (``/kernels/<org>``, which the Hub
    answers with ``/<org>/kernels``), counted before a page kind
    (``/kernels/<org>/tree/main``, ``/spaces/<org>/blob/main/app.py``: the
    repository part, :func:`_repository_parts`). A dataset may still have a
    legacy one-part id (``/datasets/squad``), so ``/datasets/<name>`` is not
    short. *url* is one ``urlsplit`` parses."""
    parts = urlsplit(url.strip())
    segments = [part for part in parts.path.split("/") if part]
    if not is_hub_host(parts.hostname or "") or not segments:
        return False
    if not is_hub_git_area(segments[0]):
        return False
    needed = 2 if _ascii_folded(segments[0]) == "datasets" else 3
    return len(_repository_parts(segments)) < needed


def hub_url_dot_segment(url: str) -> bool:
    """Whether *url* is a Hub URL a part of whose path, percent-decoded, is
    ``.`` or ``..``: a client collapses it, so the path it reaches is not
    the one its parts name (``/spaces/../o/m`` is the model ``o/m``,
    ``/spaces/./o`` the short ``/spaces/o``). Every Hub route refuses one
    before reading its parts. *url* is one ``urlsplit`` parses."""
    parts = urlsplit(url.strip())
    if not is_hub_host(parts.hostname or ""):
        return False
    return any(unquote(part) in (".", "..") for part in parts.path.split("/"))
