# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hugging Face Hub dataset's id, as a model card or a GGUF file names a
dataset: a bare id, or the dataset's page ``https://huggingface.co/datasets/<id>``
on any Hub host (:func:`~pitloom.core.hub_areas.is_hub_host`).
One rule for every reader, so none locates a dataset at a page the Hub
cannot have.

See also: :mod:`pitloom.core.hub_areas` (the reserved first segments) and
:mod:`pitloom.core.hub_repo_id` (an id's shape).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Final, NamedTuple
from urllib.parse import urlsplit

from pitloom.core.dataset_metadata import DatasetMetadata
from pitloom.core.dataset_names import dataset_key, distinct_dataset_names
from pitloom.core.hub_areas import first_part_reserved, is_hub_host
from pitloom.core.hub_repo_id import is_hub_repo_id
from pitloom.core.internal_error import reraise_internal
from pitloom.core.provenance import provenance_segment
from pitloom.messages.files import Cap

__all__ = [
    "CARD_DATASETS_FIELD",
    "CardDatasetSource",
    "HUB_DATASETS_PREFIX",
    "HUB_DATASET_ID_METHOD",
    "hub_card_dataset",
    "hub_card_datasets",
    "hub_dataset_page",
    "is_hub_dataset_id",
]

#: The provenance method of a dataset named by the Hub id its page names, or
#: located at the page its Hub id derives.
HUB_DATASET_ID_METHOD: Final = "hub_dataset_id"
#: The provenance ``Field`` of a model card's ``datasets`` list, on the Hub
#: or in a local card.
CARD_DATASETS_FIELD: Final = "model card YAML (datasets)"
#: The Hub's dataset pages: the prefix of ``<prefix><id>``.
HUB_DATASETS_PREFIX: Final = "https://huggingface.co/datasets/"


def is_hub_dataset_id(name: str) -> bool:
    """Whether *name* is a Hub dataset's repository id: a repository id
    (:func:`~pitloom.core.hub_repo_id.is_hub_repo_id`) whose owner, when it
    has one, is no name the Hub reserves
    (:func:`~pitloom.core.hub_areas.first_part_reserved`: ``docs/x``,
    ``Models/y``). A legacy one-part id (``squad``) has no owner."""
    return is_hub_repo_id(name) and not ("/" in name and first_part_reserved(name))


def hub_dataset_page(url: str) -> str | None:
    """The Hub id an ``http(s)://huggingface.co/datasets/<id>`` *url* names
    (:func:`is_hub_dataset_id`), on any Hub host in any case
    (:func:`~pitloom.core.hub_areas.is_hub_host`: ``hf.co``, ``www.``);
    ``None`` for any other text: another host or a port, credentials, a
    query, a fragment, a deeper path, a reserved owner, text ``urlsplit``
    refuses, or a white-space or non-printable character anywhere
    (``urlsplit`` drops a tab or a newline), as
    :func:`~pitloom.extract.dataset.values.stated_url` refuses one."""
    if any(c.isspace() or not c.isprintable() for c in url):
        return None
    try:
        parts = urlsplit(url)
    except ValueError as exc:  # an unclosed "[" of an IPv6 host
        reraise_internal(exc)
        return None
    if (
        parts.scheme not in ("http", "https")  # urlsplit lower-cases it
        or not is_hub_host(parts.netloc)
        or parts.query
        or parts.fragment
    ):
        return None
    area, _, hub_id = parts.path.strip("/").partition("/")
    # a Hub id has at most one "/": a deeper path is no Hub id
    return hub_id if area == "datasets" and is_hub_dataset_id(hub_id) else None


class CardDatasetSource(NamedTuple):
    """How a model card's route cites and locates the datasets it lists."""

    #: The provenance of a name or location as the card writes it.
    stated: str
    #: The provenance, with no ``Method``, of a name read from a dataset
    #: page: :data:`HUB_DATASET_ID_METHOD` is appended to it.
    from_page: str
    #: Whether a bare Hub dataset id is located at its page: on the Hub's
    #: own card (whose ids are Hub ids), not on a local card (whose may be
    #: any name).
    locate_ids: bool


def hub_card_dataset(text: str, card: CardDatasetSource) -> DatasetMetadata:
    """The dataset a model card's ``datasets`` entry *text* names: a Hub
    dataset page (:func:`hub_dataset_page`) by its id, located there; a Hub
    dataset id (:func:`is_hub_dataset_id`) by itself, located at its page
    when *card* locates ids; any other text (a plain name, a reserved owner,
    another URL) by itself, with no location."""
    text = text.strip()
    page_id = hub_dataset_page(text)
    if page_id is not None:
        derived = provenance_segment(card.from_page, "Method", HUB_DATASET_ID_METHOD)
        return DatasetMetadata(
            name=page_id,
            download_url=text,
            provenance={"name": derived, "download_url": card.stated},
        )
    if card.locate_ids and is_hub_dataset_id(text):
        return DatasetMetadata(
            name=text,
            download_url=HUB_DATASETS_PREFIX + text,
            provenance={"name": card.stated},
        )
    return DatasetMetadata(name=text, provenance={"name": card.stated})


def hub_card_datasets(
    texts: Iterable[str], card: CardDatasetSource, cap: Cap, where: str
) -> list[DatasetMetadata]:
    """Each dataset the card's ``datasets`` entries *texts* name
    (:func:`hub_card_dataset`) once, named by the first entry naming it and
    located by the first that locates it (a page and its id are one
    dataset), as
    :func:`~pitloom.core.dataset_names.distinct_dataset_names` keeps them
    (*cap*, *where*)."""
    first: dict[str, DatasetMetadata] = {}

    def named() -> Iterator[str]:
        for text in texts:
            meta = hub_card_dataset(text, card)
            kept = first.setdefault(dataset_key(meta.name), meta)
            if kept.download_url is None and meta.download_url is not None:
                kept.download_url = meta.download_url
                kept.provenance["download_url"] = meta.provenance["download_url"]
            yield meta.name

    return [
        first[dataset_key(name)] for name in distinct_dataset_names(named(), cap, where)
    ]
