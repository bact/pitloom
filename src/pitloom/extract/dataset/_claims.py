# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of a dataset description file (a Croissant file, a
dataset card's front matter), written in the claim form.

A value read as it is written is the file's own statement (``originator``,
``declared``); a text split at its commas is ``parsed`` by ``list-split``;
a word of SPDX looked up from the file's own is Pitloom's (``sbom-tool``,
``derived``, ``code-lookup``), resting on what the file states
(``declared``). The location is a JSON Pointer of the keys as the file
spells them. A licence's entry keeps today's form
(:mod:`pitloom.extract.dataset.licence`).

See also: :mod:`pitloom.extract.ai_model._content_claims` (the same for a
model file).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable

from pitloom.core import claim as cm
from pitloom.core.field_origin import json_pointer, located, split_claim, stated_claim
from pitloom.core.legacy_entry import claims_entry

__all__ = ["ValuePath", "dataset_claim", "record_dataset_claim", "record_dataset_word"]

#: The keys and list places from the top of the document to a value.
ValuePath = tuple["str | int", ...]


def _source(label: str, paths: Iterable[ValuePath]) -> cm.SourceRef:
    """The description file *label*, and where in it a value was read."""
    location = located(f"#{json_pointer(*path)}" for path in paths)
    return cm.SourceRef(label=label, kind=cm.KIND_CARD, location=location)


def dataset_claim(field: str, label: str, paths: Iterable[ValuePath]) -> cm.Claim:
    """The claim that the file *label* states *field* at *paths*, the several
    of one value."""
    return stated_claim(field, _source(label, paths))


def record_dataset_claim(
    provenance: dict[str, str],
    field: str,
    label: str,
    path: ValuePath,
    *,
    split: bool = False,
) -> None:
    """Record in *provenance* that the file *label* states *field* at
    *path*; *split*: as one text, split into several values.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claims_entry`.
    """
    claim = dataset_claim(field, label, [path])
    if split:
        claim = dataclasses.replace(
            split_claim(claim), change=cm.ChangeSteps(kinds=(cm.CHANGE_SPLIT,))
        )
    provenance[field] = claims_entry(claim)


def record_dataset_word(
    provenance: dict[str, str], field: str, label: str, paths: Iterable[ValuePath]
) -> None:
    """Record in *provenance* that *field* is the SPDX word, or words, for
    what the file *label* states at *paths* (at least one).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claims_entry`.
    """
    provenance[field] = claims_entry(
        cm.Claim(
            field=field,
            source=_source(label, paths),
            asserter=cm.SBOM_TOOL,
            method=cm.DERIVED,
            technique=cm.TECHNIQUE_CODE_LOOKUP,
            basis=cm.DECLARED,
        )
    )
