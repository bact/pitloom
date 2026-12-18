# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Base-model lineage of an AI model package: each base model's package (one
in the document, or a stub) and the ``descendantOf`` relationship to it.

See also: :mod:`pitloom.assemble.spdx3._ai_package` for the package itself.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Collection
from typing import Final, TypeGuard

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_package import (
    _LineageContext,
    _model_where,
    cap_related_name,
)
from pitloom.assemble.spdx3._display_text import BASE_MODEL, BASE_MODEL_RELATIONSHIP
from pitloom.core.ai_metadata import (
    AiModelMetadata,
)
from pitloom.core.base_models import stated_base_models
from pitloom.core.hub_areas import HUB_ONE_PART_URL_RE, is_hub_model_id
from pitloom.core.hub_repo_id import hub_repo_key, is_hub_repo_id
from pitloom.core.model_name_cap import (
    cap_model_name,
)
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.core.url_masking import (
    sanitize_url,
    split_userinfo,
    strip_secret_params,
)
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.extract.remote.huggingface import parse_hf_model_id
from pitloom.messages import emit
from pitloom.messages.model_fields import MODEL_FIELD_INVALID_OWN_BASE

log = logging.getLogger(__name__)

_HUB: Final = "https://huggingface.co"
_URL_RE: Final = re.compile(r"https?://", re.IGNORECASE)
_URL_TAIL_RE: Final = re.compile(r"[?#]")


def _is_model_id(hub_id: str | None) -> TypeGuard[str]:
    """Whether *hub_id* is a Hub model's repository id: an id whose first
    part is no other repository area and no site page
    (:func:`~pitloom.core.hub_areas.is_hub_model_id`)."""
    return hub_id is not None and is_hub_model_id(hub_id)


def _base_model_key(base_model_str: str) -> tuple[str, str | None]:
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


def _spellings(key: str) -> frozenset[str]:
    """The names a package of the model *key* (:func:`_base_model_key`) can
    have: cut to the name cap or not, escaped (as a package already
    finished is) or not."""
    names = {key, cap_model_name(key)}
    return frozenset(names | {escape_display_controls(name) for name in names})


def name_keys(key: str) -> frozenset[str]:
    """:func:`_spellings` of *key*, each as :func:`name_key` compares it."""
    return frozenset(hub_repo_key(name) for name in _spellings(key))


def name_key(package: spdx3.ai_AIPackage) -> str:
    """What *package*'s name is compared by: a Hub repository id in any
    letter case is one model
    (:func:`~pitloom.core.hub_repo_id.hub_repo_key`: ``Org-A/Llama`` is
    ``org-a/llama``), any other name is itself."""
    return hub_repo_key(str(package.name))


def find_or_create_base_pkg(
    key: str, url: str | None, ctx: _LineageContext, ai_model: AiModelMetadata
) -> tuple[str, spdx3.ai_AIPackage | None]:
    """Find the base model package named *key* (:func:`_base_model_key`)
    in any letter case of a Hub id (:func:`name_keys`), so two cards'
    spellings of one Hub id share one stub: of several, one spelt as *key*
    (:func:`_spellings`), then the lowest spdxId (the document's object set
    has no order). Else create a stub of that name that points at *url* (no
    locator when ``None``); return its spdxId and the package when created.
    Only the whole key finds a package (two owners' models share a last
    segment). Every stub carries the external reference commented
    :data:`~pitloom.core.model_stub.BASE_MODEL_REF_COMMENT`, the mark the
    ID registry leaves it out by."""
    exact, names = _spellings(key), name_keys(key)
    found = [
        (str(obj.name) not in exact, require_spdx_id(obj))
        for obj in ctx.exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage) and name_key(obj) in names
    ]
    if found:
        return min(found)[1], None

    pkg_name = cap_related_name(key, "base model name", ai_model)
    base_spdx_id = generate_spdx_id(
        f"AIPackage-{pkg_name}", doc_name=ctx.doc_name, doc_uuid=ctx.doc_uuid
    )
    base_pkg = spdx3.ai_AIPackage(
        spdxId=base_spdx_id,
        name=pkg_name,
        creationInfo=ctx.creation_info,
    )
    ref = spdx3.ExternalRef(comment=BASE_MODEL_REF_COMMENT)
    if url is not None:
        ref.externalRefType = spdx3.ExternalRefType.altWebPage
        ref.locator = [url]
    base_pkg.externalRef.append(ref)
    ctx.exporter.add_package(base_pkg)
    return base_spdx_id, base_pkg


def _add_base_model_lineage(
    ai_pkg: spdx3.ai_AIPackage,
    ai_model: AiModelMetadata,
    ctx: _LineageContext,
) -> list[tuple[str, spdx3.Element]]:
    """Add a native descendantOf Relationship linking ai_pkg to each of its
    base models; return the elements created, labelled for
    :func:`finish_ai_package`. A base that names the model itself is no
    link, with one ``WARNING:``."""
    return base_model_lineage_from(
        require_spdx_id(ai_pkg), name_key(ai_pkg), ai_model, ctx
    )


def base_model_lineage_from(
    from_id: str,
    own_key: str,
    ai_model: AiModelMetadata,
    ctx: _LineageContext,
    only: Collection[str] | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """:func:`_add_base_model_lineage` from the package *from_id* whose
    name compares as *own_key* (:func:`~pitloom.core.hub_repo_id.hub_repo_key`
    of it): for a caller that has no package object (an enrichment
    fragment names one of another document). *only*: draw the base models
    of these texts alone (``None``: every one).

    One ``descendantOf`` per base model package, in stated order: two
    spellings of one model (its Hub URL and id, two letter cases of its id)
    find one package and give one relationship, the first's. Each carries
    the model's relation (``base_model_relation:<relation>``), when one is
    stated."""
    keys = []
    for text in stated_base_models(ai_model):
        key, url = _base_model_key(text)
        if key and (only is None or text in only):  # a blank one states none
            keys.append((key, url))
    if any(own_key in name_keys(key) for key, _ in keys):
        # Never its own base, nor a twin stub: said once, whatever the count.
        fmt, where = _model_where(ai_model)
        emit(log, MODEL_FIELD_INVALID_OWN_BASE, logging.WARNING, format=fmt, file=where)
    created: list[tuple[str, spdx3.Element]] = []
    drawn: set[str] = set()
    for key, url in keys:
        if own_key in name_keys(key):
            continue
        base_spdx_id, base_pkg = find_or_create_base_pkg(key, url, ctx, ai_model)
        if base_pkg is not None:
            created.append((BASE_MODEL, base_pkg))
        if base_spdx_id not in drawn:
            drawn.add(base_spdx_id)
            created += _lineage_edge(from_id, base_spdx_id, ai_model, ctx)
    return created


def _lineage_edge(
    from_id: str, base_spdx_id: str, ai_model: AiModelMetadata, ctx: _LineageContext
) -> list[tuple[str, spdx3.Element]]:
    """The ``descendantOf`` from *from_id* to *base_spdx_id*, its comment
    *ai_model*'s relation when one is stated, added to the document of
    *ctx*; labelled, or none when it cannot be built."""
    rel = build_relationship(
        from_id=from_id,
        to_ids=[base_spdx_id],
        rel_type=spdx3.RelationshipType.descendantOf,
        doc_name=ctx.doc_name,
        doc_uuid=ctx.doc_uuid,
        creation_info=ctx.creation_info,
        id_suffix="Relationship-lineage",
    )
    if not rel:
        return []
    relation = ai_model.base_model_relation or ai_model.extra_data.get(
        "hf.base_model_relation"
    )
    if relation:
        rel.comment = f"base_model_relation:{relation}"
    ctx.exporter.add_relationship(rel)
    return [(BASE_MODEL_RELATIONSHIP, rel)]
