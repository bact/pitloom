# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What is said of a model's base models a fold cannot merge as stated: a
statement naming several (and a locator none of them takes), a tie
broken by sort order, a card's local path kept apart.

See also: :mod:`pitloom.assemble.spdx3._ai_base_model_stated` (the
statements, and their spellings said) and
:mod:`pitloom.core.base_model_fold` (the fold).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from pitloom.assemble.spdx3._ai_base_model_stated import shown_text
from pitloom.assemble.spdx3._ai_package import _model_where
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    BASE_MODEL_PATH_LINE,
    BASE_MODEL_PATH_SEVERAL_LINE,
    BASE_MODEL_PATH_SHARED_LINE,
    BASE_MODEL_SHARED_LINE,
    BASE_MODEL_SHARED_UNKEPT_LINE,
    BASE_MODEL_TIE_LINE,
    MODEL_FIELD_CONFLICT_BASE_MODEL_PATH,
    MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
    MODEL_FIELD_CONFLICT_BASE_MODEL_TIE,
)

if TYPE_CHECKING:
    from pitloom.assemble.spdx3._ai_base_model_stated import Stated
    from pitloom.core.ai_metadata import AiModelMetadata
    from pitloom.core.base_model_display import BaseIdentity
    from pitloom.core.base_model_fold import BaseFold

__all__ = ["say_paths", "say_shared", "say_ties"]

log = logging.getLogger(__name__)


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
    Once per text and locator as a line shows them (:func:`shown_text`:
    two that differ only in a masked value are one; of one stated in
    several files, the first file by name), the base models it names in an
    order of their own."""
    unkept: dict[int, int] = {}
    for index, kept in sorted(fold.unkept, key=lambda u: _said_order(bases[u[1]])):
        unkept.setdefault(index, kept)
    said: set[tuple[str, str | None]] = set()
    shared = [(i, at) for i, at in fold.shared if bases[i].at >= first]
    for index, positions in sorted(shared, key=lambda s: _said_order(bases[s[0]])):
        base = bases[index]
        key = (shown_text(base.text), _locator_shown(base, index in unkept))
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


def _locator_shown(base: Stated, unkept: bool) -> str | None:
    """The locator of *base* as its line shows it when the line names it
    (*unkept*), else ``None``."""
    return shown_text(base.url) if unkept and base.url is not None else None


def _said_order(base: Stated) -> tuple[str, str, str, str]:
    """An order of statements a line is said of that does not depend on
    where they stand: the text as shown, the text, the locator, the
    source."""
    return shown_text(base.text), base.text, base.url or "", base.source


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


def _displayed(base: Stated) -> bool:
    """Whether *base* holds a GGUF display name."""
    return base.detail is not None and base.detail.display


def say_paths(
    ai_model: AiModelMetadata, bases: list[Stated], fold: BaseFold, first: int
) -> None:
    """The ``INFO:`` that a card's local path of *ai_model* (of *bases*,
    folded as *fold*), from index *first* on, is a base model of its own,
    and why (owner ruling R-03), once per text as a line shows it
    (:func:`shown_text`), as :func:`say_ties`; not when its base model
    holds a GGUF display name all the same (one spelt as the path, the
    spelling line says it)."""
    several = dict(fold.several)
    said = {
        bases[i].text
        for group in fold.groups
        if any(_displayed(bases[m]) for m in group.members)
        for i in group.members
    }
    lines: set[str] = set()
    for index, other in sorted(fold.apart, key=lambda a: _said_order(bases[a[0]])):
        base = bases[index]
        line = shown_text(base.text)
        if base.at < first or base.text in said or line in lines:
            continue
        lines.add(line)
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
