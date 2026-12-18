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
from collections.abc import Iterable
from typing import TYPE_CHECKING, Final, TypeGuard

from pitloom.core.base_models import stated_base_models
from pitloom.core.hub_areas import HUB_ONE_PART_URL_RE, is_hub_model_id
from pitloom.core.hub_repo_id import hub_repo_key, is_hub_repo_id
from pitloom.core.model_name_cap import cap_model_name
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.core.url_masking import (
    sanitize_url,
    split_userinfo,
    strip_secret_params,
)
from pitloom.extract.remote._hub_url import parse_hf_model_id

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = [
    "base_model_identity",
    "base_model_key",
    "draws_a_base_model",
    "drawn_base_keys",
    "name_keys",
    "spellings",
]

_HUB: Final = "https://huggingface.co"
_URL_RE: Final = re.compile(r"https?://", re.IGNORECASE)
_URL_TAIL_RE: Final = re.compile(r"[?#]")


def _is_model_id(hub_id: str | None) -> TypeGuard[str]:
    """Whether *hub_id* is a Hub model's repository id: an id whose first
    part is no other repository area and no site page
    (:func:`~pitloom.core.hub_areas.is_hub_model_id`)."""
    return hub_id is not None and is_hub_model_id(hub_id)


def base_model_key(base_model_str: str) -> tuple[str, str | None]:
    """What names the base model *base_model_str* (surrounding white space
    apart), and its locator: a repository id is its own key, a Hub URL that
    model's id (so the URL and the id of one model meet), both at the Hub's
    canonical URL, read without the URL's user information; any other URL
    (a Hub site page too) is its locator as written, less the trailing
    slashes of one with no query and no fragment, and is named by
    :func:`_url_name`, with no locator when it states no host; any other
    text (``o/m@main``, ``hf.co/o/m``, a plain name) names itself and
    states no locator."""
    text = base_model_str.strip()
    if not _URL_RE.match(text):
        return text, f"{_HUB}/{text}" if _is_model_id(text) else None
    bare = _without_userinfo(text)
    hub_id = parse_hf_model_id(bare)
    one_part = HUB_ONE_PART_URL_RE.fullmatch(bare)  # a link to ``gpt2``
    if one_part is not None and is_hub_repo_id(one_part.group(1)):
        hub_id = one_part.group(1)
    if _is_model_id(hub_id):
        return hub_id, f"{_HUB}/{hub_id}"
    name, hosted = _url_name(bare)
    if not hosted:
        return name, None
    return name, text if _URL_TAIL_RE.search(text) else text.rstrip("/")


def _without_userinfo(url: str) -> str:
    """*url* without its user information."""
    # The split follows git's rule (split_userinfo), a backslash included:
    # the host is what git would connect to.
    return (split_userinfo(url) or (url,))[0]


def _url_name(bare: str) -> tuple[str, bool]:
    """What names the model at *bare* (``http(s)://...``, no user
    information: :func:`_without_userinfo`), and whether it states a host:
    *bare* with each credential parameter of its query and fragment
    written as its name alone
    (:func:`~pitloom.core.url_masking.strip_secret_params`: a name and the
    spdxId made of it are never masked, so they hold no such value), and
    without the trailing slashes of its path when it states a host. Any
    other parameter is kept: two URLs that differ by ``?id=`` are two
    models; a query or fragment that still holds a credential (a URL
    with user information as a value) is left out whole. With no host
    (``https://``, ``https:///m``) it is a plain text, no locator."""
    masked = strip_secret_params(bare)
    tail = _URL_TAIL_RE.search(masked)
    cut = len(masked) if tail is None else tail.start()
    if sanitize_url(masked) != masked:
        masked = masked[:cut]
    head = masked[:cut]
    scheme = _URL_RE.match(head)
    if scheme is None or head.startswith("/", scheme.end()):
        return masked, False
    path = head.rstrip("/")
    if len(path) <= scheme.end():
        return masked, False
    return path + masked[cut:], True


def spellings(key: str) -> frozenset[str]:
    """The names a package of the model *key* (:func:`base_model_key`) can
    have: cut to the name cap or not, escaped (as a package already
    finished is) or not."""
    names = {key, cap_model_name(key)}
    return frozenset(names | {escape_display_controls(name) for name in names})


def name_keys(key: str) -> frozenset[str]:
    """:func:`spellings` of *key*, each as a package's name is compared
    (:func:`~pitloom.core.hub_repo_id.hub_repo_key`)."""
    return frozenset(hub_repo_key(name) for name in spellings(key))


def base_model_identity(text: str) -> frozenset[str]:
    """The keys the base model *text* states is compared by
    (:func:`name_keys` of :func:`base_model_key`): two texts name one model
    when they share one. *text* is not blank (a blank one names none)."""
    return name_keys(base_model_key(text)[0])


def drawn_base_keys(
    texts: Iterable[str], own_key: str
) -> tuple[list[tuple[str, str | None]], bool]:
    """The base models of *texts* that are drawn, each a package and a
    ``descendantOf``: the key and locator (:func:`base_model_key`) of each
    text that names one, in order, but one naming the model itself (whose
    package name compares as *own_key*); and whether one did. The one rule
    of what is drawn: the assembler draws by it, and a fact that rests on a
    drawn base (a relation, the role it implies) asks it."""
    keys: list[tuple[str, str | None]] = []
    own = False
    for text in texts:
        key, url = base_model_key(text)
        if not key:  # a blank one states none
            continue
        if own_key in name_keys(key):
            own = True
            continue
        keys.append((key, url))
    return keys, own


def draws_a_base_model(model: AiModelMetadata) -> bool:
    """Whether *model*'s SBOM draws a base model for it
    (:func:`drawn_base_keys` of the base models it states, its own name
    being :meth:`~pitloom.core.ai_metadata.AiModelMetadata.resolve_name`'s)."""
    own_key = hub_repo_key(model.resolve_name()[0])
    return bool(drawn_base_keys(stated_base_models(model), own_key)[0])
