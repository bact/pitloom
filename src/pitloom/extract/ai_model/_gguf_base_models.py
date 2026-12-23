# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a GGUF file names.

llama.cpp's ``gguf-py`` writes ``general.base_model.count`` and
``general.base_model.{id}.{name, author, version, organization,
description, url, doi, uuid, repo_url}`` from a model card's
``base_model``. Each entry names one base model by its ``repo_url`` (for a
card's id with an owner, ``gguf-py`` writes the model's Hub page there),
else its ``name``, a display name, never a Hub id, its locator the
entry's ``url`` as stated (:mod:`pitloom.core.base_model_display`), else
its ``url``, the text as stated. A ``repo_url`` that cannot be a locator
(one on a Hub host that names no Hub model, as ``gguf-py`` writes a
card's local path, or one with a ``.`` or ``..`` part) gives way to the
entry's ``name`` when it states one. Its ``version`` and ``organization`` are
details beside the text (:class:`~pitloom.core.base_model_display.BaseDetail`),
never part of it: the assembler maps them to the stub's version and
originator, and two entries that state different ones are two base
models (one that leaves either out names any). An
entry that states none of the three names no base model, silently. The
GGUF format states no relation (fine-tune, quantised, ...) of these.

``general.source.repo_url`` (else ``general.source.url``) names the model
the file was converted from: one more base model, after the entries, its
claim at that key and its relation ``converted``; a source naming the
model itself is no base model of it, and states no relation
(:func:`drop_own_source`). A count of 0 says the
model converted named no base of its own, so beside a source the file
names that one. Every key stays in ``properties``.

The count bounds the read (a declared value never permits one): the
entries below it (none, with one ``WARNING:``, for a count that is no
whole number of 0 or more; none, silently, with no count), at most as
many as the file has keys, and at most :data:`GGUF_BASE_MODELS_CAP` base
models, with one ``WARNING:`` past them.

See also: :mod:`pitloom.extract.ai_model.gguf` (the reader) and
:mod:`pitloom.core.base_models` (each base model once, the entry).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Mapping
from itertools import chain
from typing import Any, Final, NamedTuple

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail, statement_is_own, statement_key
from pitloom.core.base_model_key import own_name_key
from pitloom.core.base_model_words import StatedBase, say_no_base, settle_bases
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODEL_RELATION_FIELD,
    MAX_BASE_MODELS,
    RELATION_CONVERTED,
    base_models_entry,
    distinct_bases,
)
from pitloom.core.legacy_entry import claims_entry
from pitloom.extract.ai_model._content_claims import model_claim
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.messages import emit
from pitloom.messages.files import Cap
from pitloom.messages.model_fields import GGUF_BASE_COUNT_LINE, MODEL_FIELD_UNREADABLE

log = logging.getLogger(__name__)

__all__ = ["GGUF_BASE_MODELS_CAP", "GgufBases", "read_gguf_base_models"]

#: llama.cpp's count of numbered base-model entries.
_COUNT_KEY: Final = "general.base_model.count"
#: The prefix of an entry's keys: ``general.base_model.<id>.<field>``.
_ENTRY_PREFIX: Final = "general.base_model."
#: The entry fields that name a base model, in the order tried.
_NAMING_FIELDS: Final = ("repo_url", "name", "url")
#: The keys that name the model the file was converted from, in the
#: order tried.
_SOURCE_KEYS: Final = ("general.source.repo_url", "general.source.url")
#: The entry fields stated beside the text, in the order of
#: :class:`~pitloom.core.base_model_display.BaseDetail`.
_DETAIL_FIELDS: Final = ("version", "organization", "url")

#: The most base models read from one GGUF file, as for a model card.
GGUF_BASE_MODELS_CAP: Final = Cap(MAX_BASE_MODELS, "entry", "GGUF-base-models")


def _entry_count(fields: Mapping[str, Any]) -> int | None:
    """``general.base_model.count`` when it is a whole number of 0 or more,
    never more than the file has keys (a hostile count costs nothing);
    ``None`` when it is absent (silently) or is no such number (one
    ``WARNING:``: llama.cpp writes it as an unsigned integer)."""
    if _COUNT_KEY not in fields:
        return None
    count = fields[_COUNT_KEY]
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        emit(
            log,
            MODEL_FIELD_UNREADABLE,
            logging.WARNING,
            line=GGUF_BASE_COUNT_LINE,
            entry=_COUNT_KEY,
            fields=(BASE_MODEL_FIELD,),
        )
        return None
    return min(count, len(fields))


def _entry(fields: Mapping[str, Any], index: int) -> StatedBase | None:
    """The base model the entry *index* names: by the first of its
    ``repo_url``, ``name`` and ``url`` it states (by its ``name`` before a
    ``repo_url`` that cannot be a locator, :func:`_unlocated`), with its
    ``version`` and ``organization`` (and for a ``name``, the ``url`` it
    is at) as its detail, read at each key that states one; ``None`` when
    it states none of the three."""

    def key(field: str) -> str:
        return f"{_ENTRY_PREFIX}{index}.{field}"

    def read(field: str) -> str | None:
        return stated_text(fields.get(key(field)), scalar=field == "version")

    naming = next((field for field in _NAMING_FIELDS if read(field)), None)
    if naming is None:
        return None
    unlocated = naming == "repo_url" and _unlocated(str(read(naming)))
    if unlocated and read("name"):
        naming = "name"
    display = naming == "name"
    beside = [f for f in _DETAIL_FIELDS if (display or f != "url") and read(f)]
    if display and unlocated:
        beside.append("repo_url")
    detail = BaseDetail(
        display,
        read("version"),
        read("organization"),
        read("url") if display else None,
        repo=naming == "repo_url" or unlocated,
        repo_url=read("repo_url") if display else None,
    )
    keys = tuple(key(field) for field in (naming, *beside))
    return StatedBase(str(read(naming)), keys[0] if len(keys) == 1 else keys, detail)


def _unlocated(repo_url: str) -> bool:
    """Whether the ``repo_url`` *repo_url* cannot be a locator
    (:func:`~pitloom.core.base_model_display.statement_key`: one on a Hub
    host that names no Hub model, one with a ``.`` or ``..`` part)."""
    return statement_key(repo_url, BaseDetail(False, repo=True))[1] is None


def _stated(fields: Mapping[str, Any], count: int) -> Iterator[StatedBase]:
    """The base model each of the first *count* entries names
    (:func:`_entry`), and the keys it is read at."""
    for index in range(count):
        found = _entry(fields, index)
        if found is not None:
            yield found


def _source(fields: Mapping[str, Any]) -> StatedBase | None:
    """The model the file was converted from, named by the first of
    :data:`_SOURCE_KEYS` it states, read at that key; ``None`` when it
    states neither."""
    for key in _SOURCE_KEYS:
        text = stated_text(fields.get(key))
        if text:
            return StatedBase(text, key, BaseDetail(False, repo=key == _SOURCE_KEYS[0]))
    return None


class GgufBases(NamedTuple):
    """The base models a GGUF file names (:func:`read_gguf_base_models`):
    each text, the detail of each by its index, and the relations stated
    of each by its index (``converted`` of the source)."""

    texts: list[str]
    details: dict[int, BaseDetail]
    relations: dict[int, tuple[str, ...]]


def read_gguf_base_models(
    fields: Mapping[str, Any], where: str, label: str, provenance: dict[str, str]
) -> GgufBases | None:
    """The base models the GGUF *fields* of the file *label* name, each
    once (:func:`~pitloom.core.base_models.distinct_bases`), in entry order,
    then the model it was converted from (:func:`_source`), and the detail
    of each by its index; their entry, one claim per base model at the keys
    it was read at, goes in *provenance*, as does the claim of the source's
    relation. ``[]`` for a count of 0 and no source, its claim at the
    count's key, or for an entry ``none`` (``gguf-py`` writes a card's words
    so) beside no base model, its claim at the entry's; ``None`` when there
    is neither a count nor a source, or no entry below the count names one:
    a placeholder names none
    (:func:`~pitloom.core.base_model_words.settle_bases`, one ``INFO:``
    each). *where* names the model in the
    over-cap warning."""
    count = _entry_count(fields)
    source = _source(fields)
    if count is None and source is None:
        return None
    settled = settle_bases(
        chain(_stated(fields, count or 0), [source] if source else [])
    )
    say_no_base(log, settled, label, once=False)
    if settled.none is not None or (count == 0 and source is None):
        # The file states that the model has none.
        at = _COUNT_KEY if settled.none is None else settled.none.location
        claim = model_claim(BASE_MODEL_FIELD, label, at)
        provenance[BASE_MODEL_FIELD] = base_models_entry([claim], cut=False)
        return GgufBases([], {}, {})
    kept, cut = distinct_bases(settled.named, GGUF_BASE_MODELS_CAP, where, say_on=log)
    if not kept:
        return None
    claims = [model_claim(BASE_MODEL_FIELD, label, base.location) for base in kept]
    provenance[BASE_MODEL_FIELD] = base_models_entry(claims, cut=cut)
    details = {i: base.detail for i, base in enumerate(kept) if base.detail}
    # The source, or the entry spelt as it with its detail, which
    # distinct_bases kept in its place.
    relations: dict[int, tuple[str, ...]] = {
        i: (RELATION_CONVERTED,)
        for i, base in enumerate(kept)
        if source is not None
        and (base.text, base.detail) == (source.text, source.detail)
    }
    if relations and source is not None:
        relation = model_claim(BASE_MODEL_RELATION_FIELD, label, source.location)
        provenance[BASE_MODEL_RELATION_FIELD] = claims_entry(relation)
    return GgufBases([base.text for base in kept], details, relations)


def drop_own_source(model: AiModelMetadata) -> None:
    """Leave out of *model* the relation ``converted`` of a source that
    names the model itself
    (:func:`~pitloom.core.base_model_display.statement_is_own`), and its
    claim: the assembler draws no edge to it, so nothing would carry it."""
    own = own_name_key(model)
    texts = model.base_models or []
    at = model.base_model_relations_at
    for index in [i for i, words in at.items() if RELATION_CONVERTED in words]:
        if statement_is_own(own, texts[index], model.base_model_details.get(index)):
            del at[index]
    if not at:
        model.provenance.pop(BASE_MODEL_RELATION_FIELD, None)
