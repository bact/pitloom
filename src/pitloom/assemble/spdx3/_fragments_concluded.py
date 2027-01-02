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
document, holds. Each document is read before it is merged, and
the rule is applied to the merged graph, so the order of the fragments does
not matter.
Two conclusions that are both Pitloom's (two of its SBOMs merged) both stay.
Pitloom's conclusion for a model goes too, with one ``WARNING:``, where another
document, such as the fragment of ``loom enrich``, declares a licence that
differs, or concludes none of the same and says why
(:mod:`pitloom.assemble.spdx3._fragments_model_licences`).

See also: :mod:`pitloom.extract._license_root` (Pitloom's conclusion) and
:mod:`pitloom.assemble.spdx3._fragments_unify` (the caller).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator, Mapping, Sequence
from functools import partial

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_licence_records import LicenceRecords
from pitloom.assemble.spdx3._fragments_model_licences import (
    models_that_differ,
    refusals_of,
)
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._license_record import without_conclusion
from pitloom.assemble.spdx3._provenance_comment import (
    claim_comment_line,
    claim_comment_parts,
)
from pitloom.assemble.spdx3.provenance import annotation_fields_statement
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import (
    SBOM_TOOL,
    SYNTHESIZED,
    ParsedClaim,
    parse_claim_string,
)
from pitloom.core.license_individuals import INDIVIDUAL_BY_REFERENCE
from pitloom.export.spdx3_describe import property_names
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_root import DECLARED_KEY
from pitloom.messages import Line, emit
from pitloom.messages.fragment_merges import say_conclusion_replaced
from pitloom.messages.licence_conflicts import (
    CONCLUSION_DROPPED_LINE,
    CONCLUSION_REFUSED_LINE,
    LICENSE_FRAGMENT_CONFLICT,
)

__all__ = ["PitloomConclusions"]

log = logging.getLogger(__name__)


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


def concluded_value(found: ParsedClaim) -> str | None:
    """The licence that *found*, a claim of ``license``, says Pitloom
    concluded; ``None`` for any other claim: one that is not
    ``synthesized`` is of a licence declared or detected."""
    claim = found.claim
    if claim.asserter != SBOM_TOOL or claim.method != SYNTHESIZED:
        return None
    return claim.value


def _is_of(found: ParsedClaim, values: set[str]) -> bool:
    """Whether *found*, a claim of ``license``, says Pitloom concluded one
    of *values*."""
    return concluded_value(found) in values


def _part_value(part: str) -> str | None:
    """:func:`concluded_value` for the *part* of a comment line."""
    field, _, text = part.partition(": ")
    if field != DECLARED_KEY:
        return None
    return concluded_value(parse_claim_string(text, field=field))


def _concluded_by_pitloom(
    element: spdx3.SHACLObject | None, annotations: Iterable[spdx3.Annotation]
) -> set[str]:
    """The licences the provenance of *element*, in its *annotations* or its
    comment, says Pitloom concluded for it."""
    found: set[str | None] = set()
    for annotation in annotations:
        parsed = annotation_fields_statement(annotation)
        if parsed is not None:
            found |= {concluded_value(one) for one in parsed.claims(DECLARED_KEY)}
    for line in str(getattr(element, "comment", None) or "").split("\n"):
        found |= {_part_value(part) for part in claim_comment_parts(line) or ()}
    return {value for value in found if value is not None}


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
    if parsed.drop_claims(DECLARED_KEY, partial(_is_of, values=values)):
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
    for line in str(comment).split("\n"):
        parts = claim_comment_parts(line)
        if parts is None:
            lines.append(line)
        elif kept := [part for part in parts if _part_value(part) not in values]:
            lines.append(claim_comment_line(kept))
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
        #: Pitloom's conflict records of a licence.
        self.records = LicenceRecords()
        #: The ids of the models :meth:`drop_superseded` left with no
        #: concluded licence.
        self.left_with_none: set[str] = set()
        #: The models for which a document concludes no licence and says why,
        #: by object id, each as the merge keeps it.
        self._refusals: dict[int, spdx3.SHACLObject] = {}
        self.open_document(exporter.object_set.objects)

    def open_document(self, objects: Iterable[spdx3.SHACLObject]) -> None:
        """Note the relationships of *objects*, one document's as read,
        that are to a licence its provenance says Pitloom concluded."""
        self.records.open_document(objects)
        self._refusals.update((id(one), one) for one in refusals_of(objects))
        found = _conclusions_of(objects)
        if not found:
            return
        by_id = {str(getattr(o, "spdxId", None)): o for o in objects}
        annotations = _annotations_of(objects)
        for subject, rels in found.items():
            noted = (by_id.get(subject), annotations.get(subject, ()))
            ours = _concluded_by_pitloom(*noted)
            self._ours.update(
                (id(r), r)
                for r in rels
                if len(r.to) == 1 and _value_of(by_id, r.to[0]) in ours
            )

    def fold(self, survivor: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> None:
        """Note that *obj* folds into *survivor*: one conclusion that two
        documents state is no more Pitloom's than in the one where it is
        least so; and a model for which *obj*'s document refuses one."""
        if id(obj) not in self._ours:
            self._ours.pop(id(survivor), None)
        if id(obj) in self._refusals:
            self._refusals[id(survivor)] = survivor

    def is_ours(self, rel: spdx3.Relationship) -> bool:
        """Whether Pitloom concluded the licence of *rel*, in its document."""
        return id(rel) in self._ours

    def _models_that_differ(
        self, concluded: Mapping[str, Sequence[spdx3.Relationship]]
    ) -> set[str]:
        """The models of *concluded* for which a licence is declared that
        differs from the one Pitloom concluded."""
        by_id = self._exporter.object_set.obj_by_id
        ours = {
            subject: {
                _value_of(by_id, one) for r in rels if self.is_ours(r) for one in r.to
            }
            for subject, rels in concluded.items()
        }
        held = {subject: values for subject, values in ours.items() if values}
        return models_that_differ(self._exporter.object_set.objects, by_id, held)

    def _lines_of_models_left_without(
        self, concluded: Mapping[str, Sequence[spdx3.Relationship]]
    ) -> dict[str, Line]:
        """The models that keep no conclusion of Pitloom's, each with the line
        that says why: a document concludes none, or a licence differs."""
        refused = {str(getattr(one, "spdxId", None)) for one in self._refusals.values()}
        return {
            **dict.fromkeys(refused, CONCLUSION_REFUSED_LINE),
            **dict.fromkeys(
                self._models_that_differ(concluded), CONCLUSION_DROPPED_LINE
            ),
        }

    def drop_superseded(self, roots: Iterable[str] = ()) -> None:
        """Drop from the merged graph each licence Pitloom concluded for an
        element that a conclusion not Pitloom's, of another licence, is
        stated for, or for a model that a licence that differs is declared
        for or that a document concludes none for; and settle the conflict
        records of each that has one.
        *roots*: the elements the finished document is to root, which stay."""
        objects = self._exporter.object_set.objects
        by_id = self._exporter.object_set.obj_by_id
        ours = self._ours.keys()
        annotations = _annotations_of(objects) if ours else {}
        removed: set[spdx3.SHACLObject] = set()
        dropped: list[spdx3.Relationship] = []
        concluded = _conclusions_of(objects)
        without = self._lines_of_models_left_without(concluded)
        none_left: set[str] = set()
        for subject, rels in concluded.items():
            values = {
                id(r): tuple(sorted(_value_of(by_id, t) for t in r.to)) for r in rels
            }
            stated = {values[id(r)] for r in rels if id(r) not in ours}
            mine = [r for r in rels if id(r) in ours and values[id(r)] not in stated]
            lost = {values[id(r)] for r in mine}
            if stated and mine:
                say_conclusion_replaced(
                    log, spdx_id=subject, kept=_shown(stated), dropped=_shown(lost)
                )
            elif mine and subject in without:
                emit(
                    log,
                    LICENSE_FRAGMENT_CONFLICT,
                    logging.WARNING,
                    line=without[subject],
                    spdx_id=subject,
                    dropped=_shown(lost),
                )
                none_left.add(subject)
            else:
                continue
            removed |= _drop_entries(
                by_id.get(subject),
                annotations.get(subject, ()),
                {one for value in lost for one in value},
            )
            dropped += mine
        self.left_with_none = none_left
        if dropped:
            removed |= _without_orphans(objects, dropped, roots)
        removed |= self.records.settle(objects - removed, concluded.keys() - none_left)
        if removed:
            objects.difference_update(removed)
            self._exporter.object_set.create_index()
