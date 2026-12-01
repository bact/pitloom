# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The lineage a GGUF file states: its base models, its model family and
the model it was converted from.

llama.cpp's ``gguf-py`` writes ``general.base_model.count`` and
``general.base_model.{id}.{name, author, version, organization,
description, url, doi, uuid, repo_url}`` from a model card's
``base_model``; ``general.source.{url, doi, uuid, repo_url}`` for the model
the file was converted from; and ``general.basename``, the model family
(the card's ``model_type``, else a part of the model's id). The GGUF
format states no derivation kind (fine-tune, quantised, ...): a base model
read here has none.

A base model is named by the Hub id of its ``repo_url`` when that is a Hub
model page (``Method: hub_model_id``), else by its ``name``, else by a
link. An entry ``gguf-py`` wrote from a card's ``owner/name`` (its
``repo_url`` that page, its ``name`` the title ``gguf-py`` made of the name
part) does not state its ``name``, ``organization`` or ``version``: they
were made up from the id, and are not read (as for a dataset,
:mod:`pitloom.extract.ai_model._gguf_datasets`). Every stated key stays in
``properties``.

The count bounds the read (a declared value never permits one): the
entries below it, at most as many as the file has keys, and at most
:data:`~pitloom.core.base_model.BASE_MODELS_CAP` base models, with one
``WARNING:`` past them. An entry the count names but the file does not
state is absent, silently.

See also: :mod:`pitloom.extract.ai_model.gguf` (the reader) and
:mod:`pitloom.core.base_model` (the record and its fold).
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Iterator, Mapping
from typing import Any, Final, TypedDict

from pitloom.core.ai_metadata import model_cap
from pitloom.core.base_model import (
    BASE_MODELS_CAP,
    BaseModelReference,
    distinct_base_models,
    hub_model_page_id,
)
from pitloom.core.evidence import Fact, record_fact
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.extract.ai_model._gguf_datasets import gguf_py_id, gguf_py_made_up
from pitloom.extract.ai_model._stated_text import stated_text

log = logging.getLogger(__name__)

__all__ = ["BASE_MODEL_COUNT_KEY", "GgufLineage", "gguf_lineage"]

#: llama.cpp's count of numbered base-model entries.
BASE_MODEL_COUNT_KEY: Final = "general.base_model.count"
#: The prefix of an entry's keys: ``general.base_model.<id>.<field>``.
_ENTRY_PREFIX: Final = "general.base_model."
#: How the model's provenance names the numbered entries as one field.
_NUMBERED_FIELD: Final = _ENTRY_PREFIX + "<id>.*"
#: The provenance method of a base model named by its ``repo_url``'s Hub id.
HUB_MODEL_ID_METHOD: Final = "hub_model_id"
_FAMILY_KEY: Final = "general.basename"
#: :class:`~pitloom.core.base_model.BaseModelReference` field -> the key
#: stating the converted-from model's page (web page or paper) and its
#: repository.
_SOURCE_URL_KEYS: Final = (
    ("url", "general.source.url"),
    ("repo_url", "general.source.repo_url"),
)
#: How the model's provenance names the ``general.source.*`` keys as one.
_SOURCE_FIELD: Final = "general.source.*"

#: :class:`~pitloom.core.base_model.BaseModelReference` field -> the entry
#: key stating it; ``url`` and ``repo_url`` are recorded as written.
_ENTRY_FIELDS: Final = (
    ("organization", "organization"),
    ("name", "name"),
    ("version", "version"),
    ("url", "url"),
    ("repo_url", "repo_url"),
)


class GgufLineage(TypedDict):
    """What :func:`gguf_lineage` returns: the
    :class:`~pitloom.core.ai_metadata.AiModelMetadata` fields it sets, by
    name, so the reader passes them as ``AiModelMetadata(..., **lineage)``."""

    base_models: list[BaseModelReference] | None
    model_family: str | None
    converted_from: BaseModelReference | None


def _entry_key(index: int, field: str) -> str:
    """The key of *field* of the numbered base-model entry *index*."""
    return f"{_ENTRY_PREFIX}{index}.{field}"


def _entry_count(fields: Mapping[str, Any]) -> int | None:
    """``general.base_model.count`` when it is a whole number, never more
    than the file has keys (a hostile count costs nothing); ``None`` when
    it is absent or no whole number."""
    count = fields.get(BASE_MODEL_COUNT_KEY)
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        if count is not None:
            log.debug("%s is not a whole number; ignored", BASE_MODEL_COUNT_KEY)
        return None
    return min(count, len(fields))


def _entry(
    fields: Mapping[str, Any], index: int, source: str
) -> BaseModelReference | None:
    """The base model of entry *index*; ``None`` (silently) when it states
    no name and no link."""
    stated = {
        attr: stated_text(fields.get(_entry_key(index, key)), scalar=attr == "version")
        for attr, key in _ENTRY_FIELDS
    }
    repo_url, name = stated["repo_url"], stated["name"]
    written = gguf_py_id(repo_url, name) if repo_url else None
    hub_id = hub_model_page_id(repo_url) if repo_url else None
    if hub_id is not None:
        id_key, model_id = "repo_url", hub_id
    else:
        named = [(k, text) for k in ("name", "repo_url", "url") if (text := stated[k])]
        if not named:
            return None
        id_key, model_id = named[0]
    id_entry = provenance_segment(source, "Field", _entry_key(index, id_key))
    if hub_id is not None:
        id_entry = provenance_segment(id_entry, "Method", HUB_MODEL_ID_METHOD)
    reference = BaseModelReference(model_id, provenance={"model_id": id_entry})
    for attr, key in _ENTRY_FIELDS:
        text = stated[attr]
        made_up = written is not None and (
            attr == "name" or gguf_py_made_up(key, text or "", written)
        )
        if text and not made_up:
            setattr(reference, attr, text)
            reference.provenance[attr] = provenance_segment(
                source, "Field", _entry_key(index, key)
            )
    return reference


def _base_models(
    fields: Mapping[str, Any], source: str, provenance: dict[str, str], where: str
) -> list[BaseModelReference] | None:
    """The base models the numbered entries state, in index order: ``[]``
    for a count of 0, ``None`` when there is no count or no entry states
    one."""
    count = _entry_count(fields)
    if count is None:
        return None

    def entries() -> Iterator[BaseModelReference]:
        for index in range(count):
            reference = _entry(fields, index, source)
            if reference is not None:
                yield reference

    kept = distinct_base_models(entries(), where, model_cap(BASE_MODELS_CAP, "gguf"))
    if count and not kept:
        return None
    provenance["base_models"] = provenance_segment(source, "Field", _NUMBERED_FIELD)
    return kept


def _link(fields: Mapping[str, Any], key: str) -> str | None:
    """*key*'s text when it is an ``http(s)`` link with no space in it."""
    text = stated_text(fields.get(key))
    if text is None:
        return None
    if text.lower().startswith(("http://", "https://")) and not any(
        c.isspace() for c in text
    ):
        return text
    log.debug("%s is not an http(s) link; ignored", key)
    return None


def _converted_from(
    fields: Mapping[str, Any], source: str, provenance: dict[str, str]
) -> BaseModelReference | None:
    """The model the file was converted from, as ``general.source.url`` (its
    page) and ``general.source.repo_url`` (its repository) state it, each
    kept as written; named by the Hub id of a Hub model page among them,
    else by the first link. ``None`` when neither states a link."""
    stated = [
        (attr, key, text)
        for attr, key in _SOURCE_URL_KEYS
        if (text := _link(fields, key)) is not None
    ]
    if not stated:
        return None
    hub = [
        (key, hub_id) for _, key, text in stated if (hub_id := hub_model_page_id(text))
    ]
    id_key, model_id = hub[0] if hub else (stated[0][1], stated[0][2])
    id_entry = provenance_segment(source, "Field", id_key)
    if hub:
        id_entry = provenance_segment(id_entry, "Method", HUB_MODEL_ID_METHOD)
    reference = BaseModelReference(model_id, provenance={"model_id": id_entry})
    for attr, key, text in stated:
        setattr(reference, attr, text)
        reference.provenance[attr] = provenance_segment(source, "Field", key)
    provenance["converted_from"] = provenance_segment(source, "Field", _SOURCE_FIELD)
    return reference


def gguf_lineage(
    fields: Mapping[str, Any],
    file_name: str,
    provenance: dict[str, str],
    where: str,
) -> GgufLineage:
    """The base models, model family (``general.basename``, declared) and
    converted-from model (``general.source.*``) of the GGUF *fields* read
    from *file_name*, their provenance set in *provenance*; *where* names
    the model in the cap warning."""
    source = provenance_source(file_name)
    found: dict[str, str] = {}
    family = stated_text(fields.get(_FAMILY_KEY))
    if family is not None:
        record_fact(
            provenance,
            "model_family",
            Fact.declared(family, file_name),
            functools.partial(found.__setitem__, "model_family"),
            entry=provenance_segment(source, "Field", _FAMILY_KEY),
        )
    return GgufLineage(
        base_models=_base_models(fields, source, provenance, where),
        model_family=found.get("model_family"),
        converted_from=_converted_from(fields, source, provenance),
    )
