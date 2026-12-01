# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Base-model lineage of an AI model package: the base model's package (one
in the document, or a stub) and the ``descendantOf`` relationship to it.

See also: :mod:`pitloom.assemble.spdx3._ai_package` for the package itself.
"""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_package import _LineageContext, cap_related_name
from pitloom.assemble.spdx3._display_text import BASE_MODEL, BASE_MODEL_RELATIONSHIP
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.extract.remote.huggingface import parse_hf_model_id

#: A model package being linked, and the metadata it was built from.
_Linked = tuple[spdx3.ai_AIPackage, AiModelMetadata]


def _base_model_key(base_model_str: str) -> tuple[str, bool]:
    """What names the base model *base_model_str*, and whether it is a URL:
    a repository id is its own key, a Hub URL that model's id (so the URL and
    the id of one model meet), any other URL the URL less trailing slashes."""
    if not base_model_str.startswith(("http://", "https://")):
        return base_model_str, False
    return parse_hf_model_id(base_model_str) or base_model_str.rstrip("/"), True


def _find_or_create_base_pkg(
    key: str, url: str, ctx: _LineageContext, model: _Linked
) -> tuple[str, spdx3.ai_AIPackage | None]:
    """Find the base model package named *key* (:func:`_base_model_key`),
    or create a stub of that name that points at *url*; return its spdxId
    and the package when created. Only the whole key finds a package (two
    owners' models share a last segment), never the model linked itself."""
    ai_pkg, ai_model = model
    pkg_name = cap_related_name(key, "base model name", ai_model)
    # A package already finished has its name escaped.
    names = {key, pkg_name}
    names |= {escape_display_controls(name) for name in names}
    for obj in ctx.exporter.object_set.objects:
        if (
            isinstance(obj, spdx3.ai_AIPackage)
            and obj is not ai_pkg
            and obj.name in names
        ):
            return require_spdx_id(obj), None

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
    return the elements created, labelled for :func:`finish_ai_package`."""
    base_model_id = ai_model.base_model or ai_model.extra_data.get("hf.base_model")
    if not base_model_id:
        return []

    created: list[tuple[str, spdx3.Element]] = []
    base_model_str = str(base_model_id)
    key, is_url = _base_model_key(base_model_str)
    base_spdx_id = ctx.cache.get(key)
    if base_spdx_id in (None, require_spdx_id(ai_pkg)):  # never its own base
        url = base_model_str if is_url else f"https://huggingface.co/{key}"
        base_spdx_id, base_pkg = _find_or_create_base_pkg(
            key, url, ctx, (ai_pkg, ai_model)
        )
        ctx.cache[key] = base_spdx_id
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
