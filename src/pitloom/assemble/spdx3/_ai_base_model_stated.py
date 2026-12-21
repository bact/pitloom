# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models one model states, as its lineage draws them, and what
is said of them: a dot segment, another spelling of one base model, a
statement that names several, a fragment's base model the base document
names another way.

See also: :mod:`pitloom.assemble.spdx3._ai_base_model` (the packages and
edges they draw).
"""

from __future__ import annotations

import logging
from collections.abc import Collection
from typing import NamedTuple

from pitloom.assemble.spdx3._ai_package import _model_where
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import (
    BaseDetail,
    BaseIdentity,
    statement_hub_id,
    statement_key,
)
from pitloom.core.base_model_fold import BaseFold, lead_index
from pitloom.core.base_model_key import dot_segment_part, own_name_key, package_key
from pitloom.core.base_models import BASE_MODEL_FIELD, model_bases, stated_bases
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.url_masking import masked_given_path, sanitize_url
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    BASE_DOT_PATH_LINE,
    BASE_DOT_REVISION_LINE,
    BASE_MODEL_MASKED_SPELLING_LINE,
    BASE_MODEL_PATH_LINE,
    BASE_MODEL_PATH_SEVERAL_LINE,
    BASE_MODEL_PATH_SHARED_LINE,
    BASE_MODEL_SHARED_LINE,
    BASE_MODEL_SHARED_UNKEPT_LINE,
    BASE_MODEL_SPELLING_LINE,
    BASE_MODEL_TIE_LINE,
    BASE_RELATION_TAG_LINE,
    MODEL_FIELD_CONFLICT_BASE_MODEL_PATH,
    MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
    MODEL_FIELD_CONFLICT_BASE_MODEL_TIE,
    MODEL_FIELD_CONFLICT_BASE_RELATION_TAG,
    MODEL_FIELD_INVALID_BASE_DOT_SEGMENT,
)
from pitloom.messages.model_fields_unrecordable import (
    FIELD_NOT_RECORDABLE_FRAGMENT_BASE,
    FIELD_NOT_RECORDABLE_FRAGMENT_RELATION,
    FRAGMENT_BASE_LINK_LINES,
    FRAGMENT_BASE_NAME_LINES,
    FRAGMENT_BASE_RENAME_LINES,
    FRAGMENT_RELATION_LINES,
)

__all__ = [
    "Stated",
    "say_held",
    "say_link_not_recorded",
    "say_paths",
    "say_related_held",
    "say_shared",
    "say_spellings",
    "say_ties",
    "say_unmatched_tags",
    "stated_of",
]

log = logging.getLogger(__name__)

#: What an enrichment fragment cannot record of a base model's package.
_NAME, _LINK, _BOTH = "name", "link", "both"


class Stated(NamedTuple):
    """One base model a model states: its index in the model's list (*at*), its
    *text* (stripped), the *source* that states it (a file's name, as its
    claim names it), its package's *key* and *url*
    (:func:`~pitloom.core.base_model_display.statement_key`) and the
    *detail* its source states beside the text."""

    at: int
    text: str
    source: str
    key: str
    url: str | None
    detail: BaseDetail | None

    @property
    def statement(self) -> tuple[str, BaseDetail | None]:
        """The text and the detail, as :mod:`pitloom.core.base_model_display`
        compares them."""
        return self.text, self.detail


def stated_of(ai_model: AiModelMetadata, first: int) -> list[Stated]:
    """The base models *ai_model* states, in order, a blank one left out;
    one ``WARNING:`` for each from index *first* on that names no Hub
    model for a ``.`` or ``..`` part
    (:func:`~pitloom.core.base_model_key.dot_segment_part`; a display name
    names none)."""
    bases = stated_bases(ai_model)
    sources = _sources(ai_model, len(bases))
    stated: list[Stated] = []
    for index, ((raw, detail), source) in enumerate(zip(bases, sources, strict=True)):
        text = raw.strip()
        if not text:
            continue  # a blank one states none
        key, url = statement_key(text, detail)
        dotted = None if detail and detail.display else dot_segment_part(text)
        if dotted is not None and index >= first:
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
        stated.append(Stated(index, text, source, key, url, detail))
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


def say_held(
    ai_model: AiModelMetadata, members: list[Stated], lead: Stated, first: int
) -> None:
    """What an enrichment fragment says of the base model *members* name,
    which the base document drew from those before index *first*: each
    later statement's spelling, as the base document named the package
    (the lead of its own statements); and what the fragment cannot record
    when the run's statement *lead* names it better: another name (not
    only another letter case of one Hub id), a link the package lacks."""
    held = [member for member in members if member.at < first]
    kept = held[lead_index([member.statement for member in held])]
    say_spellings(ai_model, members, kept, first)
    _say_held_relation(ai_model, members, lead, first)
    cannot = None if lead.at < first else _not_recordable(lead, kept)
    if cannot is not None:
        _say_not_recordable(ai_model, cannot, lead, kept)


def say_link_not_recorded(
    ai_model: AiModelMetadata, base: Stated, kept: Stated
) -> None:
    """Say (``WARNING:``) that an enrichment fragment cannot add the
    locator of the run's statement *base*, which names several base
    models the base document drew with none (the package of *kept* among
    them; owner ruling R-07 keeps it on each)."""
    _say_not_recordable(ai_model, _LINK, base, kept)


def _say_not_recordable(
    ai_model: AiModelMetadata, cannot: str, lead: Stated, kept: Stated
) -> None:
    """Say (``WARNING:``) what an enrichment fragment cannot record of the
    package *kept* drew, which *lead* names better (*cannot*)."""
    fmt, where = _model_where(ai_model)
    emit(
        log,
        FIELD_NOT_RECORDABLE_FRAGMENT_BASE,
        logging.WARNING,
        line={
            _NAME: FRAGMENT_BASE_RENAME_LINES,
            _LINK: FRAGMENT_BASE_LINK_LINES,
            _BOTH: FRAGMENT_BASE_NAME_LINES,
        }[cannot],
        format=fmt,
        file=where,
        base=lead.text,
        kept_base=kept.key,
    )


def _say_held_relation(
    ai_model: AiModelMetadata, members: list[Stated], lead: Stated, first: int
) -> None:
    """Say (``WARNING:``) that an enrichment fragment cannot add a relation
    the run's statements among *members* state of the base model they
    name and the base document's (those before index *first*) do not."""
    at = ai_model.base_model_relations_at

    def stated(run: bool) -> set[str]:
        return {
            word
            for member in members
            if (member.at >= first) is run
            for word in at.get(member.at, ())
        }

    if stated(True) - stated(False):
        _say_relation_not_added(ai_model, lead.text)


def _say_relation_not_added(ai_model: AiModelMetadata, base: str) -> None:
    """Say (``WARNING:``) that an enrichment fragment cannot add a
    relation of the base model *base*, which the base document drew."""
    fmt, where = _model_where(ai_model)
    emit(
        log,
        FIELD_NOT_RECORDABLE_FRAGMENT_RELATION,
        logging.WARNING,
        line=FRAGMENT_RELATION_LINES,
        format=fmt,
        file=where,
        base=base,
    )


def say_related_held(ai_model: AiModelMetadata, related: Collection[int]) -> None:
    """Say (:func:`_say_relation_not_added`, once per base model) that an
    enrichment fragment cannot add the relation its run stated of the
    statements at *related*, each the model file's (a card naming no base
    model states its relation of those): the base document drew them."""
    if not related:
        return
    # Each statement before the run's: the base document said its dots.
    held = stated_of(ai_model, len(stated_bases(ai_model)))
    by_index = {base.at: base for base in held}
    folded = model_bases(ai_model, own_name_key(ai_model))
    for group in folded.fold.groups:
        if any(folded.stated[member][0] in related for member in group.members):
            _say_relation_not_added(
                ai_model, by_index[folded.stated[group.lead][0]].text
            )


def _not_recordable(lead: Stated, kept: Stated) -> str | None:
    """What a fragment cannot record of the package the statement *kept*
    drew, which *lead* names better: another name (not only another
    letter case of one Hub id), a link it lacks, or both; ``None``:
    nothing."""
    renamed = lead.key != kept.key and not (
        statement_hub_id(*kept.statement) is not None
        and package_key(lead.key) == package_key(kept.key)
    )
    linked = kept.url is None and lead.url is not None
    if renamed:
        return _BOTH if linked else _NAME
    return _LINK if linked else None


def say_spellings(
    ai_model: AiModelMetadata, members: list[Stated], kept: Stated, first: int = 0
) -> None:
    """:func:`say_spelling` of each of *members* that names the package
    *kept* drew, once per text (of one text stated in several files, the
    first file by name), whatever their order: each as the member spelt
    as the package's name (the first file by name), else as *kept*; of
    two statements before index *first* (the base document's), none."""
    named = [m for m in members if m.text.strip() == kept.key]
    shown = min(named, key=lambda m: (m.source, m.text), default=kept)
    said = {shown.text}
    for member in sorted(members, key=lambda m: (m.text, m.source)):
        if member.text not in said and max(member.at, shown.at) >= first:
            said.add(member.text)
            say_spelling(ai_model, member, shown)


def _shown(text: str) -> str:
    """*text* as a line shows it: its credentials masked."""
    return masked_given_path(sanitize_url(text))


def say_spelling(ai_model: AiModelMetadata, base: Stated, kept: Stated) -> None:
    """The ``INFO:`` that the base model *base* of *ai_model* names the
    package the spelling *kept* names, each with its source; when the two
    show alike (they differ only in a masked value), that they differ only
    there."""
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


def _release(lead: Stated, identity: BaseIdentity) -> str:
    """The base model of *identity* as a line names it: its package's name
    (*lead*'s), and the version and the organisation stated of it."""
    said = [
        f"{label} {value}"
        for label, value in (
            ("version", identity.version),
            ("organization", identity.organization),
        )
        if value is not None
    ]
    return f"{lead.key} ({', '.join(said)})" if said else lead.key


def say_shared(
    ai_model: AiModelMetadata, bases: list[Stated], fold: BaseFold, first: int
) -> None:
    """The ``INFO:`` that a base model of *ai_model* (of *bases*, folded
    as *fold*), from index *first* on, which states no version and no
    organisation, names each of several base models (most often releases
    that differ by a version or an organisation): it adds no package of
    its own; and, when another such statement's locator is the one they
    take (``BaseFold.unkept``), that its own is on none, naming that one.
    Once per text and locator (of one stated in several files, the first
    file by name), the base models it names in an order of their own."""
    unkept: dict[int, int] = {}
    for index, kept in fold.unkept:
        unkept.setdefault(index, kept)
    said: set[tuple[str, str | None]] = set()
    shared = [(i, at) for i, at in fold.shared if bases[i].at >= first]
    for index, positions in sorted(
        shared, key=lambda s: (bases[s[0]].text, bases[s[0]].source)
    ):
        base = bases[index]
        key = (base.text, base.url if index in unkept else None)
        if key in said:
            continue
        said.add(key)
        named = sorted(
            _release(bases[fold.groups[at].lead], fold.groups[at].identity)
            for at in positions
        )
        fmt, where = _model_where(ai_model)
        if index in unkept:
            emit(
                log,
                MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
                logging.INFO,
                line=BASE_MODEL_SHARED_UNKEPT_LINE,
                format=fmt,
                file=where,
                base=_paged(base),
                base_source=base.source,
                kept_bases=named,
                kept_base=_paged(bases[unkept[index]]),
            )
            continue
        emit(
            log,
            MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
            logging.INFO,
            line=BASE_MODEL_SHARED_LINE,
            format=fmt,
            file=where,
            base=base.text,
            base_source=base.source,
            kept_bases=named,
        )


def _paged(lead: Stated) -> str:
    """The base model *lead* names as a tie's or a locator's line names it:
    its package's name, at its locator when it has one."""
    return lead.key if lead.url is None else f"{lead.key} at {lead.url}"


def say_ties(
    ai_model: AiModelMetadata, bases: list[Stated], fold: BaseFold, first: int
) -> None:
    """The ``INFO:`` that a base model of *ai_model* (of *bases*, folded
    as *fold*), from index *first* on, which states no page, names
    several base models that state different pages and joined the one its
    sort order reached first (a tie, owner ruling R-07). Once per text
    (of one text stated in several files, the first file by name)."""
    said: set[str] = set()
    joined = {i: g.lead for g in fold.groups for i in g.members}
    tied = [(i, at) for i, at in fold.ties if bases[i].at >= first]
    for index, positions in sorted(
        tied, key=lambda t: (bases[t[0]].text, bases[t[0]].source)
    ):
        base = bases[index]
        if base.text in said:
            continue
        said.add(base.text)
        fmt, where = _model_where(ai_model)
        emit(
            log,
            MODEL_FIELD_CONFLICT_BASE_MODEL_TIE,
            logging.INFO,
            line=BASE_MODEL_TIE_LINE,
            format=fmt,
            file=where,
            base=base.text,
            base_source=base.source,
            kept_bases=sorted(_paged(bases[fold.groups[at].lead]) for at in positions),
            kept_base=_paged(bases[joined[index]]),
        )


def say_paths(
    ai_model: AiModelMetadata, bases: list[Stated], fold: BaseFold, first: int
) -> None:
    """The ``INFO:`` that a card's local path of *ai_model* (of *bases*,
    folded as *fold*), from index *first* on, is a base model of its own,
    and why (owner ruling R-03), once per text, as :func:`say_ties`."""
    several = dict(fold.several)
    said: set[str] = set()
    for index, other in sorted(
        fold.apart, key=lambda a: (bases[a[0]].text, bases[a[0]].source)
    ):
        base = bases[index]
        if base.at < first or base.text in said:
            continue
        said.add(base.text)
        fmt, where = _model_where(ai_model)
        if other is not None:
            emit(
                log,
                MODEL_FIELD_CONFLICT_BASE_MODEL_PATH,
                logging.INFO,
                line=BASE_MODEL_PATH_SHARED_LINE,
                base_source=base.source,
                kept_base=bases[other].text,
                format=fmt,
                file=where,
                base=base.text,
            )
        elif index in several:
            emit(
                log,
                MODEL_FIELD_CONFLICT_BASE_MODEL_PATH,
                logging.INFO,
                line=BASE_MODEL_PATH_SEVERAL_LINE,
                base_source=base.source,
                number=several[index],
                format=fmt,
                file=where,
                base=base.text,
            )
        else:
            emit(
                log,
                MODEL_FIELD_CONFLICT_BASE_MODEL_PATH,
                logging.INFO,
                line=BASE_MODEL_PATH_LINE,
                base_source=base.source,
                format=fmt,
                file=where,
                base=base.text,
            )


def say_unmatched_tags(ai_model: AiModelMetadata, tags: list[str]) -> None:
    """Say once (``INFO:``) that the Hub relation *tags* of *ai_model*
    (their ids, in tag order) name no base model it states, so their
    relation is on no edge; nothing when there is none."""
    if not tags:
        return
    fmt, where = _model_where(ai_model)
    emit(
        log,
        MODEL_FIELD_CONFLICT_BASE_RELATION_TAG,
        logging.INFO,
        line=BASE_RELATION_TAG_LINE,
        format=fmt,
        file=where,
        number=len(tags),
        base=tags[0],
    )
