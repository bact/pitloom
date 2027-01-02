# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences a merge declares for a model, beside the one that Pitloom
concluded in one of its documents: a fragment, such as that of ``loom
enrich``, may declare one that differs, and then none is concluded, as where
one run reads both. Another document, Pitloom's of the model with its licence
files, may have concluded none of the same licence and say why
(:func:`refusals_of`): then none is concluded either.

See also: :mod:`pitloom.assemble.spdx3._fragments_concluded` (the caller) and
:mod:`pitloom.extract._model_licence_conflict` (which licences differ).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._license_elements import license_key
from pitloom.assemble.spdx3._license_record import licence_statement
from pitloom.assemble.spdx3._provenance_comment import read_source_outcome_line
from pitloom.assemble.spdx3.provenance import annotation_fields_statement
from pitloom.core import claim as cm
from pitloom.core.license_individuals import INDIVIDUAL_BY_REFERENCE
from pitloom.export.spdx3_json import is_text_wrapper
from pitloom.extract._model_licence_conflict import differing_licences, leaves_open

__all__ = ["models_that_differ", "refusals_of"]


def _text_ids(element: spdx3.simplelicensing_LicenseExpression) -> list[str]:
    """The id of each text that *element*, a wrapper of one, stands for: a
    document of another tool may map its reference twice, or to no value."""
    ids = [
        str(entry.value)
        for entry in element.simplelicensing_customIdToUri
        if isinstance(entry, spdx3.DictionaryEntry)
        and entry.key == element.simplelicensing_licenseExpression
        and entry.value
    ]
    return list(dict.fromkeys(ids))


def _one_stated(by_id: Mapping[str, spdx3.SHACLObject], spdx_id: str) -> str:
    """The licence of the element *spdx_id*: its expression or its text
    (``""`` when empty), else *spdx_id*."""
    element = by_id.get(spdx_id)
    if isinstance(
        element,
        (
            spdx3.simplelicensing_LicenseExpression,
            spdx3.simplelicensing_SimpleLicensingText,
        ),
    ):
        return license_key(element)[1]
    return spdx_id


def element_licences(by_id: Mapping[str, spdx3.SHACLObject], spdx_id: str) -> list[str]:
    """The licences that the element *spdx_id* states: an expression, the name
    of an individual, or each text its reference stands for. One that cannot be
    read (a text or an element in no document, another class) is its id: a
    licence is stated, and nothing shows that it agrees."""
    if spdx_id in INDIVIDUAL_BY_REFERENCE:
        return [INDIVIDUAL_BY_REFERENCE[spdx_id].spdx_name]
    element = by_id.get(spdx_id)
    ids = [spdx_id]
    if isinstance(element, spdx3.simplelicensing_LicenseExpression):
        if is_text_wrapper(element):
            texts = _text_ids(element)
            if not texts:
                return [spdx_id]
            ids = texts
    return [text for one in ids if (text := _one_stated(by_id, one))]


def _outcomes_of(
    model: spdx3.ai_AIPackage, notes: Iterable[spdx3.Annotation]
) -> Iterator[cm.SourceOutcome]:
    """The source outcomes that the provenance of *model* states, in its *notes*
    or in its comment."""
    said: list[str] = []
    for note in notes:
        fields = annotation_fields_statement(note)
        found = fields.statement.get(cm.SOURCE_OUTCOME_KEY) if fields else None
        said += map(str, found or ())
    for line in str(model.comment or "").split("\n"):
        text = read_source_outcome_line(line)
        said += [] if text is None else [text]
    for text in said:
        outcome = cm.parse_outcome_string(text).outcome
        if outcome is not None:
            yield outcome


def _refuses(
    model: spdx3.ai_AIPackage, notes: Sequence[spdx3.Annotation], *, declares: bool
) -> bool:
    """Whether the provenance of *model*, which has no concluded licence, says
    why: in Pitloom's conflict record of the licence, one of its *notes*, or by the
    outcome of a licence file (:func:`leaves_open`)."""
    records = (licence_statement(note.statement) for note in notes)
    if any(record is not None and "no_conclusion" in record for record in records):
        return True
    return any(
        leaves_open(one, declares=declares) for one in _outcomes_of(model, notes)
    )


def refusals_of(objects: Iterable[spdx3.SHACLObject]) -> list[spdx3.ai_AIPackage]:
    """The models of *objects*, one document's, for which it concludes no licence
    and says why (:func:`_refuses`)."""
    held: dict[str, set[str]] = {}
    models: list[spdx3.ai_AIPackage] = []
    notes: dict[str, list[spdx3.Annotation]] = {}
    for one in objects:
        if isinstance(one, spdx3.ai_AIPackage):
            models.append(one)
        elif isinstance(one, spdx3.Annotation):
            notes.setdefault(str(_endpoint_id(one.subject)), []).append(one)
        elif isinstance(one, spdx3.Relationship):
            held.setdefault(str(one.relationshipType), set()).add(
                str(_endpoint_id(one.from_))
            )
    declared = held.get(spdx3.RelationshipType.hasDeclaredLicense, set())
    concluded = held.get(spdx3.RelationshipType.hasConcludedLicense, set())
    return [
        model
        for model in models
        if (own := str(model.spdxId)) not in concluded
        and _refuses(model, notes.get(own, ()), declares=own in declared)
    ]


def models_that_differ(
    objects: Iterable[spdx3.SHACLObject],
    by_id: Mapping[str, spdx3.SHACLObject],
    concluded: Mapping[str, Collection[str]],
) -> set[str]:
    """The ids of the models of *concluded* (the licences that Pitloom
    concluded for each element) for which *objects* declare a licence that
    differs from it, or that cannot be read."""
    models = {i for i in concluded if isinstance(by_id.get(i), spdx3.ai_AIPackage)}
    found: set[str] = set()
    for rel in objects:
        if (
            isinstance(rel, spdx3.Relationship)
            and rel.relationshipType == spdx3.RelationshipType.hasDeclaredLicense
            and (subject := str(_endpoint_id(rel.from_))) in models
        ):
            to = [str(_endpoint_id(one)) for one in rel.to]
            stated = [text for one in to for text in element_licences(by_id, one)]
            if differing_licences([*concluded[subject]], stated):
                found.add(subject)
    return found
