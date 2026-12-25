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
no such thing.

See also: :mod:`pitloom.assemble.spdx3._run_record_merge` (the caller).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from typing import Any, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    read_provenance_comment_line,
    read_source_outcome_line,
)
from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.file_hash import hashes_text
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.provenance import escape_provenance_comment_part
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = ["fold_written_out", "own_entries", "write_out_hashes"]

_DIGEST_CHARS: Final = 16
_WRITTEN_OUT: Final = "VerifiedUsing"


def _fields_annotations(
    objects: Iterable[spdx3.SHACLObject],
) -> dict[str, spdx3.Annotation]:
    """The ``fields`` provenance Annotation of each element, by subject;
    of two on one subject, the one with an entry of the hashes, else the
    first by id (the choice never depends on the order of the object set)."""
    found: dict[str, spdx3.Annotation] = {}
    with_hashes: dict[str, spdx3.Annotation] = {}
    annotations = [o for o in objects if isinstance(o, spdx3.Annotation)]
    for obj in sorted(annotations, key=lambda a: str(a.spdxId)):
        try:
            statement = json.loads(obj.statement or "")
        except (ValueError, RecursionError) as exc:
            reraise_internal(exc)
            continue
        fields = fields_annotation(statement)
        if fields is None:
            continue
        subject = str(getattr(obj.subject, "spdxId", None) or obj.subject)
        found.setdefault(subject, obj)
        if VERIFIED_USING_FIELD in fields.entries():
            with_hashes.setdefault(subject, obj)
    return {**found, **with_hashes}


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


def _comment_entries(comment: str | None) -> tuple[bool, set[str]]:
    """Whether *comment* holds a provenance line, and the fields its lines
    name."""
    lines = [read_provenance_comment_line(line) for line in (comment or "").split("\n")]
    found = [line for line in lines if line is not None]
    return bool(found), {p.partition(": ")[0] for line in found for p in line.parts}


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
    annotations = _fields_annotations(objects)
    stated, written = set(), set()
    for obj in objects:
        if not isinstance(obj, spdx3.Element):
            continue
        annotation = annotations.get(str(obj.spdxId))
        if VERIFIED_USING_FIELD not in _own_fields(obj, annotation):
            continue
        stated.add(id(obj))
        lines = (obj.comment or "").split("\n")
        if _annotated_hashes(annotation) or any(_commented_hashes(x) for x in lines):
            written.add(id(obj))
    return stated, written


def _hashes_written_out(claim: cm.Claim) -> str | None:
    """The ``Value`` of *claim* when it is one :func:`_claim` makes; the
    entry of a loom run, else alike, names its ``Tool``."""
    words = (claim.asserter, claim.method, claim.technique, claim.basis, claim.tool)
    made = (cm.SBOM_TOOL, cm.DERIVED, cm.TECHNIQUE_CONTENT_HASH, cm.MEASURED, None)
    return claim.value if words == made else None


def _annotated_hashes(annotation: spdx3.Annotation | None) -> str | None:
    """The hashes the written-out entry of *annotation* names, if it holds
    one and nothing else."""
    text = "" if annotation is None else str(annotation.statement or "")
    if VERIFIED_USING_FIELD not in text:
        return None
    try:
        found = fields_annotation(json.loads(text))
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    entries = found.entries() if found is not None else {}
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
        subject = str(getattr(annotation.subject, "spdxId", None) or annotation.subject)
        hashes = _annotated_hashes(annotation) if subject in subjects else None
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


def _own_fields(
    element: spdx3.Element, annotation: spdx3.Annotation | None
) -> set[str]:
    """The fields *element* has an entry of, in *annotation* or its comment."""
    commented = _comment_entries(element.comment)[1]
    if annotation is None:
        return commented
    found = fields_annotation(json.loads(str(annotation.statement)))
    return commented | (set(found.entries()) if found is not None else set())


def _add_annotation(
    exporter: Spdx3JsonExporter,
    root_id: str,
    element: spdx3.Element,
    record: dict[str, Any],
) -> None:
    """Add a ``fields`` Annotation on *element* holding *record* alone, under
    an id of the merged document made from the element's id."""
    spdx_id = str(element.spdxId)
    digest = hashlib.sha256(spdx_id.encode("utf-8")).hexdigest()[:_DIGEST_CHARS]
    statement = {
        "schema": cm.FIELDS_SCHEMA_V2,
        "kind": cm.FIELDS_KIND,
        "field": {VERIFIED_USING_FIELD: record},
    }
    exporter.add_annotation(
        spdx3.Annotation(
            spdxId=f"{root_id}#{_WRITTEN_OUT}-{digest}",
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
    module), unless it holds one of its own."""
    annotations = _fields_annotations(exporter.object_set.objects)
    in_document = (
        bool(annotations),
        any(
            _comment_entries(getattr(o, "comment", None))[0]
            for o in exporter.object_set.objects
            if isinstance(o, spdx3.Element)
        ),
    )
    if not any(in_document):
        in_document = (True, True)
    for element, hashes in sorted(elements, key=lambda e: str(e[0].spdxId)):
        annotation = annotations.get(str(element.spdxId))
        if hashes:
            _write_one(exporter, root_id, element, hashes, annotation, in_document)


# One value per part of what is written and where.
# pylint: disable-next=too-many-arguments
def _write_one(
    exporter: Spdx3JsonExporter,
    root_id: str,
    element: spdx3.Element,
    hashes: set[tuple[str, str]],
    annotation: spdx3.Annotation | None,
    in_document: tuple[bool, bool],
) -> None:
    """Write the entry of *hashes* on *element* (see the module), unless it
    holds a ``verified_using`` entry of its own."""
    if VERIFIED_USING_FIELD in _own_fields(element, annotation):
        return
    in_comment, _ = _comment_entries(element.comment)
    text = _claim(element, hashes)
    # Where its provenance is; with none, where the document's is.
    own = (annotation is not None, in_comment)
    to_annotation, to_comment = own if any(own) else in_document
    if to_annotation:
        record = dict(cm.claim_record(cm.parse_claim_string(text, field="").claim))
        _add_annotation(exporter, root_id, element, record)
    if to_comment:
        element.comment = _with_comment_claim(element.comment, text)
