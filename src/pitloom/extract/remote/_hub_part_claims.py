# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim of each part of a Hub model's ``extra_data`` and
``extra_lists`` tables.

Each part has one source (the API answer, the card, the tokenizer's file),
so each has its own claim and its own entry, under ``extra_data.<key>`` or
``extra_lists.<key>``.

Parts with no claim here: ``hf.url``, which Pitloom composes from the id,
and ``hf.license_name`` and ``hf.license_raw``, whose claims are the
licence's; while the licence entries keep today's form, a table that holds
one of the two keeps today's one entry for the table beside its parts'
(:func:`licence_parts_entry`).

See also: :mod:`pitloom.extract.remote._hub_claims` (the claims of one
source each) and :mod:`pitloom.extract.remote.huggingface_field` (the
writers).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.extract.remote._hub_claims import (
    TOKENIZER_CONFIG_FILE,
    HubRepo,
    api_claim,
    card_claim,
    file_claim,
    tag_claim,
)

__all__ = [
    "EXTRA_DATA",
    "extra_data_claims",
    "extra_lists_claims",
    "licence_parts_entry",
]

#: The field of the ``extra_data`` table, and the prefix of its parts'.
EXTRA_DATA: Final = "extra_data"
_EXTRA_LISTS: Final = "extra_lists"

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
    "hf.model_index": "#/model-index",
}
#: The parts ``tokenizer_config.json`` states, and where.
_TOKENIZER_PARTS: Final[Mapping[str, str]] = {
    "hf.tokenizer_class": "#/tokenizer_class",
    "hf.tokenizer_max_length": "#/model_max_length",
}
#: The parts whose claims are the licence's, written with the licence.
_LICENCE_PARTS: Final = frozenset({"hf.license_name", "hf.license_raw"})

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


def licence_parts_entry(keys: Iterable[str]) -> str | None:
    """Today's one entry of the ``extra_data`` table, when *keys* (its
    parts held) name a part whose claim is the licence's; else ``None``."""
    if _LICENCE_PARTS.isdisjoint(keys):
        return None
    return provenance_segment(
        provenance_source("Hugging Face Hub"),
        "Field",
        "hub API / model card / tokenizer_config.json",
    )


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
