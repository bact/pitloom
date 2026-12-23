# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The parts of a Hugging Face Hub model URL, read from its text alone: the
model id it names, the revision and the file a page of it names. No
request, no local path, no message: what a route refuses or says is in
:mod:`pitloom.extract.remote._hub_url`.

See also: :mod:`pitloom.core.hub_areas` (the reserved first parts) and
:mod:`pitloom.core.base_model_key` (a base model's name and locator).
"""

from __future__ import annotations

import re
from typing import Final
from urllib.parse import unquote

from pitloom.core.asked_address import asked_text
from pitloom.core.hub_areas import HUB_GIT_AREAS, HUB_HOST_PATTERN, HUB_URL_FLAGS

__all__ = [
    "DEFAULT_BRANCH_NAMES",
    "HUB_MODEL_URL_RE",
    "asked_of_hub_url",
    "hub_url_model_id",
    "url_path",
    "url_revision",
]

#: A full Hub model URL: ``https://huggingface.co/owner/name[/anything]``,
#: also as http, ``www.huggingface.co`` or ``hf.co``, in any ASCII case of
#: the scheme and host; the ``owner/name`` its group. A Space, a dataset or
#: a kernel (``HUB_GIT_AREAS``) is a Git repository, not a model.
HUB_MODEL_URL_RE: Final = re.compile(
    rf"https?://{HUB_HOST_PATTERN}/"
    rf"(?!(?:{'|'.join(sorted(map(re.escape, HUB_GIT_AREAS)))})/)"
    r"([^/?#]+/[^/?#]+?)(?:[/?#].*)?$",
    HUB_URL_FLAGS,
)

#: The first part of a model page's path after the model id
#: (``<id>/tree/main``, ``<id>/blob/main/README.md``): the Hub's page kinds.
_PAGE_SEGMENTS: Final = frozenset(
    {
        "blame",
        "blob",
        "commit",
        "commits",
        "discussions",
        "edit",
        "raw",
        "resolve",
        "settings",
        "tree",
    }
)
#: The path segment that starts the rest of a Hub URL after ``owner/name``.
_NEXT_SEGMENT_RE: Final = re.compile(r"/([^/?#]+)")
#: The page kinds whose next segment is a revision (a branch, tag or
#: commit): ``<id>/tree/<rev>``, ``<id>/blob/<rev>/<file>``,
#: ``<id>/commit/<sha>``.
_REVISION_PAGES: Final = _PAGE_SEGMENTS - {"discussions", "settings"}
#: The spellings of the Hub's default branch (percent-decoded): a URL naming
#: one asks for what is read anyway, and a base model at it is the model.
DEFAULT_BRANCH_NAMES: Final = frozenset({"main", "refs/heads/main"})


def _legacy_page_id(url_match: re.Match[str]) -> str | None:
    """The one-part model id a Hub URL matched by :data:`HUB_MODEL_URL_RE`
    names, or ``None``: its path is ``<id>/<page>/<part>`` where ``<page>``
    is one of :data:`_PAGE_SEGMENTS` and ``<part>`` is not (a revision, a
    commit). ``<owner>/tree/tree/main`` is a page of the model
    ``<owner>/tree``: the part after a page is never a page itself."""
    first, second = url_match.group(1).split("/")
    rest = url_match.string[url_match.end(1) :]
    part = _NEXT_SEGMENT_RE.match(rest)
    if second not in _PAGE_SEGMENTS or part is None:
        return None
    return None if part.group(1) in _PAGE_SEGMENTS else first


def hub_url_model_id(source: str) -> str | None:
    """The repository id the Hub model URL *source* (stripped) names, as
    written: its ``owner/name``, or the one-part id of a page of a model
    the Hub keeps under one (``https://huggingface.co/gpt2/tree/main``:
    :func:`_legacy_page_id`); ``None`` for any other text. Whether the id
    is one a model can have is the caller's to check."""
    url_match = HUB_MODEL_URL_RE.match(source)
    if url_match is None:
        return None
    return _legacy_page_id(url_match) or url_match.group(1)


def _page_parts(source: str) -> list[str] | None:
    """The path parts of the Hub model URL *source* after its model id, from
    its page kind on (``tree``, ``main``, ``sub``), a one-part id's
    (``gpt2/tree/<rev>``) too; ``None`` when it names no revision page
    (:data:`_REVISION_PAGES`) or nothing after one."""
    url_match = HUB_MODEL_URL_RE.match(source.strip())
    if url_match is None:
        return None
    rest = re.split(r"[?#]", url_match.string[url_match.end(1) :], maxsplit=1)[0]
    segments = [part for part in rest.split("/") if part]
    if _legacy_page_id(url_match) is not None:
        segments = [url_match.group(1).split("/")[1], *segments]
    if len(segments) < 2 or segments[0] not in _REVISION_PAGES:
        return None
    return segments


def _revision_width(segments: list[str]) -> int:
    """How many of *segments* (from :func:`_page_parts`) after the page kind
    are the revision: a Hub ref ``refs/<kind>/<name>`` (``refs/pr/1``) is
    three, any other one."""
    return 3 if segments[1] == "refs" and len(segments) >= 4 else 1


def url_revision(source: str) -> str | None:
    """The revision a Hub model URL names after a page kind
    (``<id>/tree/<rev>``, ``<id>/blob/<rev>/<file>``, ``<id>/commit/<sha>``,
    a one-part id's ``gpt2/tree/<rev>`` too), as written; a Hub ref
    ``refs/<kind>/<name>`` (``refs/pr/1``) is three segments. ``None`` when it
    names none, or ``main`` or ``refs/heads/main`` (percent-decoded), the
    Hub's default branch."""
    segments = _page_parts(source)
    if segments is None:
        return None
    revision = "/".join(segments[1 : 1 + _revision_width(segments)])
    return None if unquote(revision) in DEFAULT_BRANCH_NAMES else revision


def url_path(source: str) -> str | None:
    """The file or directory a Hub model URL names after its page kind and
    revision (``<id>/resolve/<rev>/<file>``, ``<id>/tree/<rev>/<dir>``), as
    written; ``None`` when it names none (``<id>/tree/main``, a commit
    page)."""
    segments = _page_parts(source)
    if segments is None or segments[0] == "commit":
        return None
    return "/".join(segments[1 + _revision_width(segments) :]) or None


def asked_of_hub_url(source: str, read: str | None) -> dict[str, str] | None:
    """What the run record keeps of the Hub target *source* (key ``asked``)
    when it names a revision other than *read*, the commit the model's files
    were read at (``None``: not known): the repository's address as typed,
    without the page's part (``target``), and the revision as written
    (``revision``), an access token's shape in either masked. ``None`` when
    it names no revision (:func:`url_revision`), or the commit read."""
    text = source.strip()
    revision = url_revision(text)
    url_match = HUB_MODEL_URL_RE.match(text)
    if url_match is None or revision is None or revision.lower() == read:
        return None
    return {
        "target": asked_text(text[: url_match.end(1)]),
        "revision": asked_text(revision),
    }
