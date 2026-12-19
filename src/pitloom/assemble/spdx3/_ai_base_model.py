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
from collections.abc import Collection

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
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.extract.remote.base_model_key import (
    base_model_identity,
    base_model_key,
    name_keys,
    package_key,
    spellings,
)
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
    MODEL_FIELD_INVALID_OWN_BASE,
)

log = logging.getLogger(__name__)


def name_key(package: spdx3.ai_AIPackage) -> str:
    """What *package*'s name is compared by
    (:func:`~pitloom.extract.remote.base_model_key.package_key`: a Hub
    repository id in any letter case is one model, ``Org-A/Llama`` is
    ``org-a/llama``; any other name is itself)."""
    return package_key(str(package.name))


def find_or_create_base_pkg(
    key: str, url: str | None, ctx: _LineageContext, ai_model: AiModelMetadata
) -> tuple[str, spdx3.ai_AIPackage | None]:
    """Find the base model package named *key*
    (:func:`~pitloom.extract.remote.base_model_key.base_model_key`) in any
    letter case of a Hub id (:func:`name_keys`), so two cards'
    spellings of one Hub id share one stub: of several, one spelt as *key*
    (:func:`spellings`), then the lowest spdxId (the document's object set
    has no order). Else create a stub of that name that points at *url* (no
    locator when ``None``); return its spdxId and the package when created.
    Only the whole key finds a package (two owners' models share a last
    segment). Every stub carries the external reference commented
    :data:`~pitloom.core.model_stub.BASE_MODEL_REF_COMMENT`, the mark the
    ID registry leaves it out by."""
    exact, names = spellings(key), name_keys(key)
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
    name compares as *own_key*
    (:func:`~pitloom.extract.remote.base_model_key.package_key` of it):
    for a caller that has no package object (an enrichment fragment names
    one of another document). *only*: draw the base models
    of these texts alone (``None``: every one).

    One ``descendantOf`` per base model package, in stated order: two
    spellings of one model (its Hub URL and id, two letter cases of its id)
    find one package and give one relationship, the first's, said once per
    later spelling (``INFO:``). Each carries the model's relation
    (``base_model_relation:<relation>``), when one is stated of that base
    model or of every one
    (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_model_relation_of`)."""
    stated = []
    for text in stated_base_models(ai_model):
        key, url = base_model_key(text)
        if key and (only is None or text in only):  # a blank one states none
            stated.append((text, key, url))
    if any(own_key in name_keys(key) for _, key, _ in stated):
        # Never its own base, nor a twin stub: said once, whatever the count.
        fmt, where = _model_where(ai_model)
        emit(log, MODEL_FIELD_INVALID_OWN_BASE, logging.WARNING, format=fmt, file=where)
    created: list[tuple[str, spdx3.Element]] = []
    drawn: dict[str, str] = {}
    for text, key, url in stated:
        if own_key in name_keys(key):
            continue
        base_spdx_id, base_pkg = find_or_create_base_pkg(key, url, ctx, ai_model)
        if base_pkg is not None:
            created.append((BASE_MODEL, base_pkg))
        if base_spdx_id in drawn:
            _say_spelling(ai_model, text, drawn[base_spdx_id])
            continue
        drawn[base_spdx_id] = key
        relation = _relation_of(ai_model, key)
        created += _lineage_edge(from_id, base_spdx_id, relation, ctx)
    return created


def _say_spelling(ai_model: AiModelMetadata, text: str, kept: str) -> None:
    """The ``INFO:`` that the base model *text* of *ai_model* names the
    package *kept* another spelling drew."""
    fmt, where = _model_where(ai_model)
    emit(
        log,
        MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
        logging.INFO,
        format=fmt,
        file=where,
        base=text,
        name=kept,
    )


def _relation_of(ai_model: AiModelMetadata, key: str) -> str | None:
    """The relation *ai_model* states of its base model named *key*
    (:func:`~pitloom.extract.remote.base_model_key.base_model_key`): its
    relation when stated of every base model, or of the one *key* names."""
    relation = ai_model.base_model_relation or ai_model.extra_data.get(
        "hf.base_model_relation"
    )
    of = ai_model.base_model_relation_of
    if not relation or (
        of is not None and not base_model_identity(of) & name_keys(key)
    ):
        return None
    return str(relation)


def _lineage_edge(
    from_id: str, base_spdx_id: str, relation: str | None, ctx: _LineageContext
) -> list[tuple[str, spdx3.Element]]:
    """The ``descendantOf`` from *from_id* to *base_spdx_id*, its comment
    the *relation* when one is stated of that base model, added to the
    document of *ctx*; labelled, or none when it cannot be built."""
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
    if relation:
        rel.comment = f"base_model_relation:{relation}"
    ctx.exporter.add_relationship(rel)
    return [(BASE_MODEL_RELATIONSHIP, rel)]
