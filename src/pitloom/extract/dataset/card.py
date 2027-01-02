# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local dataset card: the YAML frontmatter of a dataset directory's
``README.md`` (the Hugging Face dataset-card convention).

Read: ``license`` (with ``license_name`` and ``license_link`` for
``other``), ``pretty_name``, ``version`` and ``tags``; nothing is inferred
from the card's prose.

See also: :mod:`pitloom.enrich.readme` (the frontmatter reader, shared with
model cards) and :mod:`pitloom.extract.dataset.licence` (the licence rules).
"""

from __future__ import annotations

import logging
from pathlib import Path, PurePosixPath
from typing import Any

from pitloom.core.dataset_metadata import DatasetMetadata
from pitloom.core.path_below import nfc
from pitloom.core.source_path import single_file_source
from pitloom.core.untrusted_text import escape_lone_surrogates_in
from pitloom.extract.dataset._claims import dataset_claim, record_dataset_claim
from pitloom.extract.dataset.licence import (
    LICENSE_FIELD,
    LICENSE_LINK_FIELD,
    LICENSE_NAME_FIELD,
    LOCAL_CARD,
    apply_dataset_licence,
    dataset_licence,
)
from pitloom.extract.dataset.values import stated_text, stated_texts, stated_version
from pitloom.messages.text import warn_lone_surrogates

log = logging.getLogger(__name__)

__all__ = ["card_tags", "read_dataset_card"]

_TEXT_KEYS = (LICENSE_FIELD, LICENSE_NAME_FIELD, LICENSE_LINK_FIELD, "pretty_name")


def card_tags(value: Any, source: str) -> list[str]:
    """A card's ``tags``: its texts, stripped and once each, in order (a
    single string is one tag); items of no text are left out, with one
    ``WARNING:`` naming *source*
    (:func:`~pitloom.extract.dataset.values.stated_texts`)."""
    return list(dict.fromkeys(stated_texts(value, source, "tags", split=False)))


def read_dataset_card(
    directory: Path, *, label: str | None = None
) -> DatasetMetadata | None:
    """The metadata the dataset card in *directory* states, or ``None``
    when it has no card or no frontmatter. Named by its ``pretty_name``,
    else by *directory*'s name; each field read is recorded in
    ``provenance``, but the tags: no SBOM property holds a dataset's
    keywords. *label*
    is used as given; without one it is *directory*'s POSIX path from the
    current directory, else (outside it) its name alone
    (:func:`~pitloom.core.source_path.single_file_source`): never an
    absolute or OS-native path."""
    # Here: that package imports this module.
    # pylint: disable-next=import-outside-toplevel,cyclic-import
    from pitloom.enrich import readme

    card = readme.find_card_file(directory, readme.DATASET_CARD)
    frontmatter = (
        None
        if card is None
        else readme.read_card_frontmatter(card, readme.DATASET_CARD)
    )
    if card is None or frontmatter is None:
        return None
    base = single_file_source(directory) if label is None else label
    source = (PurePosixPath(base) / card.name).as_posix()
    read = {key: frontmatter.get(key) for key in (*_TEXT_KEYS, "version")}
    tags = card_tags(frontmatter.get("tags"), source)

    provenance: dict[str, str] = {}
    pretty_name = stated_text(read["pretty_name"], source, "pretty_name")
    if pretty_name:
        record_dataset_claim(provenance, "name", source, ("pretty_name",))
    licence = dataset_licence(
        read[LICENSE_FIELD],
        where=source,
        name=read[LICENSE_NAME_FIELD],
        link=read[LICENSE_LINK_FIELD],
        lister=LOCAL_CARD,
    )
    version = stated_version(read["version"], source, numbers=False)
    if version:
        record_dataset_claim(provenance, "version", source, ("version",))
    meta = DatasetMetadata(
        name=pretty_name or nfc(directory.name),  # a disk name: NFC
        version=version,
        keywords=tags,
        provenance=provenance,
    )
    apply_dataset_licence(
        meta,
        licence,
        lambda fields: dataset_claim(LICENSE_FIELD, source, [(f,) for f in fields]),
    )
    # Only what was read is walked, never the rest of the frontmatter.
    if escape_lone_surrogates_in(meta)[1]:
        warn_lone_surrogates(log, file=source)
    return meta
