# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of a model's licence that a merge leaves with none
concluded.

Where Pitloom's conclusion for a model goes and no licence is concluded in its
place (:mod:`pitloom.assemble.spdx3._fragments_concluded`), the licences the
merged document declares for it are recorded as one run that read them all
records them. Their claims are those of the model's provenance. A record of
Pitloom's that a document of the merge brought stays where it names every one
of them, else the new one replaces it, as in a later merge that declares
another. Nothing changes where they agree, where one of them has no claim (a
record names the source of each), or where the new record would lose a licence
the old one names.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the caller).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import replace
from itertools import count
from typing import Any, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_concluded import (
    PitloomConclusions,
    concluded_value,
)
from pitloom.assemble.spdx3._fragments_conflicts import write_record
from pitloom.assemble.spdx3._fragments_model_licences import element_licences
from pitloom.assemble.spdx3._fragments_model_names import remove_annotations
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._fragments_rewrite import rewrite_references
from pitloom.assemble.spdx3._license_record import licence_statement
from pitloom.assemble.spdx3._provenance_comment import claim_comment_parts
from pitloom.assemble.spdx3.provenance import (
    ENRICHMENT_SCHEMA_URL,
    annotation_fields_statement,
)
from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_record
from pitloom.core.field_conflict import broken_rules
from pitloom.core.internal_error import reraise_internal
from pitloom.core.untrusted_text import unescape_display_controls
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_root import DECLARED_KEY
from pitloom.extract._license_root_sides import standing_key
from pitloom.extract._model_licence_conflict import (
    declared_licences_record,
    names_no_licence_value,
)
from pitloom.messages import emit
from pitloom.messages.licences import LICENSE_RECORD_INVALID

__all__ = ["record_dropped_licences"]

log = logging.getLogger(__name__)

#: A licence, as :func:`~pitloom.extract._license_root_sides.standing_key`
#: has it.
_Key = tuple[str, str]


def _key(value: str) -> _Key | None:
    """The licence *value* is; ``None`` where it names none (``NOASSERTION``, a
    placeholder). A claim may have an invisible character as its escape."""
    text = unescape_display_controls(value)
    return None if names_no_licence_value(text) else standing_key(text)


def _enriched(note: spdx3.Annotation) -> list[cm.ParsedClaim]:
    """The claims of a declared licence of *note*, when it is the statement of
    an enrichment run."""
    try:
        statement = json.loads(note.statement or "")
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return []
    if not isinstance(statement, dict):
        return []
    if statement.get("schema") != ENRICHMENT_SCHEMA_URL:
        return []
    fields = statement.get("field")
    held = fields.get(DECLARED_KEY) if isinstance(fields, dict) else None
    return [
        cm.parse_claim_record(one, field=DECLARED_KEY)
        for one in (held if isinstance(held, list) else [held])
        if isinstance(one, dict)
    ]


def _as_declared(claim: cm.Claim, text: str) -> cm.Claim:
    """*claim* with the licence as the element has it, *text*, where its source
    wrote it in another form."""
    value = unescape_display_controls(str(claim.value))
    if value == text or claim.change or value.casefold() != text.casefold():
        return claim
    return replace(claim, value=text, change=cm.ChangeSteps(kinds=(cm.CHANGE_FORM,)))


def _claims_of(
    model: spdx3.ai_AIPackage, notes: Sequence[spdx3.Annotation]
) -> Iterator[cm.Claim]:
    """The claims of a declared licence that the provenance of *model* states,
    in its *notes* (of ``fields`` or of an enrichment run) or in its comment."""
    found: list[cm.ParsedClaim] = []
    for note in notes:
        fields = annotation_fields_statement(note)
        found += fields.claims(DECLARED_KEY) if fields else _enriched(note)
    for line in str(model.comment or "").split("\n"):
        for part in claim_comment_parts(line) or ():
            name, _, text = part.partition(": ")
            if name == DECLARED_KEY:
                found.append(cm.parse_claim_string(text, field=name))
    return (p.claim for p in found if p.claim.value and concluded_value(p) is None)


def _elements_of(
    targets: Sequence[str], exporter: Spdx3JsonExporter
) -> tuple[dict[_Key, str], dict[_Key, str]]:
    """The element of each licence that *targets*, those declared for a model,
    state, and its text; the first of each where several state one."""
    refs: dict[_Key, str] = {}
    texts: dict[_Key, str] = {}
    for target in targets:
        for text in element_licences(exporter.object_set.obj_by_id, target):
            if (key := _key(text)) is not None:
                refs[key] = min(target, refs.get(key, target))
                texts[key] = min(text, texts.get(key, text))
    return refs, texts


def _declared_of(
    model: spdx3.ai_AIPackage,
    notes: Sequence[spdx3.Annotation],
    texts: Mapping[_Key, str],
) -> list[tuple[str, cm.Claim]]:
    """Each licence of *texts*, declared for *model*, with each claim of it, in
    an order no merge changes; none when one has no claim."""
    claims: dict[_Key, dict[str, tuple[str, cm.Claim]]] = {key: {} for key in texts}
    for claim in _claims_of(model, notes):
        key = _key(str(claim.value))
        if key is not None and key in claims:
            written = str(claim.value)
            claim = _as_declared(claim, texts[key])
            claims[key][cm.claim_string(claim)] = written, claim
    if not all(claims.values()):
        return []  # a record needs the source of each
    return [pair for key in sorted(claims) for _, pair in sorted(claims[key].items())]


def _named(statement: Mapping[str, Any]) -> set[_Key]:
    """The licences the candidates of the record *statement* name."""
    return {
        key
        for one in statement["candidate"]
        if (key := _key(str(one["value"]))) is not None
    }


def _record_of(
    model: spdx3.ai_AIPackage,
    declared: Sequence[tuple[str, cm.Claim]],
    refs: Mapping[_Key, str],
) -> cm.ConflictRecord | None:
    """The record of the *declared* licences of *model*, each candidate with its
    element of *refs*; ``None`` for none, or for one that breaks a rule."""
    record = declared_licences_record(declared)
    if record is None:
        return None
    record = kept_record(record)
    if problems := broken_rules(record):
        emit(
            log,
            LICENSE_RECORD_INVALID,
            logging.WARNING,
            package=str(model.name),
            broken_rules=problems,
        )
        return None
    candidates = []
    for one in record.candidates:
        key = _key(str(one.claim.value))
        candidates.append(replace(one, ref=None if key is None else refs.get(key)))
    return replace(record, candidates=tuple(candidates))


def _by_subject(
    objects: Iterable[spdx3.SHACLObject],
) -> tuple[dict[str, list[spdx3.Annotation]], dict[str, list[str]], set[str]]:
    """The Annotations of *objects* by subject, the declared licences by model
    id, and the ids that have a concluded one."""
    notes: dict[str, list[spdx3.Annotation]] = {}
    declared: dict[str, list[str]] = {}
    concluded: set[str] = set()
    for one in objects:
        if isinstance(one, spdx3.Annotation):
            notes.setdefault(str(_endpoint_id(one.subject)), []).append(one)
        elif not isinstance(one, spdx3.Relationship):
            continue
        elif one.relationshipType == spdx3.RelationshipType.hasDeclaredLicense:
            found = declared.setdefault(str(_endpoint_id(one.from_)), [])
            found += [str(_endpoint_id(to)) for to in one.to]
        elif one.relationshipType == spdx3.RelationshipType.hasConcludedLicense:
            concluded.add(str(_endpoint_id(one.from_)))
    return notes, declared, concluded


class _Change(NamedTuple):
    """The records of a model that go, and what takes their place: a record to
    write, or the id of one that is there."""

    gone: list[spdx3.Annotation]
    stays: cm.ConflictRecord | str


def _change(
    model: spdx3.ai_AIPackage,
    own: Sequence[spdx3.Annotation],
    targets: Sequence[str],
    exporter: Spdx3JsonExporter,
    conclusions: PitloomConclusions,
) -> _Change | None:
    """What changes in the records of Pitloom's in *own*, for *model*, declared
    the licences *targets* and concluded none; ``None``: nothing."""
    records = {
        note: _named(said)
        for note in own
        if conclusions.records.is_ours(note)
        and (said := licence_statement(note.statement)) is not None
    }
    if not records and model.spdxId not in conclusions.left_with_none:
        return None
    refs, texts = _elements_of(targets, exporter)
    every = set(texts)
    whole = sorted(
        (str(note.spdxId) for note, named in records.items() if every <= named)
    )
    if whole:  # those that name less of them say nothing more
        less = [note for note, named in records.items() if named < every]
        return _Change(less, whole[0]) if less else None
    if not set().union(*records.values()) <= every:
        return None  # the new record would lose one
    record = _record_of(model, _declared_of(model, own, texts), refs)
    return None if record is None else _Change(list(records), record)


def record_dropped_licences(
    exporter: Spdx3JsonExporter,
    document: spdx3.SpdxDocument,
    conclusions: PitloomConclusions,
    roots: list[str],
) -> tuple[list[str], dict[str, str]]:
    """Give each model with no concluded licence, that *conclusions* left so or
    that has a record of Pitloom's, a record in *document* of all the licences
    declared for it, where they differ. Return *roots*, the id of a record that
    another replaced as that one's, and each such id with the other's."""
    replaced: dict[str, str] = {}
    if not isinstance(document.creationInfo, spdx3.CreationInfo):
        return roots, replaced
    notes, targets, concluded = _by_subject(exporter.object_set.objects)
    numbers = count(1)
    gone: set[spdx3.Annotation] = set()
    for spdx_id in sorted(targets.keys() - concluded):
        model = exporter.object_set.obj_by_id.get(spdx_id)
        if not isinstance(model, spdx3.ai_AIPackage):
            continue
        change = _change(
            model,
            notes.get(spdx_id, []),
            targets[spdx_id],
            exporter,
            conclusions,
        )
        if change is None:
            continue
        stays = change.stays
        if not isinstance(stays, str):
            note = write_record(exporter, document, spdx_id, stays, numbers)
            exporter.own_masked.add(str(note.spdxId))
            stays = str(note.spdxId)
        gone.update(change.gone)
        replaced.update((str(one.spdxId), stays) for one in change.gone)
    remove_annotations(exporter, gone)
    rewrite_references(exporter.object_set.objects, replaced, mapped_only=True)
    return [replaced.get(root, root) for root in roots], replaced
