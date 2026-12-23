# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Base-model lineage of an AI model package: each base model's package (one
in the document, or a stub) and the ``descendantOf`` relationship to it.

See also: :mod:`pitloom.assemble.spdx3._ai_package` for the package itself,
:mod:`pitloom.assemble.spdx3._ai_base_model_stated` (the statements, and
what is said of them),
:mod:`pitloom.assemble.spdx3._ai_base_model_amend` (a fragment's).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Final, NamedTuple, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model_several import (
    say_paths,
    say_shared,
    say_ties,
)
from pitloom.assemble.spdx3._ai_base_model_stated import (
    Stated,
    say_held,
    say_link_not_recorded,
    say_spellings,
    say_unmatched_tags,
    stated_of,
)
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
from pitloom.assemble.spdx3.model_derivations import derivation_edges
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import (
    BaseIdentity,
    joined_identity,
    same_base,
    statement_hub_id,
    without_written,
)
from pitloom.core.base_model_fold import BaseFold, BaseGroup, lead_index
from pitloom.core.base_model_key import (
    base_model_identity,
    name_keys,
    package_key,
    spellings,
)
from pitloom.core.base_models import BaseRelations, base_relations, model_bases
from pitloom.core.model_stub import (
    BASE_MODEL_REF_COMMENT,
    BASE_MODEL_STUB_COMMENT,
    BASE_MODEL_UNLOCATED_COMMENT,
)
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    MODEL_FIELD_INVALID_OWN_BASE,
)

log = logging.getLogger(__name__)

#: The spdxId prefix of a lineage relationship, and the digits of its
#: number: zero-padded, so a model's relationships, made in stated order,
#: sort in that order (a few hundred at most: each source's cap is 100).
LINEAGE_ID: Final = "Relationship-lineage"
LINEAGE_ID_WIDTH: Final = 3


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
    identity: BaseIdentity,
    ctx: _LineageContext,
) -> bool:
    """Whether the package *obj* is the base model of *identity* (whose
    name compares as *names*): a stub this document drew, by the identity
    it stands for (:func:`~pitloom.core.base_model_display.same_base`);
    any other package by its name, and when the identity holds more than
    the name (a URL parameter's value the name leaves out), only when its
    locator names the same model (:func:`_stated_identity`)."""
    drawn = ctx.base_identities.get(require_spdx_id(obj))
    if drawn is not None:
        return same_base(drawn, identity)
    if name_key(obj) not in names:
        return False
    plain = without_written(identity.keys)
    return plain == names or bool(_stated_identity(obj) & plain)


class BaseName(NamedTuple):
    """What names a base model's package: its *key*
    (:func:`~pitloom.core.base_model_display.statement_key`), its *url*
    (``None``: no locator), whether the key names a Hub model id (*hub*:
    it renames a stub found that was named by a statement naming none,
    :func:`_rename`), and whether a URL was stated that cannot be a
    locator (*unlocated*: said in the stub's comment)."""

    key: str
    url: str | None
    hub: bool = True
    unlocated: bool = False


def base_name(lead: Stated, located: Stated | None) -> BaseName:
    """What names the package of the base model *lead* leads, at its
    locator, else at that of *located* (``None``: none)."""
    url = lead.url if located is None else located.url
    return BaseName(
        lead.key,
        url,
        hub=statement_hub_id(*lead.statement) is not None,
        unlocated=url is None and _states_url(lead),
    )


def find_or_create_base_pkg(
    named: BaseName,
    ctx: _LineageContext,
    ai_model: AiModelMetadata,
    identity: BaseIdentity | None = None,
    made: frozenset[str] = frozenset(),
) -> tuple[str, spdx3.ai_AIPackage | None]:
    """Find the base model package *named* names that states the model
    *identity* names (``None``: the
    :func:`~pitloom.core.base_model_key.name_keys` of its key,
    :func:`_finds`), none of *made* (the stubs the model's other base
    models made: its fold kept them apart), so two spellings of one model
    share one stub: of
    several, one spelt as its key
    (:func:`~pitloom.core.base_model_key.spellings`), then the lowest
    spdxId (the document's object set has no order); a stub this document
    drew is then of their joined identity, renamed when *named* names a
    Hub model id and the stub was named by a statement naming none. Else
    create a stub of that name that points at its url (no locator when
    ``None``), recorded by *identity* in *ctx*; return its spdxId and the
    package when created. Only the whole key finds a package (two owners'
    models share a last segment). A stub that states a locator carries it
    in the external reference commented
    :data:`~pitloom.core.model_stub.BASE_MODEL_REF_COMMENT`; one that
    states none has no external reference and its own comment
    (:func:`_locate`): either is the mark the ID registry leaves a stub
    out by."""
    if identity is None:
        identity = BaseIdentity(name_keys(named.key))
    exact, names = spellings(named.key), name_keys(named.key)
    found = [
        (str(obj.name) not in exact, require_spdx_id(obj))
        for obj in ctx.exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage)
        and require_spdx_id(obj) not in made
        and _finds(obj, names, identity, ctx)
    ]
    if found:
        found_id = min(found)[1]
        held = ctx.base_identities.get(found_id)
        if held is not None:
            ctx.base_identities[found_id] = joined_identity(held, identity)
            if named.hub and found_id in ctx.unnamed_stubs:
                _rename(found_id, named, ctx, ai_model)
        return found_id, None
    pkg_name = cap_related_name(named.key, "base model name", ai_model)
    base_spdx_id = generate_spdx_id(
        f"AIPackage-{pkg_name}", doc_name=ctx.doc_name, doc_uuid=ctx.doc_uuid
    )
    base_pkg = spdx3.ai_AIPackage(
        spdxId=base_spdx_id, name=pkg_name, creationInfo=ctx.creation_info
    )
    _locate(base_pkg, named)
    ctx.exporter.add_package(base_pkg)
    ctx.base_identities[base_spdx_id] = identity
    if not named.hub:
        ctx.unnamed_stubs.add(base_spdx_id)
    return base_spdx_id, base_pkg


def _locate(stub: spdx3.ai_AIPackage, named: BaseName) -> None:
    """Mark *stub* as a base-model stub at the url *named* states: an
    external reference that points at it, or with no url no reference (an
    empty one states nothing) and the stub's own comment, which says
    whether a URL was stated that cannot be a locator."""
    if named.url is None:
        stub.externalRef = []
        stub.comment = (
            BASE_MODEL_UNLOCATED_COMMENT if named.unlocated else BASE_MODEL_STUB_COMMENT
        )
        return
    del stub.comment
    stub.externalRef = [
        spdx3.ExternalRef(
            comment=BASE_MODEL_REF_COMMENT,
            externalRefType=spdx3.ExternalRefType.altWebPage,
            locator=[named.url],
        )
    ]


def _rename(
    stub_id: str, named: BaseName, ctx: _LineageContext, ai_model: AiModelMetadata
) -> None:
    """Name the stub *stub_id*, drawn for a statement that names no Hub
    model id (a GGUF display name), by the Hub id *named* gives another
    statement of the same model, at its locator: a fold keeps the best
    identity, whichever statement came first."""
    # A stub this document drew is an ai_AIPackage.
    stub = cast(spdx3.ai_AIPackage, ctx.exporter.object_set.find_by_id(stub_id))
    stub.name = cap_related_name(named.key, "base model name", ai_model)
    _locate(stub, named)
    ctx.unnamed_stubs.discard(stub_id)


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
    run_from: int | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """:func:`_add_base_model_lineage` from the package *from_id* whose
    name compares as *own_key*
    (:func:`~pitloom.core.base_model_key.package_key` of it):
    for a caller that has no package object (an enrichment fragment names
    one of another document). *run_from*: the index of the first base
    model an enrichment run added to the list; the fragment draws only the
    base models none of the earlier ones names, and says only what the
    run's own statements call for (``None``: every one, a model's own
    document).

    The statements are folded into base models
    (:func:`~pitloom.core.base_model_fold.fold_bases`, the one rule of
    every route): one package, named by the best of its statements (a Hub
    id over a display name), and one ``descendantOf`` per base model, in
    stated order, each later spelling said once (``INFO:``); a statement
    that names several base models adds none (one ``INFO:`` naming them).
    Each base model's edges say how the model was derived from it
    (:func:`~pitloom.core.base_models.base_relations`, mapped by
    :func:`~pitloom.assemble.spdx3.model_derivations.derivation_edges`); a
    Hub relation tag naming none of them is said once (``INFO:``) in the
    model's own document."""
    first = run_from or 0
    by_index = {base.at: base for base in stated_of(ai_model, first)}
    folded = model_bases(ai_model, own_key)
    if any(index >= first for index in folded.own):
        # Never its own base, nor a twin stub: said once, whatever the count.
        fmt, where = _model_where(ai_model)
        emit(log, MODEL_FIELD_INVALID_OWN_BASE, logging.WARNING, format=fmt, file=where)
    bases = [by_index[index] for index, _ in folded.stated]
    draw = _Drawing(from_id, ai_model, ctx)
    relations = base_relations(ai_model, folded)
    for group, related in zip(folded.fold.groups, relations.per_base, strict=True):
        members = [bases[i] for i in group.members]
        if members[0].at < first:
            say_held(ai_model, members, bases[group.lead], first)
        else:  # else the base document drew it
            draw.group(
                members,
                (bases[group.lead], _located(bases, group)),
                group.identity,
                related,
            )
    _say_folded(ai_model, bases, folded.fold, first)
    if run_from is None:
        say_unmatched_tags(ai_model, relations.unmatched)
    return draw.created


def _say_folded(
    ai_model: AiModelMetadata, bases: list[Stated], fold: BaseFold, first: int
) -> None:
    """What the fold of *bases* says from index *first* on: a run's
    locator a fragment cannot add, a statement naming several base
    models, a tie, a local path kept apart."""
    for base, kept in _unlinked(bases, fold.groups, first):
        say_link_not_recorded(ai_model, base, kept)
    say_shared(ai_model, bases, fold, first)
    say_ties(ai_model, bases, fold, first)
    say_paths(ai_model, bases, fold, first)


def _located(bases: list[Stated], group: BaseGroup) -> Stated | None:
    """The statement of *bases* whose locator *group*'s package takes when
    its lead states none (``BaseGroup.located``; ``None``: none)."""
    return None if group.located is None else bases[group.located]


def _unlinked(
    bases: list[Stated], groups: Sequence[BaseGroup], first: int
) -> list[tuple[Stated, Stated]]:
    """Each statement from index *first* on (an enrichment run's) whose
    locator a base model the base document drew takes (a statement naming
    several releases, ``BaseGroup.located``), in order, and the statement
    the base document drew the first such package by."""
    found: dict[int, Stated] = {}
    for group in groups:
        members = [bases[i] for i in group.members]
        if (
            members[0].at < first
            and group.located is not None
            and bases[group.located].at >= first
        ):
            held = [m for m in members if m.at < first]
            kept = held[lead_index([m.statement for m in held])]
            found.setdefault(group.located, kept)
    return [(bases[index], kept) for index, kept in sorted(found.items())]


@dataclass
class _Drawing:
    """The packages and edges one model's base models draw from the
    package *from_id*: what was created (*created*), the lead each
    package was first drawn by (*drawn*) and the stubs made (*made*), one
    per base model the fold keeps apart."""

    from_id: str
    ai_model: AiModelMetadata
    ctx: _LineageContext
    created: list[tuple[str, spdx3.Element]] = field(default_factory=list)
    drawn: dict[str, Stated] = field(default_factory=dict)
    made: set[str] = field(default_factory=set)

    def group(
        self,
        members: list[Stated],
        leads: tuple[Stated, Stated | None],
        identity: BaseIdentity,
        related: BaseRelations,
    ) -> None:
        """Draw the base model *members* name (of *identity*), its package
        named by the first of *leads*, at its locator, else the second's
        (a statement naming several base models, whose stated locator
        each keeps; ``None``: none): each other member's spelling said, the
        edges of its *related* relations once per package (a package of
        another model an earlier base model found is said as that one's
        spelling)."""
        lead, located = leads
        stub_id, stub = find_or_create_base_pkg(
            base_name(lead, located),
            self.ctx,
            self.ai_model,
            identity,
            frozenset(self.made),
        )
        if stub is not None:
            self.made.add(stub_id)
            self.created.append((BASE_MODEL, stub))
        self.created += _add_detail(stub_id, self.ctx, self.ai_model)
        say_spellings(self.ai_model, members, lead)
        if stub_id in self.drawn:
            say_spellings(self.ai_model, [lead], self.drawn[stub_id])
            return
        self.drawn[stub_id] = lead
        self.created += lineage_edges(
            self.from_id, stub_id, related.relations, self.ctx
        )


def _states_url(stated: Stated) -> bool:
    """Whether *stated* states a URL: its text is one, or it is a GGUF
    display name whose entry states a ``repo_url``."""
    detail = stated.detail
    return (detail is not None and detail.repo) or stated.text.lower().startswith(
        ("http://", "https://")
    )


def _add_detail(
    stub_id: str, ctx: _LineageContext, ai_model: AiModelMetadata
) -> list[tuple[str, spdx3.Element]]:
    """Put the version and the organisation of the identity the stub
    *stub_id* this document drew stands for on it, where it states none
    yet: the ``version`` as its ``software_packageVersion``, the
    ``organization`` as its ``originatedBy`` (the Agent a model's own
    organisation maps to,
    :func:`~pitloom.assemble.spdx3._ai_originators.originator_agents`).
    Return the Agents created, labelled."""
    identity = ctx.base_identities.get(stub_id)
    if identity is None:
        return []
    # A stub this document drew is an ai_AIPackage.
    stub = cast(spdx3.ai_AIPackage, ctx.exporter.object_set.find_by_id(stub_id))
    if identity.version and not stub.software_packageVersion:
        stub.software_packageVersion = identity.version
    if not identity.organization or stub.originatedBy:
        return []
    doc = (ctx.creation_info, ctx.doc_name, ctx.doc_uuid)
    ids, created, cut = originator_agents([identity.organization], doc, ctx.exporter)
    stub.originatedBy = ids
    if cut:
        warn_related_name_cut(f"{BASE_MODEL} originator name", ai_model)
    return created


def _holds_edge(ctx: _LineageContext, from_id: str, rel_type: str, to_id: str) -> bool:
    """Whether the document of *ctx* holds a relationship of *rel_type*
    from *from_id* to *to_id* only: an edge another rule drew is not
    drawn twice (a ``hasVariant``, for a rule that draws one, #763)."""
    return any(
        isinstance(obj, spdx3.Relationship)
        and obj.from_ == from_id
        and obj.relationshipType == rel_type
        and list(obj.to) == [to_id]
        for obj in ctx.exporter.object_set.objects
    )


def lineage_edges(
    from_id: str, base_spdx_id: str, relations: tuple[str, ...], ctx: _LineageContext
) -> list[tuple[str, spdx3.Element]]:
    """The relationships between *from_id* and *base_spdx_id* for the
    *relations* stated of that base model
    (:func:`~pitloom.assemble.spdx3.model_derivations.derivation_edges`: a
    ``descendantOf``, its comment naming them; an adapter's ``dependsOn``
    of scope ``runtime``; a conversion's ``hasVariant`` from the base),
    added to the document of *ctx* unless it holds one already; labelled."""
    created: list[tuple[str, spdx3.Element]] = []
    for edge in derivation_edges(relations):
        start, end = (
            (base_spdx_id, from_id) if edge.reverse else (from_id, base_spdx_id)
        )
        if _holds_edge(ctx, start, edge.rel_type, end):
            continue
        scoped: dict[str, str] = {}
        rel_class: type[spdx3.Relationship] = spdx3.Relationship
        if edge.scope is not None:
            scoped = {"scope": edge.scope}
            rel_class = spdx3.LifecycleScopedRelationship
        rel = build_relationship(
            from_id=start,
            to_ids=[end],
            rel_type=edge.rel_type,
            doc_name=ctx.doc_name,
            doc_uuid=ctx.doc_uuid,
            creation_info=ctx.creation_info,
            rel_class=rel_class,
            id_suffix=LINEAGE_ID,
            id_width=LINEAGE_ID_WIDTH,
            **scoped,
        )
        if rel is None:
            continue
        if edge.comment is not None:
            rel.comment = edge.comment
        ctx.exporter.add_relationship(rel)
        created.append((BASE_MODEL_RELATIONSHIP, rel))
    return created
