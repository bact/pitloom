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
from typing import NamedTuple

from pitloom.assemble.spdx3._ai_package import _model_where
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import (
    BaseDetail,
    BaseGroup,
    BaseIdentity,
    lead_index,
    statement_key,
)
from pitloom.core.base_model_key import dot_segment_part
from pitloom.core.base_models import BASE_MODEL_FIELD, stated_bases
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.url_masking import masked_given_path, sanitize_url
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    BASE_DOT_PATH_LINE,
    BASE_DOT_REVISION_LINE,
    BASE_MODEL_MASKED_SPELLING_LINE,
    BASE_MODEL_SHARED_LINE,
    BASE_MODEL_SPELLING_LINE,
    FIELD_NOT_RECORDABLE_FRAGMENT_BASE,
    FRAGMENT_BASE_NAME_LINES,
    MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
    MODEL_FIELD_INVALID_BASE_DOT_SEGMENT,
)

__all__ = ["Stated", "say_held", "say_shared", "say_spelling", "stated_of"]

log = logging.getLogger(__name__)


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
    (:func:`~pitloom.core.base_model_key.has_dot_segment`; a display name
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
    (the lead of its own statements); and that the fragment cannot rename
    that package when the run's statement *lead* names it better."""
    held = [member for member in members if member.at < first]
    kept = held[lead_index([member.statement for member in held])]
    for member in members:
        if member.at >= first:
            say_spelling(ai_model, member, kept)
    if lead.at >= first and (lead.key, lead.url) != (kept.key, kept.url):
        fmt, where = _model_where(ai_model)
        emit(
            log,
            FIELD_NOT_RECORDABLE_FRAGMENT_BASE,
            logging.WARNING,
            line=FRAGMENT_BASE_NAME_LINES,
            format=fmt,
            file=where,
            base=lead.text,
            kept_base=kept.text,
        )


def _shown(text: str) -> str:
    """*text* as a line shows it: its credentials masked."""
    return masked_given_path(sanitize_url(text))


def say_spelling(ai_model: AiModelMetadata, base: Stated, kept: Stated) -> None:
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


def _release(lead: Stated, identity: BaseIdentity) -> str:
    """The base model of *identity* as a line names it: its package's name
    (*lead*'s), and the version and the organization stated of it."""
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
    ai_model: AiModelMetadata,
    base: Stated,
    named: list[tuple[Stated, BaseGroup]],
) -> None:
    """The ``INFO:`` that the base model *base* of *ai_model* names each
    of several base models (*named*: each's lead and group), which differ
    by a version or an organization: it adds no package of its own."""
    fmt, where = _model_where(ai_model)
    emit(
        log,
        MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
        logging.INFO,
        line=BASE_MODEL_SHARED_LINE,
        format=fmt,
        file=where,
        base=base.text,
        base_source=base.source,
        kept_bases=[_release(lead, group.identity) for lead, group in named],
    )
