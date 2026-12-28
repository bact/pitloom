# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The URLs a library caller states of a model's datasets, checked before
another source's dataset is merged onto them.

See also: :mod:`pitloom.extract.dataset.values` (what is a URL).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Sequence

from pitloom.core.dataset_metadata import DatasetReference, provenance_key
from pitloom.core.dataset_names import dataset_key
from pitloom.extract.dataset.values import url_of
from pitloom.messages.datasets import warn_dataset_field

__all__ = ["with_usable_urls"]

log = logging.getLogger(__name__)

#: The URL fields of a :class:`~pitloom.core.dataset_metadata.DatasetMetadata`.
_URL_FIELDS = ("download_url", "croissant_url")


def with_usable_urls(datasets: Sequence[DatasetReference]) -> list[DatasetReference]:
    """*datasets*, each URL field that states no URI
    (:func:`~pitloom.extract.dataset.values.url_of`) unset in a copy, its
    provenance with it, so another reference to the dataset may still state
    one; one ``WARNING:`` (``dataset-field-invalid``) per dataset and field. A
    model reader hands over checked URLs: this is for a library caller's."""
    kept: list[DatasetReference] = []
    said: set[tuple[str, str]] = set()
    for dataset in datasets:
        meta = dataset.metadata
        for field in _URL_FIELDS:
            stated = getattr(meta, field)
            url, problem = url_of(stated, any_uri=True)
            if url == stated:
                continue
            provenance = dict(meta.provenance)
            if url is None:
                provenance.pop(provenance_key(field), None)
            meta = dataclasses.replace(meta, provenance=provenance)
            setattr(meta, field, url)
            at = (dataset_key(meta.name), field)
            if problem is not None and at not in said:
                said.add(at)
                warn_dataset_field(log, problem, meta.name, field, stated)
        same = meta is dataset.metadata
        kept.append(dataset if same else dataclasses.replace(dataset, metadata=meta))
    return kept
