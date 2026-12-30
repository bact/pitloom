# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One dataset referenced more than once: its references become one dataset
with all its roles.

Two references name one dataset when :func:`~pitloom.core.dataset_names.
dataset_key` gives the same key. The first reference's values win; a later
one only fills a field the first leaves unset, with that field's provenance.
A field both set to different values keeps the first and holds the other
(:attr:`~pitloom.core.dataset_metadata.DatasetMetadata.passed_over`), with one
warning per field and model (:class:`~pitloom.messages.datasets.DatasetModel`), a field
a reference's route already said
(:attr:`~pitloom.core.dataset_metadata.DatasetReference.said_conflicts`)
not again. A list or text field is unset when empty:
:class:`~pitloom.core.dataset_metadata.DatasetMetadata` does not tell an
empty list from an absent one.
"""

from __future__ import annotations

import copy
import dataclasses
import logging
from dataclasses import dataclass
from typing import Any

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import LICENSE_FIELD
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.dataset_metadata import (
    FOLLOWER_FIELDS,
    UNWRITTEN_DATASET_FIELDS,
    DatasetMetadata,
    DatasetReference,
    provenance_key,
)
from pitloom.core.dataset_names import dataset_key, log_one_dataset
from pitloom.core.dataset_passed_over import PassedOver
from pitloom.core.hub_dataset_id import hub_dataset_page
from pitloom.core.invocation import called_by_script
from pitloom.core.licence_claims import licence_claims
from pitloom.core.untrusted_text import canonical_json_of_read, escape_lone_surrogates
from pitloom.core.value_strength import Strength, strength_of
from pitloom.messages.datasets import DatasetModel, warn_dataset_conflict
from pitloom.messages.licences import say_dataset_family

log = logging.getLogger(__name__)

__all__ = [
    "MergedDataset",
    "dataset_model",
    "merge_dataset_into",
    "merge_dataset_references",
    "value_text",
    "values_differ",
]

#: Fields that identify the dataset or record where values came from; never
#: filled or compared field by field.
_NOT_MERGED = frozenset(
    {"name", "provenance", "passed_over", "source_outcome", *FOLLOWER_FIELDS.values()}
)


@dataclass
class MergedDataset:
    """One dataset and every type of relationship the model has to it."""

    #: The first reference's metadata, with the gaps the others fill.
    metadata: DatasetMetadata
    #: Each relationship type once, in the order the references listed them.
    relationship_types: list[str]
    #: Every spelling of the name that was merged, the first one first.
    names: list[str]


def _is_unset(value: Any) -> bool:
    """Whether a source stated nothing for *value*: ``None``, an empty text
    or list, or a placeholder (``noAssertion``, ``unknown``, ``N/A``), which is
    not a claim and so does not block a later reference that states the
    field."""
    if isinstance(value, str):
        return strength_of("dataset", value) in (None, Strength.PLACEHOLDER)
    return value is None or value == []


def _fill(target: DatasetMetadata, other: DatasetMetadata, field_name: str) -> None:
    """Copy *field_name* (with its follower and provenance) from *other*; a
    provenance *target* held for the value it replaces goes."""
    for name in (field_name, FOLLOWER_FIELDS.get(field_name)):
        if name is not None:
            setattr(target, name, copy.deepcopy(getattr(other, name)))
    key = provenance_key(field_name)
    if key in other.provenance:
        target.provenance[key] = other.provenance[key]
    else:
        target.provenance.pop(key, None)


def values_differ(field_name: str, mine: Any, theirs: Any) -> bool:
    """Whether two set values of *field_name* state different things; the
    download location of a Hub id is spelled as its id is, and two
    spellings of one Hub dataset page (``http``/``https``, a trailing
    ``/``: :func:`~pitloom.core.hub_dataset_id.hub_dataset_page`) are one;
    a licence is compared as an SPDX licence expression, as a project's is
    (:func:`~pitloom.extract._license_classify.same_licence`: ``mit`` is
    ``MIT``); every other field as written."""
    if field_name == "license":
        # Lazy: importing pitloom.extract imports this module (a GGUF
        # reader merges its datasets), so a top-level import is circular.
        # pylint: disable-next=import-outside-toplevel
        from pitloom.extract._license_classify import same_licence

        return not same_licence(str(mine), str(theirs))
    if field_name == "download_url":
        pages = [hub_dataset_page(str(url)) for url in (mine, theirs)]
        if None not in pages and len({dataset_key(str(p)) for p in pages}) == 1:
            return False
        return str(mine).casefold() != str(theirs).casefold()
    return bool(mine != theirs)


def value_text(value: Any) -> str:
    """*value* of a dataset's field, not unset, as a conflict record states
    it: a text as it is, any other (a list, a number) as JSON, each lone
    surrogate written as text: two values equal in the SBOM are one."""
    text = value if isinstance(value, str) else canonical_json_of_read(value)
    return escape_lone_surrogates(text)


def _pass_over(target: DatasetMetadata, other: DatasetMetadata, name: str) -> None:
    """Hold on *target* the value of the field *name* that *other* states, if
    the SBOM writes that field."""
    if name in UNWRITTEN_DATASET_FIELDS:
        return
    target.passed_over.add(
        PassedOver(
            name,
            value_text(getattr(other, name)),
            other.provenance.get(provenance_key(name), ""),
            other.further_licenses if name == LICENSE_FIELD else None,
        )
    )


def _drops_licences(target: DatasetMetadata, other: DatasetMetadata) -> bool:
    """Whether *other* lists a further licence *target*, whose are kept,
    does not."""
    kept, dropped = (
        set(m.further_licenses.texts) if m.further_licenses else set()
        for m in (target, other)
    )
    return not dropped <= kept


def _with_family(member: str, stated: str, family: str) -> str | None:
    """*member*, the entry of a licence, with the claim of *family*, the name
    another reference to the dataset gives its family, beside its own, unless
    it has that claim; *stated* is that reference's entry. An entry that is
    absent or empty is a library caller's, as the SBOM reads it. ``None``
    when one is and no caller's script can be told: no claim is made up."""
    if not (member.strip() and stated.strip()) and not called_by_script():
        return None
    own = licence_claims(member, LICENSE_FIELD)
    beside = dataclasses.replace(
        licence_claims(stated, LICENSE_FIELD)[0], field=LICENSE_FIELD, value=family
    )
    return ClaimEntry.of(own if beside in own else (*own, beside))


def _settle_family(
    target: DatasetMetadata,
    other: DatasetMetadata,
    model: DatasetModel,
    say_on: logging.Logger,
    *,
    said: bool,
) -> bool:
    """Whether one of the two licences names only a family (``BSD
    License``) the other is a licence of
    (:func:`~pitloom.extract._license_family.narrowing`). When so, *target*
    states the member, its provenance with the claim of the family's name
    after the member's (:func:`_with_family`), and one ``INFO:``
    (``license-ambiguous/family``) says it. Not when either
    reference lists further licences: the family is then one of several, and
    which one the other narrows is not known. Nor, once a conflict of the
    licence is *said*, when *target* names the family: "kept the first" stays
    true."""
    if target.further_licenses or other.further_licenses:
        return False
    # Lazy: the import is circular at the top level, as in values_differ.
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract._license_family import narrowing

    found = narrowing(target.license, other.license)
    if found is None or (said and found.family_first):
        return False
    family = target if found.family_first else other
    stated = family.provenance.get(LICENSE_FIELD, "")
    if found.family_first:
        _fill(target, other, "license")
    member = target.provenance.get(LICENSE_FIELD, "")
    entry = _with_family(member, stated, found.family)
    if entry is not None:
        target.provenance[LICENSE_FIELD] = entry
    say_dataset_family(say_on, model, target.name, found.family, found.member)
    return True


def merge_dataset_into(
    target: DatasetMetadata,
    other: DatasetMetadata,
    warned: set[str],
    model: DatasetModel,
    *,
    say_on: logging.Logger = log,
) -> None:
    """Fill the unset fields of *target* from *other*, a reference of
    *model* to the same dataset; warn once of each field (not in *warned*,
    which this updates) both set to different values: the first is kept,
    but for a licence that names only a family the other is a licence of
    (:func:`_settle_family`). *target* holds each value not kept, that of a
    field warned of before too, and those *other* holds; and the
    outcomes of the sources of both. Further licences only
    *other* lists are a difference of the licence: they are dropped.
    The warning is logged on *say_on* (a model reader passes its own
    logger, so a model scan relays it naming the model's stable path)."""
    for item in dataclasses.fields(DatasetMetadata):
        if item.name in _NOT_MERGED:
            continue
        mine, theirs = getattr(target, item.name), getattr(other, item.name)
        if _is_unset(theirs):
            continue
        if _is_unset(mine):
            _fill(target, other, item.name)
        elif item.name == "license" and _settle_family(
            target, other, model, say_on, said=item.name in warned
        ):
            continue
        elif values_differ(item.name, mine, theirs) or (
            item.name == "license" and _drops_licences(target, other)
        ):
            _pass_over(target, other, item.name)
            if item.name not in warned:
                warned.add(item.name)
                warn_dataset_conflict(say_on, model, target.name, item.name)
    target.passed_over.add_all(other.passed_over)
    target.source_outcome += [
        one for one in other.source_outcome if one not in target.source_outcome
    ]


def _said_conflicts(references: list[DatasetReference]) -> dict[str, set[str]]:
    """The fields already said to conflict for each dataset (by
    :func:`~pitloom.core.dataset_names.dataset_key`): the union of
    :attr:`~pitloom.core.dataset_metadata.DatasetReference.said_conflicts`
    over its references, whichever comes first."""
    said: dict[str, set[str]] = {}
    for reference in references:
        key = dataset_key(reference.metadata.name)
        said.setdefault(key, set()).update(reference.said_conflicts)
    return said


def merge_dataset_references(
    references: list[DatasetReference], *, model: DatasetModel
) -> list[MergedDataset]:
    """*references*, all of *model*, with those of one dataset merged, in
    order of first appearance; a conflict is said once per dataset and
    field, never for a field a reference's route already said. The inputs
    are not changed."""
    merged: dict[str, MergedDataset] = {}
    warned = _said_conflicts(references)
    for reference in references:
        key = dataset_key(reference.metadata.name)
        known = merged.get(key)
        if known is None:
            merged[key] = MergedDataset(
                copy.deepcopy(reference.metadata),
                [reference.relationship_type],
                [reference.metadata.name],
            )
            continue
        if reference.relationship_type not in known.relationship_types:
            known.relationship_types.append(reference.relationship_type)
        if reference.metadata.name not in known.names:
            log_one_dataset(known.names[0], reference.metadata.name)
            known.names.append(reference.metadata.name)
        merge_dataset_into(known.metadata, reference.metadata, warned[key], model)
    return list(merged.values())


def dataset_model(ai_model: AiModelMetadata) -> DatasetModel:
    """*ai_model* as a dataset conflict names it: by its file, as its other
    warnings name it
    (:attr:`~pitloom.core.ai_metadata.AiModelFormatInfo.shown_path`), else
    by the name it is shown under (not its URL, as other warnings do)."""
    file = ai_model.format_info.shown_path
    if file:
        return DatasetModel(file=file)
    return DatasetModel(name=ai_model.resolve_name()[0])
