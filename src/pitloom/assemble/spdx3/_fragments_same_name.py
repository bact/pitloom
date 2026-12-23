# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An enrichment fragment of a model that is one of several of its name.

With no ID registry, ``loom enrich`` names a model by the first id its name
gets (``AIPackage-<name>-1``), whichever of the project's models of that name
the file is: nothing in the fragment tells them apart. What it says of the
model's base models is then left out, not stated of another model.

See also: :mod:`pitloom.assemble.spdx3._fragments_base_stubs` (the join that
runs next) and :func:`~pitloom.assemble.spdx3._document_model._ai_model_identity`
(the id).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_lineage_ids import LINEAGE_ID
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core.model_stub import is_base_model_stub
from pitloom.messages import emit
from pitloom.messages.model_fields_unrecordable import (
    FIELD_NOT_RECORDABLE_MERGE,
    LINEAGE_NOT_RECORDED_LINE,
)

log = logging.getLogger(__name__)

if TYPE_CHECKING:
    from typing import TypeAlias

    _Set: TypeAlias = spdx3.SHACLObjectSet

#: The schema of an enrichment record, of any version: a merge reads the
#: fragments of earlier releases too.
_ENRICHMENT_SCHEMA: Final = ENRICHMENT_SCHEMA_URL.rpartition("/")[0] + "/"

#: An id minted for a name; the ``AIPackage-1`` a registry makes is none.
_NAMED_ID: Final = re.compile(r"(.*#AIPackage-.+)-([0-9]+)")


def drop_unsettled_lineage(held: _Set, fragments: Sequence[_Set]) -> None:
    """Take out of each of *fragments* what an enrichment states of the base
    models of a model that is one of several of its name in *held* and
    *fragments*, with one ``WARNING:`` for each such model."""
    models = {
        str(o.spdxId): str(o.name)
        for part in (held, *fragments)
        for o in part.objects
        if isinstance(o, spdx3.ai_AIPackage) and not is_base_model_stub(o)
    }
    ids = [m.groups() for m in map(_NAMED_ID.fullmatch, sorted(models)) if m]
    several = {f"{stem}-1" for stem, number in ids if number != "1"}
    unsettled = sorted(several & models.keys())
    dropped = [m for part in fragments for m in unsettled if _drop(part, m)]
    for model_id in dict.fromkeys(dropped):
        emit(
            log,
            FIELD_NOT_RECORDABLE_MERGE,
            logging.WARNING,
            line=LINEAGE_NOT_RECORDED_LINE,
            spdx_id=model_id,
            name=models[model_id],
        )


def _drop(part: _Set, model_id: str) -> bool:
    """Take out of *part*, when it holds an enrichment of the model
    *model_id* and not that model, the relationships the enrichment drew
    between the model and its base models' stubs, every statement about one,
    and what only those relationships name; whether there were any."""
    if part.find_by_id(model_id) is not None or not any(
        isinstance(note, spdx3.Annotation)
        and _endpoint_id(note.subject) == model_id
        and _ENRICHMENT_SCHEMA in str(note.statement)
        for note in part.objects
    ):
        return False
    new = {o for o in part.objects if _is_lineage(o, model_id)}
    gone = _with_statements_about(part, new)
    collections = [o for o in part.objects if isinstance(o, spdx3.ElementCollection)]
    while new:
        rest = part.objects - gone - set(collections)
        named = {child for o in rest for child in o.iter_objects()}
        new = {child for o in new for child in o.iter_objects()} - named - gone
        gone |= new
    part.objects -= gone
    for held in collections:
        held.element = [e for e in held.element if e not in gone]
        held.rootElement = [e for e in held.rootElement if e not in gone]
    part.create_index()
    return bool(gone)


def _with_statements_about(
    part: _Set, elements: set[spdx3.SHACLObject]
) -> set[spdx3.SHACLObject]:
    """*elements*, and each annotation and relationship of *part* that is
    about one of them, or about such a statement in turn. A relationship to
    others as well keeps those ends."""
    gone, size = set(elements), -1
    while len(gone) != size:
        size = len(gone)
        for obj in part.objects - gone:
            if isinstance(obj, spdx3.Annotation) and obj.subject in gone:
                gone.add(obj)
            elif isinstance(obj, spdx3.Relationship):
                ends = [end for end in obj.to if end not in gone]
                if obj.from_ in gone or not ends:
                    gone.add(obj)
                elif len(ends) != len(obj.to):
                    obj.to = ends
    return gone


def _is_lineage(obj: spdx3.SHACLObject, model_id: str) -> bool:
    """Whether *obj* is a relationship an enrichment drew (by its id) between
    the model *model_id* and base models' stubs."""
    if not isinstance(obj, spdx3.Relationship) or (
        f"#{LINEAGE_ID}-" not in str(obj.spdxId)
    ):
        return False
    ends = [end for end in (obj.from_, *obj.to) if _endpoint_id(end) != model_id]
    return len(ends) <= len(obj.to) and all(
        isinstance(end, spdx3.ai_AIPackage) and is_base_model_stub(end) for end in ends
    )
