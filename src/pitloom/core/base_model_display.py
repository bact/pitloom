# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A base model a GGUF entry states by its display name, and the one rule
every route compares a stated base model by, display name or not.

A GGUF ``general.base_model.<id>.name`` is a display name (the format calls
it a human-readable name), never a Hugging Face id: it gets no Hub
locator; a ``url`` the entry states is its locator, as stated. It names the
same model as a card's base model only when llama.cpp's ``gguf-py`` writes
it from that card's id: the forward transform of
``gguf.metadata.Metadata.apply_metadata_heuristic`` (gguf 0.19.0), an id's
name part through ``Metadata.id_to_title`` and its owner, as the
organization, through the same (:func:`written_key`). A display name is
never read back into an id.

The entry's ``version`` and ``organization`` tell apart two releases or
two makers of one name (:func:`details_agree`): beside a source that
states neither (a card), they agree; two entries agree only when both
state the same.

See also: :mod:`pitloom.core.base_model_key` (a stated text's name,
locator and identity) and :mod:`pitloom.core.base_models` (what a source
states).
"""

from __future__ import annotations

import json
import re
from typing import Final, NamedTuple

from pitloom.core.base_model_key import (
    base_model_identity,
    base_model_key,
    hub_model_of,
    is_own_base,
    package_key,
)

__all__ = [
    "BaseDetail",
    "details_agree",
    "id_to_title",
    "statement_hub_id",
    "statement_identity",
    "statement_is_own",
    "statement_key",
    "without_written",
    "written_key",
]

#: A word ``id_to_title`` keeps as written: a version (``v1.2``) or one that
#: starts with a digit (``7b``).
_KEPT_WORD_RE: Final = re.compile(r"(?:v\d+(?:\.\d+)*|\d.*)")
#: What starts a written key: no name key of a stated text starts with it.
_WRITTEN_MARK: Final = "\n"


class BaseDetail(NamedTuple):
    """What a GGUF entry states of a base model beside its text: whether
    the text is a *display* name (``name``, never a Hub id), the
    *version* and *organization* it states, and the *url* it states (the
    locator of a display name; ``None``: none)."""

    display: bool
    version: str | None = None
    organization: str | None = None
    url: str | None = None


def id_to_title(text: str) -> str:
    """*text* as ``gguf.metadata.Metadata.id_to_title`` (gguf 0.19.0)
    writes it: each ``-`` a space, runs of white space one, each word in
    lower case title-cased unless it is a version or starts with a digit
    (``bert-base-uncased`` is ``Bert Base Uncased``, ``gpt2`` ``Gpt2``)."""
    return " ".join(
        word.title() if word.islower() and not _KEPT_WORD_RE.fullmatch(word) else word
        for word in text.strip().replace("-", " ").split()
    )


def written_key(name: str, organization: str | None) -> str:
    """The key a display *name* of *organization* meets a card's id by: the
    two as ``gguf-py`` writes them (no name key of a text is one)."""
    return _WRITTEN_MARK + json.dumps([name, organization])


def _exact_key(text: str) -> str:
    """The key a text meets the same text by, stripped (a JSON string: no
    :func:`written_key`, a JSON list, is one)."""
    return _WRITTEN_MARK + json.dumps(text.strip())


def without_written(keys: frozenset[str]) -> frozenset[str]:
    """*keys* with no :func:`written_key` and no :func:`_exact_key`: the
    keys a package's name or locator meets them by."""
    return frozenset(key for key in keys if not key.startswith(_WRITTEN_MARK))


def _written_of_id(text: str) -> frozenset[str]:
    """The written key of the Hub id *text* names
    (:func:`~pitloom.core.base_model_key.hub_model_of`): its name part and
    owner through :func:`id_to_title`, as ``gguf-py`` writes an id; none for
    a text that names no Hub model."""
    hub_id = hub_model_of(text)
    if hub_id is None:
        return frozenset()
    owner, _, name = hub_id.rpartition("/")
    return frozenset({written_key(id_to_title(name), id_to_title(owner) or None)})


def statement_key(text: str, detail: BaseDetail | None) -> tuple[str, str | None]:
    """The package name and locator of the base model stated as *text*
    with *detail*: a display name as written, its stated ``url`` the
    locator; any other text by
    :func:`~pitloom.core.base_model_key.base_model_key`."""
    if detail is not None and detail.display:
        return text, detail.url
    return base_model_key(text)


def statement_identity(text: str, detail: BaseDetail | None) -> frozenset[str]:
    """The keys the base model stated as *text* with *detail* is compared
    by: a display name's :func:`written_key` (with the
    :func:`~pitloom.core.base_model_key.base_model_identity` of its stated
    ``url``); any other text's identity and the written key of the Hub id
    it names. Two Hub ids that differ by more than letter case never share a
    written key (the Hub allows no ``--`` and no edge ``-``). A display name
    of no organization also meets a text spelt exactly as it is
    (:func:`_exact_key`)."""
    if detail is not None and detail.display:
        keys = frozenset({written_key(text, detail.organization)})
        if detail.organization is None:
            keys |= {_exact_key(text)}
        if detail.url is not None:
            keys |= base_model_identity(detail.url)
        return keys
    return base_model_identity(text) | _written_of_id(text) | {_exact_key(text)}


def statement_hub_id(text: str, detail: BaseDetail | None) -> str | None:
    """The Hub id the base model stated as *text* names: none for a
    display name, else :func:`~pitloom.core.base_model_key.hub_model_of`."""
    if detail is not None and detail.display:
        return None
    return hub_model_of(text)


def statement_is_own(own_key: str, text: str, detail: BaseDetail | None) -> bool:
    """Whether the base model stated as *text* with *detail* names the
    model whose name compares as *own_key*: a display name spelt as that
    name (in any letter case) or whose ``url`` names it; any other text by
    :func:`~pitloom.core.base_model_key.is_own_base`."""
    if detail is not None and detail.display:
        return package_key(text).lower() == own_key.lower() or (
            detail.url is not None and is_own_base(own_key, detail.url)
        )
    return is_own_base(own_key, text)


def details_agree(first: BaseDetail | None, second: BaseDetail | None) -> bool:
    """Whether two base models' details can name one model: any detail
    agrees with none (a source that states no version, such as a card,
    names any release); two GGUF entries' details only when the
    ``version`` and the ``organization`` are each the same (stated by both,
    or by neither)."""
    if first is None or second is None:
        return True
    return (first.version, first.organization) == (
        second.version,
        second.organization,
    )
