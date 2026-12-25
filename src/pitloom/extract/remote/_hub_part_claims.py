# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim of each part of a Hub model's ``extra_data`` and
``extra_lists`` tables.

Each part has one source (the API answer, the card, the tokenizer's file),
so each has its own claim and its own entry, under ``extra_data.<key>`` or
``extra_list.<key>`` (a key is singular).

The one part with no claim: ``hf.url``, which Pitloom composes from the id
(its run-record default is ruled and not built yet). As every table holds
``hf.url``, every table keeps today's one entry beside its parts'
(:func:`table_entry`).

See also: :mod:`pitloom.extract.remote._hub_claims` (the claims of one
source each) and :mod:`pitloom.extract.remote.huggingface_field` (the
writers).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from typing import Final

from pitloom.core import claim as cm
from pitloom.extract.card_licence import CARD_LICENSE_POINTER
from pitloom.extract.remote._hub_claims import (
    TOKENIZER_CONFIG_FILE,
    HubRepo,
    api_claim,
    card_claim,
    file_claim,
    tag_claim,
    todays_entry,
)

__all__ = [
    "EXTRA_DATA",
    "extra_data_claims",
    "extra_lists_claims",
    "table_entry",
]

#: The field of the ``extra_data`` table, and the prefix of its parts'.
EXTRA_DATA: Final = "extra_data"
#: The prefix of the entries of the parts of ``extra_lists`` (a key is
#: singular; the part's own key follows as the table holds it).
_EXTRA_LISTS: Final = "extra_list"

#: The parts the API answer states: its pointer, who asserts it and the
#: rule of the revision (the commit only).
_API_PARTS: Final[Mapping[str, tuple[str, cm.Asserter, str | None]]] = {
    "hf.author": ("#/author", cm.OTHER_PARTY, None),
    "hf.sha": ("#/sha", cm.ORIGINATOR, cm.RULE_DEFAULT_BRANCH),
    "hf.created_at": ("#/createdAt", cm.OTHER_PARTY, None),
    "hf.last_modified": ("#/lastModified", cm.OTHER_PARTY, None),
}
#: The parts the card's front matter states, and where.
_CARD_PARTS: Final[Mapping[str, str]] = {
    "hf.library_name": "#/library_name",
    "hf.license_name": "#/license_name",
    "hf.license_raw": CARD_LICENSE_POINTER,
    "hf.model_index": "#/model-index",
}
#: The parts ``tokenizer_config.json`` states, and where.
_TOKENIZER_PARTS: Final[Mapping[str, str]] = {
    "hf.tokenizer_class": "#/tokenizer_class",
    "hf.tokenizer_max_length": "#/model_max_length",
}

#: The lists the card's front matter states: where, and what was taken.
_CARD_LISTS: Final[Mapping[str, tuple[str, str | None]]] = {
    "hf.language": ("#/language", None),
    "hf.tags": ("#/tags", "task names left out"),
}


def extra_data_claims(
    keys: Iterable[str], shared: Mapping[str, cm.Claim], repo: HubRepo
) -> list[cm.Claim]:
    """The claim of each of *keys* (the parts of ``extra_data`` held) that
    has one, in their order. *shared*: the parts that repeat a field of the
    model, each with that field's claim (``hf.model_id``, ``hf.base_model``,
    ``hf.base_model_relation``, ``hf.doi``). *repo*: the model's
    repository, the container of its card and files."""
    claims: list[cm.Claim] = []
    for key in keys:
        field = f"{EXTRA_DATA}.{key}"
        if key in shared:
            claims.append(dataclasses.replace(shared[key], field=field))
        elif key in _API_PARTS:
            pointer, asserter, rule = _API_PARTS[key]
            claims.append(api_claim(field, pointer, asserter, rule=rule))
        elif key in _CARD_PARTS:
            claims.append(card_claim(field, _CARD_PARTS[key], repo))
        elif key in _TOKENIZER_PARTS:
            claims.append(
                file_claim(field, TOKENIZER_CONFIG_FILE, _TOKENIZER_PARTS[key], repo)
            )
    return claims


def table_entry() -> str:
    """Today's one entry of the ``extra_data`` table: the entry of its
    part with no claim of its own (``hf.url``)."""
    return todays_entry("hub API / model card / tokenizer_config.json")


def extra_lists_claims(keys: Iterable[str], repo: HubRepo) -> list[cm.Claim]:
    """The claim of each of *keys* (the parts of ``extra_lists`` held:
    ``hf.language`` and ``hf.tags`` of the card, ``hf.arxiv`` of the tags
    the Hub adds), in their order. *repo*: as :func:`extra_data_claims`."""
    claims: list[cm.Claim] = []
    for key in keys:
        field = f"{_EXTRA_LISTS}.{key}"
        if key == "hf.arxiv":
            claims.append(tag_claim(field, "#/tags", note="prefix arxiv:"))
        elif key in _CARD_LISTS:
            pointer, note = _CARD_LISTS[key]
            claims.append(card_claim(field, pointer, repo, note=note))
    return claims
