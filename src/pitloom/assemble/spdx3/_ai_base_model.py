# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Base-model lineage of an AI model package: the base model's package (one
in the document, or a stub) and the ``descendantOf`` relationship to it.

See also: :mod:`pitloom.assemble.spdx3._ai_package` for the package itself.
"""

from __future__ import annotations

import logging
import re
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_package import (
    _LineageContext,
    _model_where,
    cap_related_name,
)
from pitloom.assemble.spdx3._display_text import BASE_MODEL, BASE_MODEL_RELATIONSHIP
from pitloom.core.ai_metadata import AiModelMetadata, cap_model_name
from pitloom.core.dataset_names import is_hub_repo_id
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.extract.remote.git_url import HUB_HOST_PATTERN
from pitloom.extract.remote.huggingface import parse_hf_model_id
from pitloom.messages import emit
from pitloom.messages.model_fields import MODEL_FIELD_INVALID_OWN_BASE

log = logging.getLogger(__name__)

_HUB: Final = "https://huggingface.co"
_URL_RE: Final = re.compile(r"https?://", re.IGNORECASE)
#: A Hub URL of one path segment, as :func:`parse_hf_model_id` reads the
#: host: the page of a model with a one-part id (``gpt2``), unless a site page.
_ONE_PART_URL_RE: Final = re.compile(
    rf"https?://{HUB_HOST_PATTERN}/([^/?#]+)/?(?:[?#].*)?", re.IGNORECASE
)
#: First path segments of the Hub that are no model's owner or one-part id:
#: the other repository areas and the site's own pages.
_NOT_REPOS: Final = frozenset(
    {
        *("api", "blog", "chat", "collections", "datasets", "docs"),
        *("enterprise", "join", "login", "models", "new", "organizations"),
        *("papers", "posts", "pricing", "search", "settings", "spaces", "tasks"),
    }
)


def _base_model_key(base_model_str: str) -> tuple[str, str]:
    """What names the base model *base_model_str* (surrounding white space
    apart), and its locator: a repository id is its own key, a Hub URL that
    model's id (so the URL and the id of one model meet), both at the Hub's
    canonical URL; any other URL (a Hub site page too) is both, less
    trailing slashes."""
    text = base_model_str.strip()
    if not _URL_RE.match(text):
        return text, f"{_HUB}/{text}"
    hub_id = parse_hf_model_id(text)
    one_part = _ONE_PART_URL_RE.fullmatch(text)
    if one_part is not None and is_hub_repo_id(one_part.group(1)):
        hub_id = one_part.group(1)
    if hub_id is not None and hub_id.split("/")[0].lower() not in _NOT_REPOS:
        return hub_id, f"{_HUB}/{hub_id}"
    url = text.rstrip("/")
    return url, url


def _spellings(key: str) -> set[str]:
    """The names a package of the model *key* can have: cut to the name cap
    or not, escaped (as a package already finished is) or not."""
    names = {key, cap_model_name(key)}
    return names | {escape_display_controls(name) for name in names}


def _find_or_create_base_pkg(
    key: str, url: str, ctx: _LineageContext, ai_model: AiModelMetadata
) -> tuple[str, spdx3.ai_AIPackage | None]:
    """Find the base model package named *key* (:func:`_base_model_key`),
    or create a stub of that name that points at *url*; return its spdxId
    and the package when created. Only the whole key finds a package (two
    owners' models share a last segment)."""
    names = _spellings(key)
    for obj in ctx.exporter.object_set.objects:
        if isinstance(obj, spdx3.ai_AIPackage) and obj.name in names:
            return require_spdx_id(obj), None

    pkg_name = cap_related_name(key, "base model name", ai_model)
    base_spdx_id = generate_spdx_id(
        f"AIPackage-{pkg_name}", doc_name=ctx.doc_name, doc_uuid=ctx.doc_uuid
    )
    base_pkg = spdx3.ai_AIPackage(
        spdxId=base_spdx_id,
        name=pkg_name,
        creationInfo=ctx.creation_info,
    )
    base_pkg.externalRef.append(
        spdx3.ExternalRef(
            externalRefType=spdx3.ExternalRefType.altWebPage,
            locator=[url],
            comment="Base model repository",
        )
    )
    ctx.exporter.add_package(base_pkg)
    return base_spdx_id, base_pkg


def _add_base_model_lineage(
    ai_pkg: spdx3.ai_AIPackage,
    ai_model: AiModelMetadata,
    ctx: _LineageContext,
) -> list[tuple[str, spdx3.Element]]:
    """Add native descendantOf Relationship linking ai_pkg to its base model;
    return the elements created, labelled for :func:`finish_ai_package`. A
    base that names the model itself is no link, with one ``WARNING:``."""
    base_model_id = ai_model.base_model or ai_model.extra_data.get("hf.base_model")
    if not base_model_id:
        return []

    created: list[tuple[str, spdx3.Element]] = []
    key, url = _base_model_key(str(base_model_id))
    if not key:  # a blank value states no base model
        return []
    if ai_pkg.name in _spellings(key):  # never its own base, nor a twin stub
        fmt, where = _model_where(ai_model)
        emit(log, MODEL_FIELD_INVALID_OWN_BASE, logging.WARNING, format=fmt, file=where)
        return []
    base_spdx_id, base_pkg = _find_or_create_base_pkg(key, url, ctx, ai_model)
    if base_pkg is not None:
        created.append((BASE_MODEL, base_pkg))

    rel_relation = ai_model.base_model_relation or ai_model.extra_data.get(
        "hf.base_model_relation"
    )

    rel = build_relationship(
        from_id=require_spdx_id(ai_pkg),
        to_ids=[base_spdx_id],
        rel_type=spdx3.RelationshipType.descendantOf,
        doc_name=ctx.doc_name,
        doc_uuid=ctx.doc_uuid,
        creation_info=ctx.creation_info,
        id_suffix="Relationship-lineage",
    )
    if rel:
        if rel_relation:
            rel.comment = f"base_model_relation:{rel_relation}"
        ctx.exporter.add_relationship(rel)
        created.append((BASE_MODEL_RELATIONSHIP, rel))
    return created
