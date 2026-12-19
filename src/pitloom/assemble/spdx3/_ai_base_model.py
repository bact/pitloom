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
from typing import NamedTuple, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_originators import originator_agents
from pitloom.assemble.spdx3._ai_package import (
    _LineageContext,
    _model_where,
    cap_related_name,
    warn_related_name_cut,
)
from pitloom.assemble.spdx3._display_text import (
    BASE_MODEL,
    BASE_MODEL_RELATIONSHIP,
)
from pitloom.core.ai_metadata import (
    AiModelMetadata,
)
from pitloom.core.base_model_display import (
    BaseDetail,
    details_agree,
    statement_identity,
    statement_is_own,
    statement_key,
    without_written,
)
from pitloom.core.base_model_key import (
    base_model_identity,
    dot_segment_part,
    name_keys,
    package_key,
    spellings,
)
from pitloom.core.base_models import BASE_MODEL_FIELD, stated_bases
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.url_masking import masked_given_path, sanitize_url
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    BASE_DOT_PATH_LINE,
    BASE_DOT_REVISION_LINE,
    BASE_MODEL_MASKED_SPELLING_LINE,
    BASE_MODEL_SPELLING_LINE,
    MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
    MODEL_FIELD_INVALID_BASE_DOT_SEGMENT,
    MODEL_FIELD_INVALID_OWN_BASE,
)

log = logging.getLogger(__name__)


def name_key(package: spdx3.ai_AIPackage) -> str:
    """What *package*'s name is compared by
    (:func:`~pitloom.core.base_model_key.package_key`: a Hub
    repository id in any letter case is one model, ``Org-A/Llama`` is
    ``org-a/llama``; any other name is itself)."""
    return package_key(str(package.name))


def _stated_identity(package: spdx3.ai_AIPackage) -> frozenset[str]:
    """The keys the base model each locator of the stub *package* names
    is compared by
    (:func:`~pitloom.core.base_model_key.base_model_identity`):
    a locator keeps a URL parameter's value that its name leaves out
    (``?model_key=llama``); none for a package that is no stub."""
    keys: frozenset[str] = frozenset()
    for ref in package.externalRef:
        if isinstance(ref, spdx3.ExternalRef) and ref.comment == BASE_MODEL_REF_COMMENT:
            for locator in ref.locator:
                keys |= base_model_identity(str(locator))
    return keys


def _finds(
    obj: spdx3.ai_AIPackage,
    names: frozenset[str],
    identity: frozenset[str],
    ctx: _LineageContext,
    detail: BaseDetail | None = None,
) -> bool:
    """Whether the package *obj* is the base model stated by *identity*
    and *detail* (whose name compares as *names*): a stub this document
    drew, by the identity it was made for and a detail that agrees
    (:func:`~pitloom.core.base_model_display.details_agree`); any other
    package by its name, and when *identity* holds more than the name (a
    URL parameter's value the name leaves out), only when its locator
    names the same model (:func:`_stated_identity`)."""
    drawn = ctx.base_identities.get(require_spdx_id(obj))
    if drawn is not None:
        return bool(drawn[0] & identity) and details_agree(drawn[1], detail)
    if name_key(obj) not in names:
        return False
    plain = without_written(identity)
    return plain == names or bool(_stated_identity(obj) & plain)


def find_or_create_base_pkg(
    key: str,
    url: str | None,
    ctx: _LineageContext,
    ai_model: AiModelMetadata,
    identity: frozenset[str] | None = None,
) -> tuple[str, spdx3.ai_AIPackage | None]:
    """Find the base model package named *key*
    (:func:`~pitloom.core.base_model_display.statement_key`) that states
    the model *identity* names
    (:func:`~pitloom.core.base_model_display.statement_identity`; ``None``:
    :func:`~pitloom.core.base_model_key.name_keys` of *key*,
    :func:`_finds`), so two spellings of one model share one stub: of
    several, one spelt as *key*
    (:func:`~pitloom.core.base_model_key.spellings`), then the lowest
    spdxId (the document's object set has no order). Else create a stub of
    that name that points at *url* (no locator when ``None``), recorded by
    *identity* in *ctx*; return its spdxId and the package when created.
    Only the whole key finds a package (two owners' models share a last
    segment). Every stub carries the external reference commented
    :data:`~pitloom.core.model_stub.BASE_MODEL_REF_COMMENT`, the mark the
    ID registry leaves it out by."""
    return _find_or_create(key, url, ctx, ai_model, (identity, None))


def _find_or_create(
    key: str,
    url: str | None,
    ctx: _LineageContext,
    ai_model: AiModelMetadata,
    stated: tuple[frozenset[str] | None, BaseDetail | None],
) -> tuple[str, spdx3.ai_AIPackage | None]:
    """:func:`find_or_create_base_pkg` of the base model *stated*, its
    identity and its detail (a stub drawn for a detail that agrees)."""
    identity, detail = stated
    exact, names = spellings(key), name_keys(key)
    wanted = names if identity is None else identity
    found = [
        (str(obj.name) not in exact, require_spdx_id(obj))
        for obj in ctx.exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage)
        and _finds(obj, names, wanted, ctx, detail)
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
    # Drawn for no detail yet: _add_detail puts the stated one on it.
    ctx.base_identities[base_spdx_id] = (wanted, None)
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
    (:func:`~pitloom.core.base_model_display.statement_key`), its
    *identity*
    (:func:`~pitloom.core.base_model_display.statement_identity`) and the
    *detail* its source states beside the text."""

    text: str
    source: str
    key: str
    url: str | None
    identity: frozenset[str]
    detail: BaseDetail | None


def _stated(ai_model: AiModelMetadata, only: Collection[str] | None) -> list[_Stated]:
    """The base models *ai_model* states (*only*: these texts alone), in
    order, a blank one left out; one ``WARNING:`` for each that names no
    Hub model for a ``.`` or ``..`` part
    (:func:`~pitloom.core.base_model_key.has_dot_segment`; a display name
    names none)."""
    bases = stated_bases(ai_model)
    sources = _sources(ai_model, len(bases))
    stated: list[_Stated] = []
    for (text, detail), source in zip(bases, sources, strict=True):
        key, url = statement_key(text, detail)
        if not key or (only is not None and text not in only):
            continue  # a blank one states none
        dotted = None if detail and detail.display else dot_segment_part(text)
        if dotted is not None:
            fmt, where = _model_where(ai_model)
            emit(
                log,
                MODEL_FIELD_INVALID_BASE_DOT_SEGMENT,
                logging.WARNING,
                line=(
                    BASE_DOT_REVISION_LINE
                    if dotted == "revision"
                    else BASE_DOT_PATH_LINE
                ),
                format=fmt,
                file=where,
                base=text,
            )
        identity = statement_identity(text, detail)
        stated.append(_Stated(text, source, key, url, identity, detail))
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
    (:func:`~pitloom.core.base_model_key.package_key` of it):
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
    stated = [
        (base, statement_is_own(own_key, base.text, base.detail))
        for base in _stated(ai_model, only)
    ]
    if any(own for _, own in stated):
        # Never its own base, nor a twin stub: said once, whatever the count.
        fmt, where = _model_where(ai_model)
        emit(log, MODEL_FIELD_INVALID_OWN_BASE, logging.WARNING, format=fmt, file=where)
    created: list[tuple[str, spdx3.Element]] = []
    drawn: dict[str, _Stated] = {}
    relations = _relations(ai_model)
    for base, own in stated:
        if own:
            continue
        base_spdx_id, base_pkg = _find_or_create(
            base.key, base.url, ctx, ai_model, (base.identity, base.detail)
        )
        if base_pkg is not None:
            created.append((BASE_MODEL, base_pkg))
        created += _add_detail(base_spdx_id, base.detail, ctx, ai_model)
        if base_spdx_id in drawn:
            _say_spelling(ai_model, base, drawn[base_spdx_id])
            continue
        drawn[base_spdx_id] = base
        relation = _relation_of(relations, base.identity)
        created += _lineage_edge(from_id, base_spdx_id, relation, ctx)
    return created


def _add_detail(
    stub_id: str,
    detail: BaseDetail | None,
    ctx: _LineageContext,
    ai_model: AiModelMetadata,
) -> list[tuple[str, spdx3.Element]]:
    """Put the *detail* a source states of a base model on the stub
    *stub_id* this document drew, where it states none yet: the
    ``version`` as its ``software_packageVersion``, the ``organization`` as
    its ``originatedBy`` (the Agent a model's own organization maps to,
    :func:`~pitloom.assemble.spdx3._ai_originators.originator_agents`);
    the stub is then drawn for that detail. Return the Agents created,
    labelled."""
    drawn = ctx.base_identities.get(stub_id)
    if detail is None or drawn is None or drawn[1] == detail:
        return []
    # A stub this document drew is an ai_AIPackage.
    stub = cast(spdx3.ai_AIPackage, ctx.exporter.object_set.find_by_id(stub_id))
    held = drawn[1] or BaseDetail(display=False)
    version = held.version or detail.version
    organization = held.organization or detail.organization
    ctx.base_identities[stub_id] = (
        drawn[0],
        held._replace(version=version, organization=organization),
    )
    if version and not stub.software_packageVersion:
        stub.software_packageVersion = version
    if not organization or stub.originatedBy:
        return []
    doc = (ctx.creation_info, ctx.doc_name, ctx.doc_uuid)
    ids, created, cut = originator_agents([organization], doc, ctx.exporter)
    stub.originatedBy = ids
    if cut:
        warn_related_name_cut(f"{BASE_MODEL} originator name", ai_model)
    return created


def _shown(text: str) -> str:
    """*text* as a line shows it: its credentials masked."""
    return masked_given_path(sanitize_url(text))


def _say_spelling(ai_model: AiModelMetadata, base: _Stated, kept: _Stated) -> None:
    """The ``INFO:`` that the base model *base* of *ai_model* names the
    package the earlier spelling *kept* drew, each with its source; when
    the two show alike (they differ only in a masked value), that they
    differ only there."""
    if base.text == kept.text:
        return  # one spelling stated twice (a display name and a card id)
    fmt, where = _model_where(ai_model)
    if _shown(base.text) == _shown(kept.text):
        emit(
            log,
            MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
            logging.INFO,
            line=BASE_MODEL_MASKED_SPELLING_LINE,
            format=fmt,
            file=where,
            base=base.text,
            base_source=base.source,
            kept_source=kept.source,
        )
        return
    emit(
        log,
        MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
        logging.INFO,
        line=BASE_MODEL_SPELLING_LINE,
        format=fmt,
        file=where,
        base=base.text,
        base_source=base.source,
        kept_base=kept.text,
        kept_source=kept.source,
    )


def _relations(
    ai_model: AiModelMetadata,
) -> list[tuple[frozenset[str], str]] | str | None:
    """The relations *ai_model* states of its base models: each relation
    tag's (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.base_model_relations`),
    with the identity of the model its id names, computed once, in tag
    order; when the model states no such tags (``None``), its one relation
    of every base model (``None``: none)."""
    tags = ai_model.base_model_relations
    if tags is not None:
        return [(base_model_identity(of), relation) for of, relation in tags.items()]
    relation = ai_model.base_model_relation or ai_model.extra_data.get(
        "hf.base_model_relation"
    )
    return str(relation) if relation else None


def _relation_of(
    relations: list[tuple[frozenset[str], str]] | str | None,
    identity: frozenset[str],
) -> str | None:
    """The relation of the base model compared by *identity*, of the
    *relations* a model states (:func:`_relations`): the first relation
    tag's whose id names that model, else none; or the one relation of
    every base model."""
    if isinstance(relations, list):
        return next((rel for of, rel in relations if of & identity), None)
    return relations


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
