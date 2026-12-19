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
from typing import NamedTuple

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
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    stated_base_models,
)
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.extract.remote.base_model_key import (
    base_model_identity,
    base_model_key,
    has_dot_segment,
    is_own_base,
    name_keys,
    package_key,
    spellings,
)
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
    MODEL_FIELD_INVALID_BASE_DOT_SEGMENT,
    MODEL_FIELD_INVALID_OWN_BASE,
)

log = logging.getLogger(__name__)


def name_key(package: spdx3.ai_AIPackage) -> str:
    """What *package*'s name is compared by
    (:func:`~pitloom.extract.remote.base_model_key.package_key`: a Hub
    repository id in any letter case is one model, ``Org-A/Llama`` is
    ``org-a/llama``; any other name is itself)."""
    return package_key(str(package.name))


def _stated_identity(package: spdx3.ai_AIPackage) -> frozenset[str]:
    """The keys the base model each locator of the stub *package* names
    is compared by
    (:func:`~pitloom.extract.remote.base_model_key.base_model_identity`):
    a locator keeps a URL parameter's value that its name leaves out
    (``?model_key=llama``); none for a package that is no stub."""
    keys: frozenset[str] = frozenset()
    for ref in package.externalRef:
        if isinstance(ref, spdx3.ExternalRef) and ref.comment == BASE_MODEL_REF_COMMENT:
            for locator in ref.locator:
                keys |= base_model_identity(str(locator))
    return keys


def find_or_create_base_pkg(
    key: str,
    url: str | None,
    ctx: _LineageContext,
    ai_model: AiModelMetadata,
    identity: frozenset[str] | None = None,
) -> tuple[str, spdx3.ai_AIPackage | None]:
    """Find the base model package named *key*
    (:func:`~pitloom.extract.remote.base_model_key.base_model_key`) in any
    letter case of a Hub id (:func:`name_keys`), so two cards'
    spellings of one Hub id share one stub: of several, one spelt as *key*
    (:func:`spellings`), then the lowest spdxId (the document's object set
    has no order). Else create a stub of that name that points at *url* (no
    locator when ``None``); return its spdxId and the package when created.
    Only the whole key finds a package (two owners' models share a last
    segment). *identity*: what the stated text is compared by
    (:func:`~pitloom.extract.remote.base_model_key.base_model_identity`;
    ``None``: :func:`name_keys` of *key*); when it holds more than the name
    (a URL parameter's value the name leaves out), only a stub whose
    locator names the same model is found. Every stub carries the external
    reference commented
    :data:`~pitloom.core.model_stub.BASE_MODEL_REF_COMMENT`, the mark the
    ID registry leaves it out by."""
    exact, names = spellings(key), name_keys(key)
    wider = None if identity is None or identity == names else identity
    found = [
        (str(obj.name) not in exact, require_spdx_id(obj))
        for obj in ctx.exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage)
        and name_key(obj) in names
        and (wider is None or _stated_identity(obj) & wider)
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


class _Stated(NamedTuple):
    """One base model a model states: its *text*, the *source* that
    states it (a file's name, as its claim names it), its package's
    *key* and *url*
    (:func:`~pitloom.extract.remote.base_model_key.base_model_key`) and
    its *identity*
    (:func:`~pitloom.extract.remote.base_model_key.base_model_identity`)."""

    text: str
    source: str
    key: str
    url: str | None
    identity: frozenset[str]


def _stated(ai_model: AiModelMetadata, only: Collection[str] | None) -> list[_Stated]:
    """The base models *ai_model* states (*only*: these texts alone), in
    order, a blank one left out; one ``WARNING:`` for each that names no
    Hub model for a ``.`` or ``..`` part
    (:func:`~pitloom.extract.remote.base_model_key.has_dot_segment`)."""
    texts = stated_base_models(ai_model)
    sources = _sources(ai_model, len(texts))
    stated: list[_Stated] = []
    for text, source in zip(texts, sources, strict=True):
        key, url = base_model_key(text)
        if not key or (only is not None and text not in only):
            continue  # a blank one states none
        if has_dot_segment(text):
            fmt, where = _model_where(ai_model)
            emit(
                log,
                MODEL_FIELD_INVALID_BASE_DOT_SEGMENT,
                logging.WARNING,
                format=fmt,
                file=where,
                base=text,
            )
        stated.append(_Stated(text, source, key, url, base_model_identity(text)))
    return stated


def _sources(ai_model: AiModelMetadata, count: int) -> list[str]:
    """The source that states each of the *count* base models of
    *ai_model*, in order: the label of its claim, when the model's entry
    keeps one claim per base model (and it names one); else the model's
    own file."""
    where = _model_where(ai_model)[1]
    entry = ai_model.provenance.get(BASE_MODEL_FIELD)
    claims = entry.claims if isinstance(entry, ClaimEntry) else ()
    if len(claims) != count:
        return [where] * count
    return [c.source.label if c.source and c.source.label else where for c in claims]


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
    (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_model_relations`)."""
    stated = _stated(ai_model, only)
    if any(is_own_base(own_key, base.text) for base in stated):
        # Never its own base, nor a twin stub: said once, whatever the count.
        fmt, where = _model_where(ai_model)
        emit(log, MODEL_FIELD_INVALID_OWN_BASE, logging.WARNING, format=fmt, file=where)
    created: list[tuple[str, spdx3.Element]] = []
    drawn: dict[str, _Stated] = {}
    for base in stated:
        if own_key in base.identity:
            continue
        base_spdx_id, base_pkg = find_or_create_base_pkg(
            base.key, base.url, ctx, ai_model, base.identity
        )
        if base_pkg is not None:
            created.append((BASE_MODEL, base_pkg))
        if base_spdx_id in drawn:
            _say_spelling(ai_model, base, drawn[base_spdx_id])
            continue
        drawn[base_spdx_id] = base
        relation = _relation_of(ai_model, base.identity)
        created += _lineage_edge(from_id, base_spdx_id, relation, ctx)
    return created


def _say_spelling(ai_model: AiModelMetadata, base: _Stated, kept: _Stated) -> None:
    """The ``INFO:`` that the base model *base* of *ai_model* names the
    package the earlier spelling *kept* drew, each with its source."""
    fmt, where = _model_where(ai_model)
    emit(
        log,
        MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
        logging.INFO,
        format=fmt,
        file=where,
        base=base.text,
        base_source=base.source,
        kept_base=kept.text,
        kept_source=kept.source,
    )


def _relation_of(ai_model: AiModelMetadata, identity: frozenset[str]) -> str | None:
    """The relation *ai_model* states of its base model compared by
    *identity*: of the first relation tag whose id names that model
    (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_model_relations`);
    when the model states no such tags (``None``), its one relation, of
    every base model."""
    relations = ai_model.base_model_relations
    if relations is not None:
        return next(
            (
                relation
                for of, relation in relations.items()
                if base_model_identity(of) & identity
            ),
            None,
        )
    relation = ai_model.base_model_relation or ai_model.extra_data.get(
        "hf.base_model_relation"
    )
    return str(relation) if relation else None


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
