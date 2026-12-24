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
the two again.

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

__all__ = ["elements_with_own_entry", "write_out_hashes"]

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
            value=", ".join(f"{a}:{v}" for a, v in sorted(hashes)),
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


def elements_with_own_entry(objects: Iterable[spdx3.SHACLObject]) -> set[int]:
    """The object id of each of *objects* that holds a ``verified_using``
    entry, in either form: no default is consulted for its hashes."""
    objects = list(objects)
    annotations = _fields_annotations(objects)
    return {
        id(obj)
        for obj in objects
        if isinstance(obj, spdx3.Element)
        and VERIFIED_USING_FIELD in _own_fields(obj, annotations.get(str(obj.spdxId)))
    }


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
