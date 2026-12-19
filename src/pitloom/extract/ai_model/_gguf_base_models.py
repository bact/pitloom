# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a GGUF file names.

llama.cpp's ``gguf-py`` writes ``general.base_model.count`` and
``general.base_model.{id}.{name, author, version, organization,
description, url, doi, uuid, repo_url}`` from a model card's
``base_model``. Each entry names one base model by its ``repo_url`` (for a
card's Hub id, ``gguf-py`` writes the model's Hub page there), else its
``name`` (with its ``version`` and ``organization``, which tell apart two
entries of one name), else its ``url``, the text as stated: the assembler
reads a Hub page as that model's id
(:mod:`pitloom.assemble.spdx3._ai_base_model`). An entry that states none
of the three names no base model, silently. The GGUF format states no
relation (fine-tune, quantised, ...). Every key stays in ``properties``.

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
from typing import Any, Final

from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    MAX_BASE_MODELS,
    StatedBase,
    base_models_entry,
    distinct_bases,
)
from pitloom.extract.ai_model._content_claims import model_claim
from pitloom.extract.ai_model._stated_text import first_stated_text, stated_text
from pitloom.messages import emit
from pitloom.messages.files import Cap
from pitloom.messages.model_fields import GGUF_BASE_COUNT_LINE, MODEL_FIELD_UNREADABLE

log = logging.getLogger(__name__)

__all__ = ["BASE_MODEL_COUNT_KEY", "GGUF_BASE_MODELS_CAP", "read_gguf_base_models"]

#: llama.cpp's count of numbered base-model entries.
BASE_MODEL_COUNT_KEY: Final = "general.base_model.count"
#: The prefix of an entry's keys: ``general.base_model.<id>.<field>``.
_ENTRY_PREFIX: Final = "general.base_model."
#: The entry fields that name a base model, in the order tried.
_NAMING_FIELDS: Final = ("repo_url", "name", "url")
#: The entry fields that tell apart two base models of one ``name``, in
#: the order a name states them.
_DETAIL_FIELDS: Final = ("version", "organization")

#: The most base models read from one GGUF file, as for a model card.
GGUF_BASE_MODELS_CAP: Final = Cap(MAX_BASE_MODELS, "entry", "GGUF-base-models")


def _entry_count(fields: Mapping[str, Any]) -> int | None:
    """``general.base_model.count`` when it is a whole number of 0 or more,
    never more than the file has keys (a hostile count costs nothing);
    ``None`` when it is absent (silently) or is no such number (one
    ``WARNING:``: llama.cpp writes it as an unsigned integer)."""
    if BASE_MODEL_COUNT_KEY not in fields:
        return None
    count = fields[BASE_MODEL_COUNT_KEY]
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        emit(
            log,
            MODEL_FIELD_UNREADABLE,
            logging.WARNING,
            line=GGUF_BASE_COUNT_LINE,
            entry=BASE_MODEL_COUNT_KEY,
            fields=(BASE_MODEL_FIELD,),
        )
        return None
    return min(count, len(fields))


def _named(fields: Mapping[str, Any], index: int, key: str, text: str) -> StatedBase:
    """The base model the entry *index* names by *text*, read at *key*:
    a ``name`` with the entry's ``version`` and ``organization`` when it
    states them (``Mistral (version v0.1, organization Mistral AI)``, read
    at each key), so two entries of one name and two releases are two base
    models; a ``repo_url`` or ``url`` as it is (a URL names one release)."""
    if not key.endswith(".name"):
        return StatedBase(text, key)
    keys, details = [key], []
    for field in _DETAIL_FIELDS:
        detail_key = f"{_ENTRY_PREFIX}{index}.{field}"
        detail = stated_text(fields.get(detail_key))
        if detail:
            keys.append(detail_key)
            details.append(f"{field} {detail}")
    if not details:
        return StatedBase(text, key)
    return StatedBase(f"{text} ({', '.join(details)})", tuple(keys))


def _stated(fields: Mapping[str, Any], count: int) -> Iterator[StatedBase]:
    """The base model each of the first *count* entries names
    (:func:`_named`), and the key or keys it is read at."""
    for index in range(count):
        keys = (f"{_ENTRY_PREFIX}{index}.{field}" for field in _NAMING_FIELDS)
        found = first_stated_text(fields, keys)
        if found is not None:
            yield _named(fields, index, *found)


def read_gguf_base_models(
    fields: Mapping[str, Any], where: str, label: str, provenance: dict[str, str]
) -> list[str] | None:
    """The base models the GGUF *fields* of the file *label* name, each
    once (:func:`~pitloom.core.base_models.distinct_bases`), in entry order;
    their entry, one claim per base model at the key it was read at, goes
    in *provenance*. ``[]`` for a count of 0, its claim at the count's
    key; ``None`` when there is no count, or no entry below it names one.
    *where* names the model in the over-cap warning."""
    count = _entry_count(fields)
    if count is None:
        return None
    if count == 0:  # the file states the model has none
        claim = model_claim(BASE_MODEL_FIELD, label, BASE_MODEL_COUNT_KEY)
        provenance[BASE_MODEL_FIELD] = base_models_entry([claim], cut=False)
        return []
    kept, cut = distinct_bases(
        _stated(fields, count), GGUF_BASE_MODELS_CAP, where, say_on=log
    )
    if not kept:
        return None
    claims = [model_claim(BASE_MODEL_FIELD, label, base.location) for base in kept]
    provenance[BASE_MODEL_FIELD] = base_models_entry(claims, cut=cut)
    return [base.text for base in kept]
