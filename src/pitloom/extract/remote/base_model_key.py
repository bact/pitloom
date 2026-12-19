# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What names a base model a source states, the one rule every route
shares: the name of its package (a Hub URL is that model's id, a credential
never part of it), its locator, and the keys two spellings of one model
meet by. The assembler names packages by it, and an enrichment run decides
by it which base models are new.

See also: :mod:`pitloom.assemble.spdx3._ai_base_model` (the packages and
the relationships) and :mod:`pitloom.core.base_models` (each base model a
source states once, by its text).
"""

from __future__ import annotations

import re
from typing import Final, TypeGuard
from urllib.parse import unquote

from pitloom.core.hub_areas import HUB_ONE_PART_URL_RE, is_hub_model_id
from pitloom.core.hub_repo_id import hub_repo_key, is_hub_repo_id
from pitloom.core.model_name_cap import cap_model_name
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.core.url_masking import (
    sanitize_url,
    split_userinfo,
    strip_secret_params,
)
from pitloom.extract.remote._hub_url import parse_hf_model_id, url_revision

__all__ = [
    "base_model_identity",
    "base_model_key",
    "hub_model_of",
    "name_keys",
    "package_key",
    "spellings",
]

_HUB: Final = "https://huggingface.co"
_URL_RE: Final = re.compile(r"https?://", re.IGNORECASE)
_URL_TAIL_RE: Final = re.compile(r"[?#]")
#: A Hub model id at a revision, as a text states it: ``owner/name@<rev>``.
_AT_REVISION_RE: Final = re.compile(r"([^@\s/]+/[^@\s/]+)@([^@\s?#]+)")
#: The scheme and authority of a URL with no user information, and the rest.
_AUTHORITY_RE: Final = re.compile(
    r"(https?)://([^/?#]+)(.*)", re.IGNORECASE | re.DOTALL
)
#: The port each scheme connects to when a URL names none.
_DEFAULT_PORTS: Final = {"http": "80", "https": "443"}
#: The spellings of the Hub's default branch: no revision of a model.
_DEFAULT_BRANCH_NAMES: Final = frozenset({"main", "refs/heads/main"})


def _is_model_id(hub_id: str | None) -> TypeGuard[str]:
    """Whether *hub_id* is a Hub model's repository id: an id whose first
    part is no other repository area and no site page
    (:func:`~pitloom.core.hub_areas.is_hub_model_id`)."""
    return hub_id is not None and is_hub_model_id(hub_id)


def _at_revision(hub_id: str, revision: str | None) -> tuple[str, str]:
    """The name and locator of the model *hub_id* at *revision* (``None``,
    or the Hub's default branch: the model itself)."""
    if revision is None or unquote(revision) in _DEFAULT_BRANCH_NAMES:
        return hub_id, f"{_HUB}/{hub_id}"
    return f"{hub_id}@{revision}", f"{_HUB}/{hub_id}/tree/{revision}"


def base_model_key(base_model_str: str) -> tuple[str, str | None]:
    """What names the base model *base_model_str* (surrounding white space
    apart), and its locator: a repository id is its own key, a Hub URL that
    model's id (so the URL and the id of one model meet), both at the Hub's
    canonical URL, read without the URL's user information; a revision
    other than the default branch is part of the name, in either spelling
    (``owner/name@<rev>`` and a page URL ``.../tree/<rev>`` are
    ``owner/name@<rev>``, at the revision's page). Any other URL (a Hub
    site page too) is its locator as written, less the trailing slashes of
    one with no query and no fragment, and is named by :func:`_url_name`,
    with no locator when it states no host; any other text (``hf.co/o/m``,
    a plain name) names itself and states no locator."""
    text = base_model_str.strip()
    if not _URL_RE.match(text):
        at = _AT_REVISION_RE.fullmatch(text)
        if at is not None and _is_model_id(at.group(1)):
            return _at_revision(at.group(1), at.group(2))
        return text, f"{_HUB}/{text}" if _is_model_id(text) else None
    bare = _normal_authority(_without_userinfo(text))
    hub_id = parse_hf_model_id(bare)
    one_part = HUB_ONE_PART_URL_RE.fullmatch(bare)  # a link to ``gpt2``
    if one_part is not None and is_hub_repo_id(one_part.group(1)):
        hub_id = one_part.group(1)
    if _is_model_id(hub_id):
        return _at_revision(hub_id, url_revision(bare))
    name, hosted = _url_name(bare)
    if not hosted:
        return name, None
    return name, text if _URL_TAIL_RE.search(text) else text.rstrip("/")


def hub_model_of(base_model_str: str) -> str | None:
    """The Hub model id the base model *base_model_str* names (a Hub URL's
    id), at the default branch; ``None`` for any other text (a plain name,
    another site's URL, a model at a revision)."""
    key = base_model_key(base_model_str)[0]
    return key if _is_model_id(key) else None


def _without_userinfo(url: str) -> str:
    """*url* without its user information."""
    # The split follows git's rule (split_userinfo), a backslash included:
    # the host is what git would connect to.
    return (split_userinfo(url) or (url,))[0]


def _normal_authority(url: str) -> str:
    """*url* (no user information) with its scheme and host in lower case
    and without the port its scheme connects to by default (RFC 3986: two
    URLs that differ only so name one resource); one with no host as
    written."""
    parts = _AUTHORITY_RE.fullmatch(url)
    if parts is None:
        return url
    scheme, authority, rest = parts.group(1).lower(), parts.group(2), parts.group(3)
    host, colon, port = authority.lower().rpartition(":")
    authority = authority.lower()
    if colon and port == _DEFAULT_PORTS[scheme] and not host.endswith(":"):
        authority = host
    return f"{scheme}://{authority}{rest}"


def _url_name(bare: str) -> tuple[str, bool]:
    """What names the model at *bare* (``http(s)://...``, no user
    information: :func:`_without_userinfo`; scheme and host as
    :func:`_normal_authority` writes them), and whether it states a host:
    *bare* with each credential parameter of its query and fragment
    written as its name alone
    (:func:`~pitloom.core.url_masking.strip_secret_params`: a name and the
    spdxId made of it are never masked, so they hold no such value) and
    any other credential in them masked
    (:func:`~pitloom.core.url_masking.sanitize_url`: a URL with user
    information as a value), and without the trailing slashes of its path
    when it states a host. Any other parameter is kept: two URLs that
    differ by ``?id=`` are two models; two that differ only by a
    credential's value are one. With no host (``https://``,
    ``https:///m``) it is a plain text, no locator."""
    masked = sanitize_url(strip_secret_params(bare))
    tail = _URL_TAIL_RE.search(masked)
    cut = len(masked) if tail is None else tail.start()
    head = masked[:cut]
    scheme = _URL_RE.match(head)
    if scheme is None or head.startswith("/", scheme.end()):
        return masked, False
    path = head.rstrip("/")
    if len(path) <= scheme.end():
        return masked, False
    return path + masked[cut:], True


def package_key(name: str) -> str:
    """What a base model package's *name* is compared by: a Hub id in any
    letter case is one model
    (:func:`~pitloom.core.hub_repo_id.hub_repo_key`: ``Org-A/Llama`` is
    ``org-a/llama``), and so is the id of ``owner/name@<rev>``, its
    revision as written; any other name is itself."""
    at = _AT_REVISION_RE.fullmatch(name)
    if at is not None and _is_model_id(at.group(1)):
        return f"{hub_repo_key(at.group(1))}@{at.group(2)}"
    return hub_repo_key(name)


def spellings(key: str) -> frozenset[str]:
    """The names a package of the model *key* (:func:`base_model_key`) can
    have: cut to the name cap or not, escaped (as a package already
    finished is) or not."""
    names = {key, cap_model_name(key)}
    return frozenset(names | {escape_display_controls(name) for name in names})


def name_keys(key: str) -> frozenset[str]:
    """:func:`spellings` of *key*, each as a package's name is compared
    (:func:`package_key`)."""
    return frozenset(package_key(name) for name in spellings(key))


def base_model_identity(text: str) -> frozenset[str]:
    """The keys the base model *text* states is compared by
    (:func:`name_keys` of :func:`base_model_key`): two texts name one model
    when they share one. *text* is not blank (a blank one names none)."""
    return name_keys(base_model_key(text)[0])
