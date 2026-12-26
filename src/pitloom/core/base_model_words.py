# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""A stated base model that names none: a placeholder (``UNKNOWN``,
``N/A``), which states nothing, so the next source is asked, and ``none``,
the statement that there is no base model (as an empty list is). One rule
for every route that states a base model (a card, a GGUF header, a library
caller), read through the ``base-model`` row of
:mod:`pitloom.core.value_strength`. A repository whose last part is such a
word (``org/none``) is a base model.

See also: :mod:`pitloom.core.base_model_card` (a card's ``base_model``),
:mod:`pitloom.core.base_model_caller` (a library caller's) and
:mod:`pitloom.core.base_models` (the base models of a model).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import NamedTuple

from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_key import hub_model_of
from pitloom.core.value_strength import Strength, strength_of
from pitloom.logging_config import once_path
from pitloom.messages import emit
from pitloom.messages.model_fields import (
    BASE_NONE_LINE,
    BASE_PLACEHOLDER_LINE,
    MODEL_FIELD_INVALID_BASE_PLACEHOLDER,
)

__all__ = [
    "SettledBases",
    "StatedBase",
    "base_strength",
    "say_no_base",
    "settle_bases",
]


class StatedBase(NamedTuple):
    """One base model as a source states it: its *text* (a card's as stated,
    white space and all; a GGUF entry's stripped), the
    *location* it was read at (a JSON Pointer of a card, or the GGUF keys of
    its entry that state it) and the *detail* a GGUF entry states beside
    the text (``None``: a source that states none)."""

    text: str
    location: str | tuple[str, ...]
    detail: BaseDetail | None = None


class SettledBases(NamedTuple):
    """The statements of one source, settled (:func:`settle_bases`): each
    that names a base model (*named*, in order), each that names none
    (*nameless*: a placeholder, a ``none``, in order), and the first
    ``none`` beside no base model, by which the source states that there is
    none (*none*; ``None``: it does not)."""

    named: list[StatedBase]
    nameless: list[StatedBase]
    none: StatedBase | None


def base_strength(text: str, detail: BaseDetail | None = None) -> Strength | None:
    """What kind of statement the base model *text* (with *detail*) is:
    real, a placeholder, none, or absent (``None``: blank). A Hub URL is
    read by the id it names (``gguf-py`` writes a card's ``N/A`` as
    ``https://huggingface.co/N/A``) when that id has an owner; a display
    name whose entry states its page is real, whatever the name."""
    if detail is not None and detail.display and detail.url:
        return Strength.REAL
    found = strength_of("base-model", text)
    if found is Strength.REAL and "://" in text:
        hub_id = hub_model_of(text) or ""
        if "/" in hub_id:
            return strength_of("base-model", hub_id)
    return found


def settle_bases(stated: Iterable[StatedBase]) -> SettledBases:
    """The statements *stated* of one source, a blank one left out: those
    naming a base model stand; a placeholder is no statement; a ``none``
    beside a base model is contradicted by it, so it is left out too, and
    beside none it states that there is none."""
    named: list[StatedBase] = []
    nameless: list[StatedBase] = []
    nones: list[StatedBase] = []
    for base in stated:
        strength = base_strength(base.text, base.detail)
        if strength is Strength.REAL:
            named.append(base)
        elif strength is not None:
            nameless.append(base)
            if strength is Strength.NONE:
                nones.append(base)
    return SettledBases(named, nameless, nones[0] if nones and not named else None)


def say_no_base(
    log: logging.Logger, settled: SettledBases, where: str, *, once: bool = True
) -> None:
    """The ``INFO:`` on *log* for each word of *settled* that names no base
    model, once per word (in any case) and file: that it states there is
    none, when that is the source's statement, else that it is left out.
    *where* names the file or the model. Not *once*: a model reader, which
    may be handed two models under one temporary name, says it on every
    read."""
    said: set[str] = set()
    for text, _, detail in settled.nameless:
        word = text.strip().casefold()
        if word in said:
            continue
        said.add(word)
        none = settled.none is not None and base_strength(text, detail) is Strength.NONE
        emit(
            log,
            MODEL_FIELD_INVALID_BASE_PLACEHOLDER,
            logging.INFO,
            line=BASE_NONE_LINE if none else BASE_PLACEHOLDER_LINE,
            once=f"base-placeholder:{once_path(where)}:{word}" if once else None,
            file=where,
            base=text.strip(),
        )
