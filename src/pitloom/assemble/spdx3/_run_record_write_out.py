# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry a merge writes out for hashes a default stood for, on an
element that left every scope (RR-3, as built): one claim
(``sbom-tool``, ``derived``, ``content-hash``, ``measured``) whose
``Value`` names each hash (``sha256:<hex>, sha512:<hex>``).

It is written in the forms the element's provenance already takes: its
``fields`` Annotation (made version 2), its comment's ``Metadata
provenance/2:`` line, or both; an element with neither takes the forms
the merged document's provenance takes, and with none there, both (the
default format). So a merge of SBOMs written with ``format = "comment"``
adds no Annotation, and one with ``format = "annotation"`` no comment
line: the user's format, read from the SBOMs (a merge has no setting of
its own).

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
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.provenance import escape_provenance_comment_part
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = ["write_out_hashes"]

_DIGEST_CHARS: Final = 16
_WRITTEN_OUT: Final = "VerifiedUsing"


def _fields_annotations(exporter: Spdx3JsonExporter) -> dict[str, spdx3.Annotation]:
    """The ``fields`` provenance Annotation of each element, by subject;
    of two on one subject, the one with an entry of the hashes, else the
    first by id (the choice never depends on the order of the object set)."""
    found: dict[str, spdx3.Annotation] = {}
    with_hashes: dict[str, spdx3.Annotation] = {}
    annotations = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]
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
            value=", ".join(f"{a}:{v}" for a, v in sorted(hashes)),
        )
    )


def _with_claim(statement: dict[str, Any], record: dict[str, Any]) -> dict[str, Any]:
    """*statement* (a ``fields`` statement, either version, or none) as
    version 2 with *record* under ``field``: a version 1 statement's
    entries move to ``legacy`` unchanged."""
    if statement.get("schema") == cm.FIELDS_SCHEMA_V1:
        legacy = statement.get("fields")
        statement = {"legacy": legacy} if isinstance(legacy, dict) and legacy else {}
    claims = statement.get("field")
    claims = dict(claims) if isinstance(claims, dict) else {}
    claims[VERIFIED_USING_FIELD] = record
    return {
        **statement,
        "schema": cm.FIELDS_SCHEMA_V2,
        "kind": cm.FIELDS_KIND,
        "field": claims,
    }


def _comment_entries(comment: str | None) -> tuple[bool, set[str]]:
    """Whether *comment* holds a provenance line, and the fields its lines
    name."""
    lines = [read_provenance_comment_line(line) for line in (comment or "").split("\n")]
    found = [line for line in lines if line is not None]
    return bool(found), {p.partition(": ")[0] for line in found for p in line.parts}


def _with_comment_claim(comment: str | None, text: str) -> str:
    """*comment* with the entry *text* on its ``Metadata provenance/2:``
    line, a new line when it has none, before the source outcomes' lines
    (the writer's order: fields lines, then outcomes)."""
    part = f"{escape_provenance_comment_part(VERIFIED_USING_FIELD, field=True)}: "
    part += escape_provenance_comment_part(text)
    lines = (comment or "").split("\n") if comment else []
    for index, line in enumerate(lines):
        found = read_provenance_comment_line(line)
        if found is not None and found.prefix == CLAIM_COMMENT_PREFIX:
            lines[index] = found.with_parts([*found.parts, part])
            return "\n".join(lines)
    lines.insert(_first_outcome(lines), CLAIM_COMMENT_PREFIX + part)
    return "\n".join(lines)


def _first_outcome(lines: list[str]) -> int:
    """The place of the first source outcome's line among *lines*, else
    their number."""
    for index, line in enumerate(lines):
        if read_source_outcome_line(line) is not None:
            return index
    return len(lines)


def _new_annotation(
    exporter: Spdx3JsonExporter, root_id: str, element: spdx3.Element
) -> spdx3.Annotation:
    """A ``fields`` Annotation for *element*, under an id of the merged
    document made from the element's id."""
    spdx_id = str(element.spdxId)
    digest = hashlib.sha256(spdx_id.encode("utf-8")).hexdigest()[:_DIGEST_CHARS]
    annotation = spdx3.Annotation(
        spdxId=f"{root_id}#{_WRITTEN_OUT}-{digest}",
        creationInfo=element.creationInfo,
        annotationType=spdx3.AnnotationType.other,
        contentType="application/json",
        subject=spdx_id,
        statement="{}",
    )
    exporter.add_annotation(annotation)
    return annotation


def write_out_hashes(
    exporter: Spdx3JsonExporter,
    root_id: str,
    elements: Iterable[tuple[spdx3.Element, set[tuple[str, str]]]],
) -> None:
    """Write out the ``verified_using`` entry of each element with the
    hashes a default stood for, in the forms its provenance takes (see the
    module), unless it holds one of its own."""
    annotations = _fields_annotations(exporter)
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
    statement: dict[str, Any] = (
        json.loads(str(annotation.statement)) if annotation is not None else {}
    )
    found = fields_annotation(statement)
    in_comment, commented = _comment_entries(element.comment)
    held = set(found.entries()) if found is not None else set()
    if VERIFIED_USING_FIELD in held | commented:
        return
    text = _claim(element, hashes)
    # Where its provenance is; with none, where the document's is.
    own = (annotation is not None, in_comment)
    to_annotation, to_comment = own if any(own) else in_document
    if to_annotation:
        if annotation is None:
            annotation = _new_annotation(exporter, root_id, element)
        record = dict(cm.claim_record(cm.parse_claim_string(text, field="").claim))
        annotation.statement = canonical_json(_with_claim(statement, record))
    if to_comment:
        element.comment = _with_comment_claim(element.comment, text)
