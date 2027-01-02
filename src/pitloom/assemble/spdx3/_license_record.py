# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Write the conflict record of a package's licence, a ``conflict/1``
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

from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3.provenance import (
    build_conflict_record_annotation,
)
from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_record
from pitloom.core.annotation_id import annotation_id
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim.conflict import parse_conflict_statement
from pitloom.core.field_conflict import broken_rules
from pitloom.core.internal_error import reraise_internal
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_value_names import licence_key
from pitloom.messages import emit
from pitloom.messages.licences import LICENSE_RECORD_INVALID

__all__ = ["add_licence_record", "licence_statement", "without_conclusion"]

log = logging.getLogger(__name__)


def _with_refs(record: cm.ConflictRecord, refs: Mapping[str, str]) -> cm.ConflictRecord:
    """*record* with the element of each candidate that stands, by *refs*:
    the licence as declared or concluded, to the element's id. A licence is
    one element, whatever the slot."""
    ids = {licence_key(value): ref for value, ref in refs.items()}
    candidates = tuple(
        replace(one, ref=ids.get(licence_key(one.claim.value or "")))
        if one.slot
        else one
        for one in record.candidates
    )
    return replace(record, candidates=candidates)


# pylint: disable-next=too-many-arguments
def add_licence_record(
    record: cm.ConflictRecord | None,
    refs: Mapping[str, str],
    package: tuple[str, str],
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    *,
    escapes: StatementEscapes | None = None,
) -> None:
    """Add to *exporter* the Annotation of *record* on *package*, its id and
    its name; nothing for ``None``. *refs* is the element id of each licence of
    the package, by its value as given. *doc* is the creation info, document name and
    uuid. A record that breaks a rule (a library caller's claim on the licence
    it gives) is left out, with one ``WARNING:``; a bad entry of a claim's
    ``agrees`` alone (:func:`~pitloom.core.agrees_left_out.kept_record`). A
    credential in it is masked in the record, and in no licence for it.
    Display-escaped text is noted in *escapes*."""
    if record is None:
        return
    record = kept_record(record)
    creation_info, doc_name, doc_uuid = doc
    if problems := broken_rules(record):
        emit(
            log,
            LICENSE_RECORD_INVALID,
            logging.WARNING,
            package=package[1],
            broken_rules=problems,
        )
        return
    spdx_id = annotation_id(cm.CONFLICT_KIND, doc_name, doc_uuid)
    exporter.add_annotation(
        build_conflict_record_annotation(
            package[0],
            _with_refs(record, refs),
            creation_info,
            spdx_id,
            escapes=escapes,
        )
    )
    exporter.own_masked.add(spdx_id)


def licence_statement(text: object) -> dict[str, Any] | None:
    """*text*, the statement of an Annotation, as the ``conflict/1`` statement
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
    candidate that says Pitloom concluded one of *values*, its rule and each
    grade of it: ``""`` when fewer than two candidates are left, so that nothing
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
    moved = {old: new for new, old in enumerate(kept)}
    grades = [
        {**one, "pair": [moved[place] for place in one["pair"]]}
        for one in said.pop("grade", ())
        if moved.keys() >= set(one["pair"])
    ]
    if grades:
        said["grade"] = grades
    rules = {name: rule for name, rule in said.pop("rule", {}).items() if name != slot}
    return canonical_json({**said, "rule": rules} if rules else said)
