# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entries a merge writes out for the values a default stood for, on an
element that left every scope (RR-3, as built): one claim per field, the
default's own words, whose ``Value`` names the value (for the hashes, each:
``sha256:<hex>, sha512:<hex>``). The hashes' claim names the element as its
source; a composed identifier's has none, as it was built by a fixed rule.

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
that of a wheel's or an sdist's own hash, which has a ``Note``. An entry that
came with an element folded into one of another Package URL is taken out again
(:func:`drop_written_out`): it names a value the element does not hold.

See also: :mod:`pitloom.assemble.spdx3._run_record_merge` (the caller) and
:mod:`pitloom.assemble.spdx3._run_record_values` (the values).
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable, Iterable, Mapping
from functools import partial
from typing import Any, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    read_provenance_comment_line,
    read_source_outcome_line,
)
from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.assemble.spdx3._run_record import DEFAULTS, composed_claim
from pitloom.assemble.spdx3._run_record_values import (
    Value,
    element_hashes,
    present_values,
)
from pitloom.core import claim as cm
from pitloom.core.annotation_id import content_annotation_id
from pitloom.core.canonical_json import canonical_json
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.file_hash import hashes_text
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import claim_entry, composed_entry
from pitloom.core.provenance import escape_provenance_comment_part
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = ["drop_written_out", "fold_written_out", "own_entries", "write_out_values"]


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


def _claim(element: object, field: str, values: Iterable[object]) -> cm.ClaimText:
    """The claim of *values* of *field*, as the default states it; the hashes'
    names the element (its name, else its id) as its source."""
    if field != VERIFIED_USING_FIELD:
        text = ", ".join(sorted(map(str, values)))
        return composed_entry(composed_claim(field, text))
    label = getattr(element, "name", None) or str(getattr(element, "spdxId", ""))
    return claim_entry(
        dataclasses.replace(
            composed_claim(field, hashes_text(cast("set[tuple[str, str]]", values))),
            source=cm.SourceRef(label=str(label), kind=cm.KIND_ARTIFACT_CONTENT),
        )
    )


def _has_comment_line(comment: str | None) -> bool:
    """Whether *comment* holds a provenance line."""
    lines = (comment or "").split("\n")
    return any(read_provenance_comment_line(line) is not None for line in lines)


def _with_comment_claim(comment: str | None, field: str, text: str) -> str:
    """*comment* with the entry *text* of *field* on a ``Metadata
    provenance/2:`` line of its own, before the source outcomes' lines (the
    writer's order: fields lines, then outcomes)."""
    part = f"{escape_provenance_comment_part(field, field=True)}: "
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


def own_entries(
    objects: Iterable[spdx3.SHACLObject],
) -> tuple[set[tuple[int, str]], dict[int, set[Value]]]:
    """``(object id, field)`` of each entry, in either form, that those of
    *objects* hold for a field a default is written for (no default is
    consulted for it), and by object id the field and the text of each a merge
    writes out."""
    objects = list(objects)
    by_subject = _entries_by_subject(objects)
    stated: set[tuple[int, str]] = set()
    written: dict[int, set[Value]] = {}
    for obj in objects:
        if not isinstance(obj, spdx3.Element):
            continue
        annotated = by_subject.get(str(obj.spdxId), [])
        held = {f for f in DEFAULTS if _held_claims(obj, annotated, f)}
        if not held:
            continue
        stated |= {(id(obj), field) for field in held}
        lines = (obj.comment or "").split("\n")
        read = (*map(_alone, annotated), *map(_commented, lines))
        found = {entry for entry in read if entry is not None}
        if found:
            written[id(obj)] = found
    return stated, written


def _held_claims(
    element: spdx3.Element, annotated: Iterable[Mapping[str, object]], field: str
) -> list[cm.Claim | None]:
    """The claim of each *field* entry of *element*, in its Annotations
    (*annotated*) and in its comment; None for an entry of another form."""
    held = [entries[field] for entries in annotated if field in entries]
    claims = [e.claim if isinstance(e, cm.ParsedClaim) else None for e in held]
    for line in (element.comment or "").split("\n"):
        read = read_provenance_comment_line(line)
        for part in read.parts if read is not None else ():
            name, _, text = part.partition(": ")
            if name == field:
                claims.append(cm.parse_claim_string(text, field=name).claim)
    return claims


def _is_of_a_tool(claim: cm.Claim | None) -> bool:
    """Whether *claim* is like one :func:`_claim` makes but for its ``Tool``:
    the entry of a loom run."""
    if claim is None or claim.tool is None:
        return False
    bare = dataclasses.replace(claim, tool=None)
    return _value_written_out(VERIFIED_USING_FIELD, bare) is not None


def _value_written_out(field: str, claim: cm.Claim) -> str | None:
    """The ``Value`` of *claim* of *field* when it is one :func:`_claim`
    makes; the entry of a loom run, else alike, names its ``Tool``, a
    composed identifier's own entry, a source, and that of an archive's own
    hash (:mod:`~pitloom.assemble.spdx3._archive_hash`) has a ``Note``."""
    if claim.note is not None:
        return None
    default = composed_claim(field)
    words = (claim.asserter, claim.method, claim.technique, claim.basis, claim.tool)
    made = (default.asserter, default.method, default.technique, default.basis, None)
    sourced = field != VERIFIED_USING_FIELD and claim.source is not None
    return claim.value if words == made and not sourced else None


def _alone(entries: Mapping[str, object]) -> tuple[str, str] | None:
    """The field and the value of the written-out entry among *entries*, those
    of one Annotation, if it holds one and nothing else."""
    if len(entries) != 1:
        return None
    ((field, entry),) = entries.items()
    if field not in DEFAULTS or not isinstance(entry, cm.ParsedClaim):
        return None
    value = _value_written_out(field, entry.claim)
    return None if value is None else (field, value)


def _commented(line: str) -> tuple[str, str] | None:
    """The field and the value of the written-out entry on the comment line
    *line*, if it holds one and nothing else."""
    read = read_provenance_comment_line(line)
    if read is None or len(read.parts) != 1:
        return None
    name, _, text = read.parts[0].partition(": ")
    if name not in DEFAULTS:
        return None
    value = _value_written_out(name, cm.parse_claim_string(text, field=name).claim)
    return None if value is None else (name, value)


def fold_written_out(
    exporter: Spdx3JsonExporter, elements: Iterable[spdx3.Element]
) -> set[spdx3.Annotation]:
    """Keep one written-out entry of the same value on each of *elements*,
    where merged SBOMs each brought theirs: the first line of its comment
    (the others are taken out), the first Annotation by id. Return the other
    Annotations, for the caller to remove."""
    subjects = set()
    for element in elements:
        subjects.add(str(element.spdxId))
        if element.comment:
            element.comment = _one_line_each(element.comment)
    seen: set[tuple[str, tuple[str, str]]] = set()
    gone: set[spdx3.Annotation] = set()
    annotations = (
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    )
    for annotation in sorted(annotations, key=lambda a: str(a.spdxId)):
        subject = _subject(annotation)
        entries = _entries(annotation) if subject in subjects else None
        found = None if entries is None else _alone(entries)
        if found is None:
            continue
        if (subject, found) in seen:
            gone.add(annotation)
        seen.add((subject, found))
    return gone


def _one_line_each(comment: str) -> str:
    """*comment* less each written-out entry's line that names the value an
    earlier one names."""
    kept, seen = [], set()
    for line in comment.split("\n"):
        found = _commented(line)
        if found is None or found not in seen:
            kept.append(line)
        seen.add(found)
    return "\n".join(kept)


def drop_written_out(
    exporter: Spdx3JsonExporter,
    elements: Iterable[tuple[spdx3.Element, set[str]]],
) -> set[spdx3.Annotation]:
    """Take from each of *elements* the lines of the written-out entries a fold
    brought it that are not of what it is: a composed identifier it does not
    hold (the fold kept its own), and the value of a field a default states
    (those given with it), as the element is in that default's scope. Return
    the Annotations of such entries, for the caller to remove. Any other entry
    stays: one that is not alone, or that Pitloom did not write out."""
    stale: dict[str, Callable[[Value | None], bool]] = {}
    for element, stated in elements:
        stale[str(element.spdxId)] = is_stale = partial(_is_stale, element, stated)
        if element.comment:
            lines = element.comment.split("\n")
            kept = [line for line in lines if not is_stale(_commented(line))]
            if kept:
                element.comment = "\n".join(kept)
            else:
                del element.comment
    gone: set[spdx3.Annotation] = set()
    for obj in exporter.object_set.objects:
        if isinstance(obj, spdx3.Annotation) and _subject(obj) in stale:
            entries = _entries(obj)
            if entries is not None and stale[_subject(obj)](_alone(entries)):
                gone.add(obj)
    return gone


def _is_stale(element: spdx3.Element, stated: set[str], entry: Value | None) -> bool:
    """Whether the written-out *entry* is one :func:`drop_written_out` takes
    from *element*."""
    if entry is None:
        return False
    if entry[0] == VERIFIED_USING_FIELD:
        measured = hashes_text(element_hashes(element))
        return entry[0] in stated and entry[1] == measured
    return entry[0] in stated or not present_values(element, [entry])


def _add_annotation(
    exporter: Spdx3JsonExporter,
    root_id: str,
    element: spdx3.Element,
    record: dict[str, Any],
    field: str = VERIFIED_USING_FIELD,
) -> None:
    """Add a ``fields`` Annotation on *element* holding *record* of *field*
    alone, under an id of the merged document made from the element's id (and
    the field, unless it is the hashes')."""
    spdx_id = str(element.spdxId)
    statement = {
        "schema": cm.FIELDS_SCHEMA_V2,
        "kind": cm.FIELDS_KIND,
        "field": {field: record},
    }
    made_of = spdx_id if field == VERIFIED_USING_FIELD else f"{spdx_id} {field}"
    exporter.add_annotation(
        spdx3.Annotation(
            spdxId=content_annotation_id(root_id, cm.FIELDS_KIND, made_of),
            creationInfo=element.creationInfo,
            annotationType=spdx3.AnnotationType.other,
            contentType="application/json",
            subject=spdx_id,
            statement=canonical_json(statement),
        )
    )


def write_out_values(
    exporter: Spdx3JsonExporter,
    root_id: str,
    elements: Iterable[tuple[spdx3.Element, set[Value]]],
) -> None:
    """Write out the entry of each field of each element with the values a
    default stood for, in the forms its provenance takes (see the module),
    unless it holds one of its own; a loom run's is none."""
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
    for element, values in sorted(elements, key=lambda e: str(e[0].spdxId)):
        annotated = by_subject.get(str(element.spdxId), [])
        # Before any is written: where its provenance is; with none, where
        # the document's is.
        own = (bool(annotated), _has_comment_line(element.comment))
        forms = own if any(own) else in_document
        for field in sorted({field for field, _ in values}):
            held = _held_claims(element, annotated, field)
            if all(map(_is_of_a_tool, held)):
                of_field = {value for name, value in values if name == field}
                text = _claim(element, field, of_field)
                _write_one(exporter, root_id, element, field, text, forms)


# One value per part of what is written and where.
# pylint: disable-next=too-many-arguments
def _write_one(
    exporter: Spdx3JsonExporter,
    root_id: str,
    element: spdx3.Element,
    field: str,
    text: cm.ClaimText,
    forms: tuple[bool, bool],
) -> None:
    """Write the entry *text* of *field* on *element* (see the module), in an
    Annotation and on a comment line as *forms* says."""
    to_annotation, to_comment = forms
    if to_annotation:
        record = dict(cm.claim_record(cm.parse_claim_string(text, field="").claim))
        _add_annotation(exporter, root_id, element, record, field)
    if to_comment:
        element.comment = _with_comment_claim(element.comment, field, text)
