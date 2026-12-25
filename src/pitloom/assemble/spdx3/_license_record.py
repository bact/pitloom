# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Write the conflict record of a package's licence, a ``conflict/2``
Annotation, the one step for the main package and for a dependency
(:func:`add_licence_record`), and take Pitloom's conclusion out of one once a
merged fragment's stands instead (:func:`without_conclusion`).

The candidates that stand in a slot name the licence elements the package's
relationship of that slot goes to, and no other.

See also: :mod:`pitloom.extract._license_root_record` (the record),
:mod:`pitloom.assemble.spdx3._license_conclusion` (the relationships) and
:mod:`pitloom.assemble.spdx3._fragments_concluded` (a merge).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Collection, Mapping
from dataclasses import replace
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.provenance import (
    CONFLICT_ID_PREFIX,
    build_conflict_record_annotation,
)
from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_record
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim.conflict import parse_conflict_statement
from pitloom.core.field_conflict import broken_rules
from pitloom.core.internal_error import reraise_internal
from pitloom.core.models import generate_spdx_id
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._license_root_sides import licence_key
from pitloom.messages import emit
from pitloom.messages.licences import LICENSE_RECORD_INVALID

__all__ = ["add_licence_record", "licence_statement", "without_conclusion"]

log = logging.getLogger(__name__)


def _with_refs(
    record: cm.ConflictRecord, refs: Mapping[tuple[str, str], str]
) -> cm.ConflictRecord:
    """*record* with the element of each candidate that stands, by *refs*:
    the slot and the licence as declared or concluded, to the element's id."""
    ids = {(slot, licence_key(value)): ref for (slot, value), ref in refs.items()}
    found = (
        (one, (one.slot or "", licence_key(one.claim.value or "")))
        for one in record.candidates
    )
    candidates = tuple(replace(one, ref=ids.get(key)) for one, key in found)
    return replace(record, candidates=candidates)


def add_licence_record(
    record: cm.ConflictRecord | None,
    refs: Mapping[tuple[str, str], str],
    package: spdx3.software_Package,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
) -> None:
    """Add to *exporter* the Annotation of *record* on *package*; nothing for
    ``None``. *refs* is the element id of each licence of the package, by its
    slot and its value as given. *doc* is the creation info, document name and
    uuid. A record that breaks a rule (a library caller's claim on the licence
    it gives) is left out, with one ``WARNING:``; a bad entry of a claim's
    ``agrees`` alone (:func:`~pitloom.core.agrees_left_out.kept_record`). A
    credential in it is masked in the record, and in no licence for it."""
    if record is None:
        return
    record = kept_record(record)
    creation_info, doc_name, doc_uuid = doc
    if problems := broken_rules(record):
        emit(
            log,
            LICENSE_RECORD_INVALID,
            logging.WARNING,
            package=str(package.name),
            broken_rules=problems,
        )
        return
    spdx_id = generate_spdx_id(CONFLICT_ID_PREFIX, doc_name=doc_name, doc_uuid=doc_uuid)
    exporter.add_annotation(
        build_conflict_record_annotation(
            require_spdx_id(package),
            _with_refs(record, refs),
            creation_info,
            spdx_id,
        )
    )
    exporter.own_masked.add(spdx_id)


def licence_statement(text: object) -> dict[str, Any] | None:
    """*text*, the statement of an Annotation, as the ``conflict/2`` statement
    of a licence that breaks no rule; ``None`` for any other text."""
    try:
        found = json.loads(str(text))
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    record = parse_conflict_statement(found).usable_record
    if record is None or record.field != cm.LICENSE_FIELD:
        return None
    return dict(found)


def without_conclusion(text: object, values: Collection[str]) -> str | None:
    """The statement *text* of a conflict record of a licence without the
    candidate that says Pitloom concluded one of *values*, and without its
    rule: ``""`` when fewer than two candidates are left, so that nothing
    differs; ``None`` when *text* is no such record, or says no such thing."""
    said = licence_statement(text)
    if said is None:
        return None
    slot = cm.LICENSE_CONCLUDED_SLOT
    kept = [
        place
        for place, one in enumerate(said["candidate"])
        if one.get("slot") != slot
        or one.get("asserter") != cm.SBOM_TOOL
        or one["value"] not in values
    ]
    if len(kept) == len(said["candidate"]):
        return None
    if len(kept) < 2:
        return ""
    said["candidate"] = [said["candidate"][place] for place in kept]
    if "grade" in said:
        moved = {old: new for new, old in enumerate(kept)}
        said["grade"] = [
            {**one, "pair": [moved[place] for place in one["pair"]]}
            for one in said["grade"]
        ]
    rules = {name: rule for name, rule in said.pop("rule", {}).items() if name != slot}
    return canonical_json({**said, "rule": rules} if rules else said)
