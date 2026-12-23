# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence Pitloom concluded that a merged fragment concludes otherwise.

A fragment that gives a package a ``hasConcludedLicense`` states what the
SBOM's author concludes: it stands, and Pitloom's own conclusion of another
licence goes, with its provenance and one ``INFO:``, so that one package
keeps one concluded licence. Pitloom's is the one a ``license_concluded``
provenance entry of the package claims for the ``sbom-tool``; two
conclusions that are both Pitloom's (two of its SBOMs merged) both stay.
The rule reads the merged graph, so the order of the fragments does not
matter.

See also: :mod:`pitloom.extract._license_root` (Pitloom's conclusion) and
:mod:`pitloom.assemble.spdx3._fragments_unify` (the caller).
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Iterable, Sequence

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_model_names import (
    drop_annotation_provenance,
    drop_comment_provenance,
)
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._provenance_comment import read_provenance_comment_line
from pitloom.assemble.spdx3.provenance import annotation_fields_statement
from pitloom.core.claim import SBOM_TOOL, ParsedClaim
from pitloom.core.license_individuals import INDIVIDUAL_BY_REFERENCE
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_root import CONCLUDED_KEY
from pitloom.messages.fragment_merges import say_conclusion_replaced

__all__ = ["drop_superseded_conclusions"]

log = logging.getLogger(__name__)


def _value_of(exporter: Spdx3JsonExporter, target: str | spdx3.Element | None) -> str:
    """The licence *target*, an end of a relationship, is: its expression,
    the name of an individual, else its id."""
    spdx_id = str(_endpoint_id(target))
    if spdx_id in INDIVIDUAL_BY_REFERENCE:
        return INDIVIDUAL_BY_REFERENCE[spdx_id].spdx_name
    element = exporter.object_set.find_by_id(spdx_id)
    return str(getattr(element, "simplelicensing_licenseExpression", None) or spdx_id)


def _values_of(entries: Iterable[object]) -> Counter[str | None]:
    """The licence of each of *entries* that is Pitloom's claim."""
    return Counter(
        entry.claim.value
        for entry in entries
        if isinstance(entry, ParsedClaim) and entry.claim.asserter == SBOM_TOOL
    )


def _concluded_by_pitloom(
    element: spdx3.Element | None, annotations: Iterable[spdx3.Annotation]
) -> Counter[str | None]:
    """The licences Pitloom concluded for *element*, each with how many
    SBOMs say so: the ``license_concluded`` entries of its *annotations*,
    or of its comment (one build can write both)."""
    noted: list[object] = []
    for annotation in annotations:
        parsed = annotation_fields_statement(annotation)
        if parsed is not None:
            noted.append(parsed.entries().get(CONCLUDED_KEY))
    commented: list[object] = []
    start = CONCLUDED_KEY + ": "
    for line in str(getattr(element, "comment", None) or "").split("\n"):
        found = read_provenance_comment_line(line)
        if found is not None:
            parts = (p for p in found.parts if p.startswith(start))
            commented += [found.entry(p[len(start) :]) for p in parts]
    return _values_of(noted) | _values_of(commented)


def _superseded(
    values: dict[str, tuple[str, ...]], ours: Counter[str | None]
) -> set[str]:
    """The relationships of one element that only Pitloom states, when
    another is stated beside them; *values*: the licences each is to, by
    its id; *ours*: :func:`_concluded_by_pitloom`. A licence more of them
    are to than SBOMs of Pitloom's say is a fragment's conclusion too."""
    stated = Counter(values.values())
    mine = {
        rel
        for rel, value in values.items()
        if len(value) == 1 and stated[value] <= ours[value[0]]
    }
    return mine if len(mine) < len(values) else set()


def _drop_entry(
    element: spdx3.Element | None,
    annotations: Sequence[spdx3.Annotation],
    subject: str,
) -> set[spdx3.Annotation]:
    """Drop the ``license_concluded`` entries of *element* (*subject* its
    id) from its *annotations* and its comment; the Annotations left with
    no entry, for the caller to remove."""
    emptied: set[spdx3.Annotation] = set()
    drop_annotation_provenance(annotations, subject, CONCLUDED_KEY, emptied)
    if element is not None and element.comment:
        kept = drop_comment_provenance(element.comment, CONCLUDED_KEY)
        if kept is None:
            del element.comment  # the binding takes no None
        else:
            element.comment = kept
    return emptied


def _by_subject(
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
    exporter: Spdx3JsonExporter, dropped: Sequence[spdx3.Relationship]
) -> set[spdx3.SHACLObject]:
    """*dropped*, the licences only they are to, and the Annotations of
    either."""
    objects = exporter.object_set.objects
    targets = {str(_endpoint_id(t)) for rel in dropped for t in rel.to}
    for obj in objects:
        if isinstance(obj, spdx3.Relationship) and obj not in dropped:
            targets -= {str(_endpoint_id(end)) for end in obj.to}
    ids = targets | {str(rel.spdxId) for rel in dropped}
    return {
        obj
        for obj in objects
        if str(getattr(obj, "spdxId", None)) in ids
        or (isinstance(obj, spdx3.Annotation) and str(_endpoint_id(obj.subject)) in ids)
    }


def _shown(values: Iterable[tuple[str, ...]]) -> str:
    """Each licence of *values* once, in order."""
    return ", ".join(sorted({one for value in values for one in value}))


def drop_superseded_conclusions(exporter: Spdx3JsonExporter) -> None:
    """Drop from *exporter*, once every fragment is merged, each licence
    Pitloom concluded for an element another conclusion is stated for."""
    objects = exporter.object_set.objects
    several = {s: r for s, r in _by_subject(objects).items() if len(r) > 1}
    if not several:
        return
    annotations: dict[str, list[spdx3.Annotation]] = {}
    for obj in objects:
        if isinstance(obj, spdx3.Annotation):
            annotations.setdefault(str(_endpoint_id(obj.subject)), []).append(obj)
    removed: set[spdx3.SHACLObject] = set()
    dropped: list[spdx3.Relationship] = []
    for subject, rels in several.items():
        found = exporter.object_set.find_by_id(subject)
        element = found if isinstance(found, spdx3.Element) else None
        noted = annotations.get(subject, [])
        values = {
            str(r.spdxId): tuple(sorted(_value_of(exporter, t) for t in r.to))
            for r in rels
        }
        mine = _superseded(values, _concluded_by_pitloom(element, noted))
        if not mine:
            continue
        say_conclusion_replaced(
            log,
            spdx_id=subject,
            kept=_shown(v for r, v in values.items() if r not in mine),
            dropped=_shown(values[r] for r in mine),
        )
        removed.update(_drop_entry(element, noted, subject))
        dropped += [r for r in rels if str(r.spdxId) in mine]
    if dropped:
        objects.difference_update(removed | _without_orphans(exporter, dropped))
        exporter.object_set.create_index()
