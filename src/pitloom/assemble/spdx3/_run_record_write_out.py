# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry a merge writes out for hashes a default stood for, on an
element that left every scope (RR-3, as built): one claim
(``sbom-tool``, ``derived``, ``content-hash``, ``measured``) whose
``Value`` names each hash (``sha256:<hex>, sha512:<hex>``).

It is written in the forms the element's provenance already takes: a
``fields`` Annotation, a ``Metadata provenance/2:`` line of its comment, or
both; an element with neither takes the forms the merged document's
provenance takes, and with none there, both (the default format). So a merge
of SBOMs written with ``format = "comment"`` adds no Annotation, and one with
``format = "annotation"`` no comment line: the user's format, read from the
SBOMs (a merge has no setting of its own).

The Annotation and the line hold this entry alone, and what the element had
stays as it was: a merge of the merged SBOM with one of its fragments folds
the two again. Such an entry on an element no run record of its fragment
reaches says that an earlier merge took it out of its scopes
(:func:`own_entries`); that of a ``loom`` run, which names its ``Tool``, says
no such thing, so it never keeps this one from being written beside it. Nor does
that of a wheel's or an sdist's own hash, which has a ``Note``.

See also: :mod:`pitloom.assemble.spdx3._run_record_merge` (the caller).
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Iterable, Mapping
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    read_provenance_comment_line,
    read_source_outcome_line,
)
from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.core import claim as cm
from pitloom.core.annotation_id import content_annotation_id
from pitloom.core.canonical_json import canonical_json
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.file_hash import hashes_text
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.provenance import escape_provenance_comment_part
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = ["fold_written_out", "own_entries", "write_out_hashes"]


def _entries(annotation: spdx3.Annotation) -> Mapping[str, object] | None:
    """The entries of the ``fields`` statement of *annotation*, by field;
    None when it holds no such statement."""
    try:
        found = fields_annotation(json.loads(annotation.statement or ""))
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    return None if found is None else found.entries()


def _entries_by_subject(
    objects: Iterable[spdx3.SHACLObject],
) -> dict[str, list[Mapping[str, object]]]:
    """The entries of each ``fields`` Annotation of each element, by
    subject: one may hold several (a loom run's beside the written-out one)."""
    found: dict[str, list[Mapping[str, object]]] = {}
    for obj in objects:
        entries = _entries(obj) if isinstance(obj, spdx3.Annotation) else None
        if entries is not None:
            found.setdefault(_subject(obj), []).append(entries)
    return found


def _subject(annotation: spdx3.SHACLObject) -> str:
    """The id of the element *annotation* is on."""
    subject = getattr(annotation, "subject", None)
    return str(getattr(subject, "spdxId", None) or subject)


def _claim(element: object, hashes: Iterable[tuple[str, str]]) -> cm.ClaimText:
    """The claim of *hashes*, measured by Pitloom, named for the element
    (its name, else its id)."""
    label = getattr(element, "name", None) or str(getattr(element, "spdxId", ""))
    return claim_entry(
        cm.Claim(
            field=VERIFIED_USING_FIELD,
            source=cm.SourceRef(label=str(label), kind=cm.KIND_ARTIFACT_CONTENT),
            asserter=cm.SBOM_TOOL,
            method=cm.DERIVED,
            technique=cm.TECHNIQUE_CONTENT_HASH,
            basis=cm.MEASURED,
            value=hashes_text(hashes),
        )
    )


def _has_comment_line(comment: str | None) -> bool:
    """Whether *comment* holds a provenance line."""
    lines = (comment or "").split("\n")
    return any(read_provenance_comment_line(line) is not None for line in lines)


def _with_comment_claim(comment: str | None, text: str) -> str:
    """*comment* with the entry *text* on a ``Metadata provenance/2:`` line
    of its own, before the source outcomes' lines (the writer's order: fields
    lines, then outcomes)."""
    part = f"{escape_provenance_comment_part(VERIFIED_USING_FIELD, field=True)}: "
    part += escape_provenance_comment_part(text)
    lines = comment.split("\n") if comment else []
    lines.insert(_first_outcome(lines), CLAIM_COMMENT_PREFIX + part)
    return "\n".join(lines)


def _first_outcome(lines: list[str]) -> int:
    """The place of the first source outcome's line among *lines*, else
    their number."""
    for index, line in enumerate(lines):
        if read_source_outcome_line(line) is not None:
            return index
    return len(lines)


def own_entries(objects: Iterable[spdx3.SHACLObject]) -> tuple[set[int], set[int]]:
    """The object ids of those of *objects* that hold a ``verified_using``
    entry, in either form (no default is consulted for their hashes), and of
    those whose entry is one a merge writes out."""
    objects = list(objects)
    by_subject = _entries_by_subject(objects)
    stated, written = set(), set()
    for obj in objects:
        if not isinstance(obj, spdx3.Element):
            continue
        annotated = by_subject.get(str(obj.spdxId), [])
        if not _held_claims(obj, annotated):
            continue
        stated.add(id(obj))
        lines = (obj.comment or "").split("\n")
        if any(map(_hashes_alone, annotated)) or any(map(_commented_hashes, lines)):
            written.add(id(obj))
    return stated, written


def _held_claims(
    element: spdx3.Element, annotated: Iterable[Mapping[str, object]]
) -> list[cm.Claim | None]:
    """The claim of each ``verified_using`` entry of *element*, in its
    Annotations (*annotated*) and in its comment; None for an entry of
    another form."""
    held = [
        entries[VERIFIED_USING_FIELD]
        for entries in annotated
        if VERIFIED_USING_FIELD in entries
    ]
    claims = [e.claim if isinstance(e, cm.ParsedClaim) else None for e in held]
    for line in (element.comment or "").split("\n"):
        read = read_provenance_comment_line(line)
        for part in read.parts if read is not None else ():
            name, _, text = part.partition(": ")
            if name == VERIFIED_USING_FIELD:
                claims.append(cm.parse_claim_string(text, field=name).claim)
    return claims


def _is_of_a_tool(claim: cm.Claim | None) -> bool:
    """Whether *claim* is like one :func:`_claim` makes but for its ``Tool``:
    the entry of a loom run."""
    if claim is None or claim.tool is None:
        return False
    return _hashes_written_out(dataclasses.replace(claim, tool=None)) is not None


def _hashes_written_out(claim: cm.Claim) -> str | None:
    """The ``Value`` of *claim* when it is one :func:`_claim` makes; the
    entry of a loom run, else alike, names its ``Tool``, and that of an
    archive's own hash (:mod:`~pitloom.assemble.spdx3._archive_hash`) has a
    ``Note``."""
    if claim.note is not None:
        return None
    words = (claim.asserter, claim.method, claim.technique, claim.basis, claim.tool)
    made = (cm.SBOM_TOOL, cm.DERIVED, cm.TECHNIQUE_CONTENT_HASH, cm.MEASURED, None)
    return claim.value if words == made else None


def _hashes_alone(entries: Mapping[str, object]) -> str | None:
    """The hashes the written-out entry among *entries*, those of one
    Annotation, names, if it holds one and nothing else."""
    entry = entries.get(VERIFIED_USING_FIELD)
    if len(entries) != 1 or not isinstance(entry, cm.ParsedClaim):
        return None
    return _hashes_written_out(entry.claim)


def _commented_hashes(line: str) -> str | None:
    """The hashes the written-out entry on the comment line *line* names, if
    it holds one and nothing else."""
    read = read_provenance_comment_line(line)
    if read is None or len(read.parts) != 1:
        return None
    name, _, text = read.parts[0].partition(": ")
    if name != VERIFIED_USING_FIELD:
        return None
    return _hashes_written_out(cm.parse_claim_string(text, field=name).claim)


def fold_written_out(
    exporter: Spdx3JsonExporter, elements: Iterable[spdx3.Element]
) -> set[spdx3.Annotation]:
    """Keep one written-out entry of the same hashes on each of *elements*,
    where merged SBOMs each brought theirs: the first line of its comment
    (the others are taken out), the first Annotation by id. Return the other
    Annotations, for the caller to remove."""
    subjects = set()
    for element in elements:
        subjects.add(str(element.spdxId))
        if element.comment:
            element.comment = _one_line_each(element.comment)
    seen: set[tuple[str, str]] = set()
    gone: set[spdx3.Annotation] = set()
    annotations = (
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    )
    for annotation in sorted(annotations, key=lambda a: str(a.spdxId)):
        subject = _subject(annotation)
        entries = _entries(annotation) if subject in subjects else None
        hashes = None if entries is None else _hashes_alone(entries)
        if hashes is None:
            continue
        if (subject, hashes) in seen:
            gone.add(annotation)
        seen.add((subject, hashes))
    return gone


def _one_line_each(comment: str) -> str:
    """*comment* less each written-out entry's line that names the hashes an
    earlier one names."""
    kept, seen = [], set()
    for line in comment.split("\n"):
        hashes = _commented_hashes(line)
        if hashes is None or hashes not in seen:
            kept.append(line)
        seen.add(hashes)
    return "\n".join(kept)


def _add_annotation(
    exporter: Spdx3JsonExporter,
    root_id: str,
    element: spdx3.Element,
    record: dict[str, Any],
) -> None:
    """Add a ``fields`` Annotation on *element* holding *record* alone, under
    an id of the merged document made from the element's id."""
    spdx_id = str(element.spdxId)
    statement = {
        "schema": cm.FIELDS_SCHEMA_V2,
        "kind": cm.FIELDS_KIND,
        "field": {VERIFIED_USING_FIELD: record},
    }
    exporter.add_annotation(
        spdx3.Annotation(
            spdxId=content_annotation_id(root_id, cm.FIELDS_KIND, spdx_id),
            creationInfo=element.creationInfo,
            annotationType=spdx3.AnnotationType.other,
            contentType="application/json",
            subject=spdx_id,
            statement=canonical_json(statement),
        )
    )


def write_out_hashes(
    exporter: Spdx3JsonExporter,
    root_id: str,
    elements: Iterable[tuple[spdx3.Element, set[tuple[str, str]]]],
) -> None:
    """Write out the ``verified_using`` entry of each element with the
    hashes a default stood for, in the forms its provenance takes (see the
    module), unless it holds one of its own; a loom run's is none."""
    by_subject = _entries_by_subject(exporter.object_set.objects)
    in_document = (
        bool(by_subject),
        any(
            _has_comment_line(o.comment)
            for o in exporter.object_set.objects
            if isinstance(o, spdx3.Element)
        ),
    )
    if not any(in_document):
        in_document = (True, True)
    for element, hashes in sorted(elements, key=lambda e: str(e[0].spdxId)):
        annotated = by_subject.get(str(element.spdxId), [])
        if hashes and all(map(_is_of_a_tool, _held_claims(element, annotated))):
            in_annotation = bool(annotated)
            _write_one(exporter, root_id, element, hashes, in_annotation, in_document)


# One value per part of what is written and where.
# pylint: disable-next=too-many-arguments
def _write_one(
    exporter: Spdx3JsonExporter,
    root_id: str,
    element: spdx3.Element,
    hashes: set[tuple[str, str]],
    in_annotation: bool,
    in_document: tuple[bool, bool],
) -> None:
    """Write the entry of *hashes* on *element* (see the module), whose
    provenance is *in_annotation* or not."""
    in_comment = _has_comment_line(element.comment)
    text = _claim(element, hashes)
    # Where its provenance is; with none, where the document's is.
    own = (in_annotation, in_comment)
    to_annotation, to_comment = own if any(own) else in_document
    if to_annotation:
        record = dict(cm.claim_record(cm.parse_claim_string(text, field="").claim))
        _add_annotation(exporter, root_id, element, record)
    if to_comment:
        element.comment = _with_comment_claim(element.comment, text)
