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
from collections.abc import Container, Iterator, Mapping, Sequence
from dataclasses import replace
from typing import Final, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._conflict_written import record_to_write, with_rule
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3._license_elements import LicenceDoc, license_element
from pitloom.assemble.spdx3._license_package_claims import (
    licence_claim_value,
    with_stated_licences,
)
from pitloom.assemble.spdx3._license_record import add_licence_record
from pitloom.assemble.spdx3.provenance import build_conflict_record_annotation
from pitloom.core import claim as cm
from pitloom.core.annotation_id import annotation_id
from pitloom.core.claim_entry import claims_entry
from pitloom.core.dataset_merge import value_text, values_differ
from pitloom.core.dataset_metadata import (
    DatasetMetadata,
    provenance_key,
)
from pitloom.core.dataset_passed_over import PassedOver
from pitloom.core.evidence import BYTE_SIZE_FIELD
from pitloom.core.field_conflict import (
    ConflictSide,
    claim_candidate,
    distinct_candidates,
    ruled_conflict,
)
from pitloom.core.invalid_claim import caller_entry, given_claims, is_no_entry
from pitloom.core.invocation import called_by_script, caller_claim
from pitloom.core.licence_claims import licence_claims
from pitloom.core.passed_over_room import with_count
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._license_classify import licence_identity
from pitloom.extract.dataset.values import is_stated_count
from pitloom.messages.files import warn_over_cap

__all__ = ["add_dataset_conflicts", "dataset_conflicts"]

log = logging.getLogger(__name__)

#: The ``value_type`` of a value that is no text, by its type.
_VALUE_TYPES: Final[dict[type, str]] = {list: "list", int: "integer"}


class DatasetConflicts(NamedTuple):
    """The conflict *records* of a dataset, its provenance *entries*, and the
    *licences* it declares, by the value of each in a claim."""

    records: tuple[cm.ConflictRecord, ...]
    entries: dict[str, str]
    licences: dict[str | None, str]


def _side(field: str, text: str, entry: str) -> ConflictSide | None:
    """The value *text* of *field* with its *entry*, that of the library caller
    when it has none; ``None`` when no caller can be told: no claim is made
    up."""
    if is_no_entry(entry):
        if not called_by_script():
            return None
        entry = caller_entry(caller_claim(field))
    return ConflictSide(text, entry)


def _stated_over(
    value: object, name: str, over: Sequence[PassedOver]
) -> list[PassedOver]:
    """Those of *over*, values of the field *name*, that state another than
    *value*, which stands: not a size the SBOM cannot hold, nor another
    spelling of a URL."""
    if name == BYTE_SIZE_FIELD:
        over = [one for one in over if one.text.isdecimal()]
    elif name == "download_url":
        over = [one for one in over if values_differ(name, value, one.text)]
    return [one for one in over if one.text != value_text(value)]


def _of_value(
    value: object, name: str, entry: str, over: Sequence[PassedOver]
) -> cm.ConflictRecord | None:
    """The record of the field *name*, whose *value* that stands has *entry*,
    with the values passed *over*; ``None`` when none of them has a claim and
    differs."""
    field = provenance_key(name)
    kept = _side(field, value_text(value), entry)
    sides = [_side(field, o.text, o.entry) for o in _stated_over(value, name, over)]
    dropped = [one for one in sides if one is not None]
    if kept is None or not dropped:
        return None
    record = ruled_conflict(field, cm.RULE_TIE_BREAK, kept, *dropped)
    value_type = _VALUE_TYPES.get(type(value))
    typed = tuple(replace(one, value_type=value_type) for one in record.candidates)
    return replace(record, candidates=typed)


def _licence_texts(meta: DatasetMetadata) -> dict[str | None, str]:
    """Each licence *meta* states, by its value in a claim."""
    if not meta.license:
        return {}
    further = meta.further_licenses.texts if meta.further_licenses else ()
    return {licence_claim_value(text): text for text in (meta.license, *further)}


def _own_claims(one: PassedOver, values: Container[str | None]) -> str:
    """The entry of the licences *one* states, whose claims have *values*,
    with the claims of those only: one that names another licence (the
    family's, that of one with no room, a caller's mistake) is left out."""
    if is_no_entry(one.entry):
        return one.entry
    names = {licence_identity(text) for text in one.texts}
    own = [
        claim
        for claim in licence_claims(one.entry, cm.LICENSE_FIELD)
        if claim.value is None
        or claim.value in values
        or licence_identity(claim.value) in names
    ]
    return claims_entry(held=tuple(own)) if own else ""


def _licences_over(one: PassedOver) -> Iterator[cm.Claim]:
    """The claim of each licence *one* states."""
    values = {licence_claim_value(text) for text in one.texts}
    given = {cm.LICENSE_FIELD: _own_claims(one, values)}
    entries = with_stated_licences(given, one.text, one.further)
    for claim in given_claims(entries.get(cm.LICENSE_FIELD), cm.LICENSE_FIELD):
        if claim.value in values:
            yield claim


def _of_licence(
    entry: str | None, texts: Container[str | None], over: Sequence[PassedOver]
) -> cm.ConflictRecord | None:
    """The record of the licence of a dataset, whose *entry* the SBOM writes
    and which declares *texts*, with those of *over* that it does not declare:
    one that stands is ``selected``, several are ``coexisting``."""
    field = cm.LICENSE_FIELD
    claims = given_claims(entry, field) if entry else ()
    stands = {str(one.value): one for one in claims if one.value in texts}
    status: cm.CandidateStatus = cm.SELECTED if len(stands) == 1 else cm.COEXISTING
    kept = [claim_candidate(field, one, text, status) for text, one in stands.items()]
    declared = {licence_identity(text) for text in stands}
    dropped = [
        claim_candidate(field, claim, str(claim.value), cm.PASSED_OVER)
        for one in over
        for claim in _licences_over(one)
        if licence_identity(str(claim.value)) not in declared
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
    first, *rest = record.candidates
    claim = with_count(first.claim, more, "the field")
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
    licences = _licence_texts(meta)
    for name, over in meta.passed_over.by_field():
        key = provenance_key(name)
        value = getattr(meta, name)
        if key in meta.provenance and key not in entries:
            continue
        if name == BYTE_SIZE_FIELD and not is_stated_count(value):
            continue
        if name == cm.LICENSE_FIELD:
            record = _of_licence(entries.get(key), licences, over)
        else:
            record = _of_value(value, name, entries.get(key, ""), over)
        if record is None:
            continue
        counted = _counted(record, meta.passed_over.more[name])
        written = record_to_write(counted, key, meta.name)
        if written is not None:
            found.append(written)
            if key in ruled:
                ruled[key] = with_rule(ruled[key], written)
    room = meta.passed_over.room
    if room.reached is not None:
        cap = replace(room.reached, subject="DATASET")
        warn_over_cap(log, cap, meta.name, room.outcome)
    return DatasetConflicts(tuple(found), ruled, licences)


def add_dataset_conflicts(
    conflicts: DatasetConflicts,
    package: spdx3.dataset_DatasetPackage,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
    *,
    escapes: StatementEscapes | None = None,
) -> None:
    """Add to *exporter* the Annotation of each record of *conflicts* on the
    dataset *package*, once its licences are declared. *doc* is the creation info,
    document name and uuid; *escapes* notes display-escaped text."""
    creation_info, doc_name, doc_uuid = doc
    subject = require_spdx_id(package)
    for record in conflicts.records:
        if record.field == cm.LICENSE_FIELD:
            refs = {
                str(value): made.spdx_id
                for value, text in conflicts.licences.items()
                if (made := license_element(text, doc, exporter)) is not None
            }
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
