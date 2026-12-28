# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence Pitloom concluded that a merged fragment concludes otherwise.

A fragment that gives a package a ``hasConcludedLicense`` states what the
SBOM's author concludes: it stands, and Pitloom's own conclusion of another
licence goes, with its provenance and one ``INFO:``, so that one package
keeps one concluded licence; the package's conflict record names it no more.
Pitloom's is the one a ``synthesized`` claim of
the ``sbom-tool`` in the package's ``license`` provenance, in the same
document, holds; a document of an earlier release has it in an entry of its
own, ``license_concluded``. Each document is read before it is merged, and
the rule is applied to the merged graph, so the order of the fragments does
not matter.
Two conclusions that are both Pitloom's (two of its SBOMs merged) both stay.

See also: :mod:`pitloom.extract._license_root` (Pitloom's conclusion) and
:mod:`pitloom.assemble.spdx3._fragments_unify` (the caller).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator, Mapping, Sequence
from functools import partial

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_licence_records import LicenceRecords
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._license_record import without_conclusion
from pitloom.assemble.spdx3._provenance_comment import read_provenance_comment_line
from pitloom.assemble.spdx3.provenance import annotation_fields_statement
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import (
    SBOM_TOOL,
    SYNTHESIZED,
    ParsedClaim,
    parse_claim_string,
)
from pitloom.core.license_individuals import INDIVIDUAL_BY_REFERENCE
from pitloom.core.provenance import parse_provenance_value
from pitloom.export.spdx3_describe import property_names
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_root import CONCLUDED_KEY, DECLARED_KEY
from pitloom.messages.fragment_merges import say_conclusion_replaced

__all__ = ["PitloomConclusions"]

log = logging.getLogger(__name__)

#: The ``Method`` of an entry of 0.25.2 whose licence text LicenseID matched.
DETECTION_METHOD = "licenseid_detection"
_ENTRY = CONCLUDED_KEY + ": "
#: The fields of a claim that may be of a licence concluded.
_FIELDS = (CONCLUDED_KEY, DECLARED_KEY)


def _ids_in(value: object) -> Iterator[str]:
    """The ids *value*, that of a property, refers to: its own or, of a
    list, each one's."""
    if isinstance(value, (list, tuple, spdx3.ListProxy)):
        for item in value:
            yield from _ids_in(item)
    elif isinstance(value, str):
        yield value
    else:
        yield str(getattr(value, "spdxId", None))


def _value_of(
    by_id: Mapping[str, spdx3.SHACLObject], target: str | spdx3.Element | None
) -> str:
    """The licence *target*, an end of a relationship, is: its expression,
    the name of an individual, else its id."""
    spdx_id = str(_endpoint_id(target))
    if spdx_id in INDIVIDUAL_BY_REFERENCE:
        return INDIVIDUAL_BY_REFERENCE[spdx_id].spdx_name
    element = by_id.get(spdx_id)
    return str(getattr(element, "simplelicensing_licenseExpression", None) or spdx_id)


def _by_pitloom(found: ParsedClaim, field: str) -> str | None:
    """The licence that *found*, a claim of *field*, says Pitloom concluded;
    ``None`` for any other claim: of ``license``, one that is not
    ``synthesized`` is of a licence declared or detected."""
    claim = found.claim
    if claim.asserter != SBOM_TOOL:
        return None
    if field == DECLARED_KEY and claim.method != SYNTHESIZED:
        return None
    return claim.value


def _is_of(found: ParsedClaim, field: str, values: set[str]) -> bool:
    """Whether *found*, a claim of *field*, says Pitloom concluded one of
    *values*."""
    return _by_pitloom(found, field) in values


def _split_comment(comment: str) -> Iterator[tuple[str, list[str]]]:
    """Each line of *comment*: its provenance prefix (empty for another
    line) and its parts. A merge of an earlier release can have left an entry
    on a line of its own, without the prefix."""
    for line in comment.split("\n"):
        found = read_provenance_comment_line(line)
        if found is not None:
            yield found.prefix, found.parts
        else:
            yield "", line.split("; ")


def _part_value(part: str) -> str | None:
    """:func:`_by_pitloom` for the *part* of a comment line."""
    field, _, text = part.partition(": ")
    if field not in _FIELDS:
        return None
    return _by_pitloom(parse_claim_string(text, field=field), field)


def _concluded_by_pitloom(
    element: spdx3.SHACLObject | None, annotations: Iterable[spdx3.Annotation]
) -> set[str]:
    """The licences the provenance of *element*, in its *annotations* or its
    comment, says Pitloom concluded for it."""
    found: set[str | None] = set()
    for annotation in annotations:
        parsed = annotation_fields_statement(annotation)
        if parsed is not None:
            for field in _FIELDS:
                found |= {_by_pitloom(one, field) for one in parsed.claims(field)}
    comment = str(getattr(element, "comment", None) or "")
    found |= {_part_value(p) for _, parts in _split_comment(comment) for p in parts}
    return {value for value in found if value is not None}


def _is_detected(
    element: spdx3.SHACLObject | None, annotations: Iterable[spdx3.Annotation]
) -> bool:
    """Whether an entry of *element* in the form before the claim says
    LicenseID found the concluded licence in a file: Pitloom's own, with no
    asserter."""
    for annotation in annotations:
        parsed = annotation_fields_statement(annotation)
        entry = parsed.entries().get(CONCLUDED_KEY) if parsed is not None else None
        if isinstance(entry, dict) and entry.get("method") == DETECTION_METHOD:
            return True
    comment = str(getattr(element, "comment", None) or "")
    return any(
        part.startswith(_ENTRY)
        and parse_provenance_value(part[len(_ENTRY) :]).get("method")
        == DETECTION_METHOD
        for _, parts in _split_comment(comment)
        for part in parts
    )


def _drop_from(annotation: spdx3.Annotation, values: set[str]) -> bool:
    """Take out of *annotation*, provenance entries or the conflict record of
    the licence, what says Pitloom concluded one of *values*; whether nothing
    is left to say."""
    parsed = annotation_fields_statement(annotation)
    if parsed is None:
        record = without_conclusion(annotation.statement, values)
        if record:
            annotation.statement = record
        return record == ""
    if not _concluded_by_pitloom(None, (annotation,)) & values:
        return False
    empty = [
        parsed.drop_claims(field, partial(_is_of, field=field, values=values))
        for field in _FIELDS
    ]
    if empty[-1]:
        return True
    annotation.statement = canonical_json(parsed.statement)
    return False


def _drop_entries(
    element: spdx3.SHACLObject | None,
    annotations: Iterable[spdx3.Annotation],
    values: set[str],
) -> set[spdx3.SHACLObject]:
    """Drop the entries of *element* that say Pitloom concluded one of
    *values*, from its *annotations* and its comment; the Annotations left
    with nothing to say, for the caller to remove."""
    emptied: set[spdx3.SHACLObject] = {
        one for one in annotations if _drop_from(one, values)
    }
    comment = getattr(element, "comment", None)
    if not isinstance(element, spdx3.Element) or not comment:
        return emptied
    lines: list[str] = []
    for prefix, parts in _split_comment(str(comment)):
        kept = [part for part in parts if _part_value(part) not in values]
        if kept:
            lines.append(prefix + "; ".join(kept))
    if lines:
        element.comment = "\n".join(lines)
    else:
        del element.comment  # the binding takes no None
    return emptied


def _annotations_of(
    objects: Iterable[spdx3.SHACLObject],
) -> dict[str, list[spdx3.Annotation]]:
    """The Annotations of *objects* by the id of their subject."""
    found: dict[str, list[spdx3.Annotation]] = {}
    for obj in objects:
        if isinstance(obj, spdx3.Annotation):
            found.setdefault(str(_endpoint_id(obj.subject)), []).append(obj)
    return found


def _conclusions_of(
    objects: Iterable[spdx3.SHACLObject],
) -> dict[str, list[spdx3.Relationship]]:
    """The ``hasConcludedLicense`` relationships of *objects* by the id of
    the element each is from, in the order of their own ids."""
    kind = spdx3.RelationshipType.hasConcludedLicense
    found: dict[str, list[spdx3.Relationship]] = {}
    for obj in sorted(
        (o for o in objects if isinstance(o, spdx3.Relationship)),
        key=lambda rel: str(rel.spdxId),
    ):
        if obj.relationshipType == kind:
            found.setdefault(str(_endpoint_id(obj.from_)), []).append(obj)
    return found


def _without_orphans(
    objects: Iterable[spdx3.SHACLObject],
    dropped: Sequence[spdx3.Relationship],
    roots: Iterable[str],
) -> set[spdx3.SHACLObject]:
    """*dropped*, the licences nothing else refers to nor *roots* has, and
    the Annotations of the relationships and Pitloom's of the licences. An
    Annotation that is not provenance refers to its subject."""
    targets = {str(_endpoint_id(t)) for rel in dropped for t in rel.to} - {*roots}
    gone = {str(rel.spdxId) for rel in dropped}
    noted: dict[spdx3.SHACLObject, str] = {}
    for obj in objects:
        if isinstance(obj, spdx3.Annotation):
            subject = str(_endpoint_id(obj.subject))
            if subject in gone or annotation_fields_statement(obj) is not None:
                noted[obj] = subject
                continue
        if str(getattr(obj, "spdxId", None)) not in gone:
            for name in property_names(obj):
                if name != "_id":  # its own
                    targets -= set(_ids_in(getattr(obj, name, None)))
    gone |= targets
    removed = {obj for obj, subject in noted.items() if subject in gone}
    return removed | {o for o in objects if str(getattr(o, "spdxId", None)) in gone}


def _shown(values: Iterable[tuple[str, ...]]) -> str:
    """Each licence of *values* once, in order."""
    return ", ".join(sorted({one for value in values for one in value}))


class PitloomConclusions:
    """The licences Pitloom concluded in each document of a merge into
    *exporter*, the base first."""

    def __init__(self, exporter: Spdx3JsonExporter) -> None:
        self._exporter = exporter
        #: By object id.
        self._ours: dict[int, spdx3.Relationship] = {}
        # Pitloom's too, but of an entry that does not say so: these
        # neither go nor replace one.
        self._detected: dict[int, spdx3.Relationship] = {}
        #: Pitloom's conflict records of a licence.
        self.records = LicenceRecords()
        self.open_document(exporter.object_set.objects)

    def open_document(self, objects: Iterable[spdx3.SHACLObject]) -> None:
        """Note the relationships of *objects*, one document's as read,
        that are to a licence its provenance says Pitloom concluded."""
        self.records.open_document(objects)
        found = _conclusions_of(objects)
        if not found:
            return
        by_id = {str(getattr(o, "spdxId", None)): o for o in objects}
        annotations = _annotations_of(objects)
        for subject, rels in found.items():
            noted = (by_id.get(subject), annotations.get(subject, ()))
            ours = _concluded_by_pitloom(*noted)
            if not ours and _is_detected(*noted):
                self._detected.update((id(r), r) for r in rels)
            self._ours.update(
                (id(r), r)
                for r in rels
                if len(r.to) == 1 and _value_of(by_id, r.to[0]) in ours
            )

    def fold(self, survivor: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> None:
        """Note that *obj* folds into *survivor*: one conclusion that two
        documents state is no more Pitloom's than in the one where it is
        least so."""
        ours, detected = id(obj) in self._ours, id(obj) in self._detected
        if ours or not isinstance(survivor, spdx3.Relationship):
            return
        was_ours = self._ours.pop(id(survivor), None) is not None
        if self._detected.pop(id(survivor), None) is None and not was_ours:
            return
        if detected:
            self._detected[id(survivor)] = survivor

    def is_ours(self, rel: spdx3.Relationship) -> bool:
        """Whether Pitloom concluded the licence of *rel*, in its document."""
        return id(rel) in self._ours

    def drop_superseded(self, roots: Iterable[str] = ()) -> None:
        """Drop from the merged graph each licence Pitloom concluded for an
        element that a conclusion not Pitloom's, of another licence, is
        stated for; and settle the conflict records of each that has one.
        *roots*: the elements the finished document is to root, which stay."""
        objects = self._exporter.object_set.objects
        by_id = self._exporter.object_set.obj_by_id
        ours, detected = self._ours.keys(), self._detected.keys()
        annotations = _annotations_of(objects) if ours else {}
        removed: set[spdx3.SHACLObject] = set()
        dropped: list[spdx3.Relationship] = []
        concluded = _conclusions_of(objects)
        for subject, rels in concluded.items():
            values = {
                id(r): tuple(sorted(_value_of(by_id, t) for t in r.to)) for r in rels
            }
            stated = {values[id(r)] for r in rels if id(r) not in ours | detected}
            mine = [r for r in rels if id(r) in ours and values[id(r)] not in stated]
            if not stated or not mine:
                continue
            lost = {values[id(r)] for r in mine}
            say_conclusion_replaced(
                log, spdx_id=subject, kept=_shown(stated), dropped=_shown(lost)
            )
            removed |= _drop_entries(
                by_id.get(subject),
                annotations.get(subject, ()),
                {one for value in lost for one in value},
            )
            dropped += mine
        if dropped:
            removed |= _without_orphans(objects, dropped, roots)
        removed |= self.records.settle(objects - removed, concluded)
        if removed:
            objects.difference_update(removed)
            self._exporter.object_set.create_index()
