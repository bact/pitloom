# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``conflict/1`` record of each field that several references of a model
to one dataset state differently: the first one's value stands by ``tie-break``
(the order they were met says nothing of which is right: owner, step 8 Q5),
each other one is ``passed-over``.

See also: :mod:`pitloom.core.dataset_merge` (what stands, and the warning),
:mod:`pitloom.assemble.spdx3._license_record` (the licence's, as written).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace
from typing import Final, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._conflict_written import record_to_write, with_rule
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3._license_elements import LicenceDoc, license_element
from pitloom.assemble.spdx3._license_package_claims import with_stated_licences
from pitloom.assemble.spdx3._license_record import add_licence_record
from pitloom.assemble.spdx3.provenance import build_conflict_record_annotation
from pitloom.core import claim as cm
from pitloom.core.annotation_id import annotation_id
from pitloom.core.dataset_merge import value_text
from pitloom.core.dataset_metadata import (
    DatasetMetadata,
    FurtherLicences,
    provenance_key,
)
from pitloom.core.dataset_passed_over import MAX_PASSED_OVER, PassedOver
from pitloom.core.field_conflict import (
    ConflictSide,
    claim_candidate,
    distinct_candidates,
    ruled_conflict,
)
from pitloom.core.invalid_claim import caller_entry, given_claims, is_no_entry
from pitloom.core.invocation import called_by_script, caller_claim
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._license_classify import same_licence
from pitloom.messages.files import Cap, warn_over_cap

__all__ = ["add_dataset_conflicts", "dataset_conflicts"]

log = logging.getLogger(__name__)

#: The cap on the values held for one dataset.
_VALUES_CAP = Cap(MAX_PASSED_OVER, "entry", "dataset-conflict", "DATASET")

#: The ``value_type`` of a value that is no text, by its type.
_VALUE_TYPES: Final[dict[type, str]] = {list: "list", int: "integer"}


class DatasetConflicts(NamedTuple):
    """The conflict *records* of a dataset, and its provenance *entries*."""

    records: tuple[cm.ConflictRecord, ...]
    entries: dict[str, str]


def _side(field: str, text: str, entry: str) -> ConflictSide | None:
    """The value *text* of *field* with its *entry*, that of the library caller
    when it has none; ``None`` when no caller can be told: no claim is made
    up."""
    if is_no_entry(entry):
        if not called_by_script():
            return None
        entry = caller_entry(caller_claim(field))
    return ConflictSide(text, entry)


def _of_value(
    value: object, field: str, entry: str, over: Sequence[PassedOver]
) -> cm.ConflictRecord | None:
    """The record of *field*, whose *value* that stands has *entry*, with the
    values passed *over*; ``None`` when none of them has a claim and differs."""
    kept = _side(field, value_text(value), entry)
    if kept is None:
        return None
    sides = [_side(field, one.text, one.entry) for one in over]
    dropped = [one for one in sides if one is not None and one.value != kept.value]
    if not dropped:
        return None
    record = ruled_conflict(field, cm.RULE_TIE_BREAK, kept, *dropped)
    value_type = _VALUE_TYPES.get(type(value))
    typed = tuple(replace(one, value_type=value_type) for one in record.candidates)
    return replace(record, candidates=typed)


def _licences(
    entry: str, licence: str, further: FurtherLicences | None
) -> Iterator[tuple[str, cm.Claim]]:
    """Each licence one reference states, with its claim; not the family's name
    that the entry of its member has beside it."""
    entries = with_stated_licences({cm.LICENSE_FIELD: entry}, licence, further)
    texts = (licence, *(further.texts if further else ()))
    for claim in given_claims(entries.get(cm.LICENSE_FIELD), cm.LICENSE_FIELD):
        if claim.value in texts:
            yield claim.value, claim


def _of_licence(
    meta: DatasetMetadata, over: Sequence[PassedOver]
) -> cm.ConflictRecord | None:
    """The record of the licence of *meta*, with those of *over* that it does
    not declare: one that stands is ``selected``, several are ``coexisting``."""
    field = cm.LICENSE_FIELD
    stands = list(
        _licences(
            meta.provenance.get(field, ""), str(meta.license), meta.further_licenses
        )
    )
    status: cm.CandidateStatus = cm.SELECTED if len(stands) == 1 else cm.COEXISTING
    kept = [claim_candidate(field, claim, text, status) for text, claim in stands]
    dropped = [
        claim_candidate(field, claim, text, cm.PASSED_OVER)
        for one in over
        for text, claim in _licences(one.entry, one.text, one.further)
        if not any(same_licence(text, held) for held, _ in stands)
    ]
    if not (kept and dropped):
        return None
    return cm.ConflictRecord(
        field=field,
        candidates=distinct_candidates((*kept, *dropped)),
        rules=((cm.LICENSE_DECLARED_SLOT, cm.RULE_TIE_BREAK),),
    )


def _counted(record: cm.ConflictRecord, more: int) -> cm.ConflictRecord:
    """*record*, whose first candidate, which stands, says in its note that
    *more* values were met; as it is with none."""
    if not more:
        return record
    first, *rest = record.candidates
    claim = replace(first.claim, note=f"{more} more value(s) of the field not listed")
    return replace(record, candidates=(replace(first, claim=claim), *rest))


def dataset_conflicts(
    meta: DatasetMetadata, entries: Mapping[str, str]
) -> DatasetConflicts:
    """*entries*, the provenance of *meta* the SBOM writes, each with the rule
    its value stands by, and the record of each field of *meta* that has a value
    passed over
    (:attr:`~pitloom.core.dataset_metadata.DatasetMetadata.passed_over`), in
    the order met; none of a field *entries* lacks, which the SBOM does not
    write. One record a field; one ``WARNING:`` when more
    values were met than are held."""
    found: list[cm.ConflictRecord] = []
    ruled = dict(entries)
    for name, over in meta.passed_over.by_field():
        key = provenance_key(name)
        if key in meta.provenance and key not in entries:
            continue
        if name == cm.LICENSE_FIELD:
            record = _of_licence(meta, over)
        else:
            value = getattr(meta, name)
            record = _of_value(value, key, entries.get(key, ""), over)
        if record is None:
            continue
        counted = _counted(record, meta.passed_over.more[name])
        written = record_to_write(counted, key, meta.name)
        if written is not None:
            found.append(written)
            if key in ruled:
                ruled[key] = with_rule(ruled[key], written)
    if meta.passed_over.more:
        outcome = f"the first {MAX_PASSED_OVER} other values kept in conflict records"
        warn_over_cap(log, _VALUES_CAP, meta.name, outcome)
    return DatasetConflicts(tuple(found), ruled)


def add_dataset_conflicts(
    records: Sequence[cm.ConflictRecord],
    package: spdx3.dataset_DatasetPackage,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
    *,
    escapes: StatementEscapes | None = None,
) -> None:
    """Add to *exporter* the Annotation of each of *records* on the dataset
    *package*, once its licences are declared. *doc* is the creation info,
    document name and uuid; *escapes* notes display-escaped text."""
    creation_info, doc_name, doc_uuid = doc
    subject = require_spdx_id(package)
    for record in records:
        if record.field == cm.LICENSE_FIELD:
            texts = [str(one.claim.value) for one in record.candidates if one.slot]
            made = {text: license_element(text, doc, exporter) for text in texts}
            refs = {text: one.spdx_id for text, one in made.items() if one is not None}
            named = (subject, str(package.name))
            add_licence_record(record, refs, named, doc, exporter, escapes=escapes)
            continue
        exporter.add_annotation(
            build_conflict_record_annotation(
                subject,
                record,
                creation_info,
                annotation_id(cm.CONFLICT_KIND, doc_name, doc_uuid),
                escapes=escapes,
            )
        )
