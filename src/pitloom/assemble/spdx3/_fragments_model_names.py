# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The name of a base document's AI model that fragments re-declare.

A fragment ``ai_AIPackage`` that folds into one of the base document's
(the project SBOM a project build, the Hatchling hook or ``embed-wheel
--project-dir`` merges into) names the model as the user declared it
(``loom.set_model(name, path=...)``); the base names it from its file. When
every such fragment gives one name, that name is kept, with one ``INFO:``,
and the base's provenance for its own name is dropped. Fragments giving two
names keep the base's, with the usual ``fragment-conflict`` warning per
other name. A fold into an element a fragment added (``loom merge`` has no
base model) and every other field are plain field merges.

The same pass drops the provenance of a field that a fragment's value
replaced (:mod:`pitloom.assemble.spdx3._fragments_generated` records which):
the base's, and that of a fragment that restated the base's value. It
rebuilds the model's comment from the base's and the fragments' own.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller),
:mod:`pitloom.assemble.spdx3._fragments_generated` (generated values) and
:mod:`pitloom.assemble.spdx3._fragments_props` (field merging).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_props import (
    _differs,
    _finish_parameter_count_note,
    _is_empty,
    _merge_comment,
    _merge_scalar,
    _paths_suffix_match,
)
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._provenance_comment import read_provenance_comment_line
from pitloom.assemble.spdx3._provenance_encoders import fields_statement_key
from pitloom.assemble.spdx3.provenance import annotation_fields_statement
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import ClaimText, ParsedClaim, parse_claim_string
from pitloom.core.evidence import EVIDENCE_KEY, LEVEL_BASIS, readable_basis
from pitloom.core.model_parameters import with_parameter_count_note
from pitloom.core.provenance import (
    escape_provenance_comment_part,
    parse_provenance_value,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.messages.fragment_merges import (
    say_model_name_replaced,
)

if TYPE_CHECKING:
    from pitloom.assemble.spdx3._fragments_conflicts import MergeConflicts

log = logging.getLogger(__name__)

_NAME = "name"
_SKIP_NAME = frozenset({_NAME})


class _Told(NamedTuple):
    """What a fragment states in one Annotation: *held*, the Annotation of
    the merged document (the fragment's own, or the one it folded into),
    and the *fields* the fragment's own names (as
    :func:`~pitloom.assemble.spdx3._provenance_encoders.fields_statement_key`
    writes them)."""

    held: spdx3.Annotation
    fields: frozenset[str]


@dataclass
class _Fold:
    """A fragment model folded into a base model."""

    fragment: spdx3.ai_AIPackage
    #: Its comment (count note dropped).
    comment: str | None
    #: The Annotations its fragment brought of it, and those naming the base
    #: model by id.
    annotations: list[_Told]
    #: Provenance fields of its own to drop (it restated a value of the base
    #: that another fragment's value replaced), in the order given.
    dropped: dict[str, None] = field(default_factory=dict)


@dataclass
class _BaseModel:
    """A base model and what the fragments folding into it said."""

    package: spdx3.ai_AIPackage
    #: The base's own name and comment (count note dropped), before any fold.
    name: str
    comment: str | None
    #: Every fragment name, in fold order, once each.
    names: dict[str, None] = field(default_factory=dict)
    #: Every fragment model folded into it, in fold order.
    folds: list[_Fold] = field(default_factory=list)
    #: Provenance fields of the base to drop (a fragment's value replaces
    #: what they say), in the order given.
    dropped: dict[str, None] = field(default_factory=dict)


def _at_level(entry: object, evidence: str | None) -> bool:
    """True when *evidence* is ``None`` (any entry) or the provenance
    *entry* is at that level. Today's form (a version 1 ``fields`` value,
    or a comment entry's source text) states it as its ``Evidence:``; a
    claim (a :class:`~pitloom.core.claim.ClaimText`, or a claim string a
    comment line of that form gave, parsed) as its ``Basis``
    (:data:`~pitloom.core.evidence.LEVEL_BASIS`). A claim string that
    cannot be read whole is at no level."""
    if evidence is None:
        return True
    if isinstance(entry, ClaimText):
        entry = parse_claim_string(entry, field="")
    if isinstance(entry, ParsedClaim):
        basis = readable_basis(entry)
        return basis is not None and basis == LEVEL_BASIS.get(evidence)
    if isinstance(entry, str):
        entry = parse_provenance_value(entry)
    return isinstance(entry, dict) and entry.get(EVIDENCE_KEY) == evidence


def drop_comment_provenance(
    comment: str | None, field_name: str, *, evidence: str | None = None
) -> str | None:
    """*comment* less *field_name*'s entry in each provenance line of either
    form (read by
    :func:`~pitloom.assemble.spdx3._provenance_comment.read_provenance_comment_line`;
    the writer's escaping keeps ``"; "`` a separator), only one of
    *evidence* when given; a line left empty goes."""
    entry = escape_provenance_comment_part(field_name, field=True) + ": "
    lines: list[str] = []
    for line in (comment or "").split("\n"):
        found = read_provenance_comment_line(line)
        if found is not None:
            kept = [
                part
                for part in found.parts
                if not (
                    part.startswith(entry)
                    and _at_level(found.entry(part[len(entry) :]), evidence)
                )
            ]
            if not kept:
                continue
            line = found.with_parts(kept)
        lines.append(line)
    return "\n".join(lines) or None


def _drop_annotation_field(
    annotation: spdx3.Annotation, field_name: str, evidence: str | None = None
) -> spdx3.Annotation | None:
    """*annotation* less *field_name* when it is a ``fields`` provenance
    statement naming it (at *evidence*, when given); ``None`` when nothing
    is left of it."""
    parsed = annotation_fields_statement(annotation)
    key = fields_statement_key(field_name)
    entries = {} if parsed is None else parsed.entries()
    if parsed is None or key not in entries or not _at_level(entries[key], evidence):
        return annotation
    if parsed.drop(key):
        return None
    annotation.statement = canonical_json(parsed.statement)
    return annotation


def drop_annotation_provenance(
    annotations: Iterable[spdx3.Annotation],
    spdx_id: str,
    field_name: str,
    emptied: set[spdx3.Annotation],
    *,
    evidence: str | None = None,
) -> bool:
    """Drop *field_name*'s provenance (only one of *evidence* when given)
    from those of *annotations* that are ``fields`` provenance Annotations
    of *spdx_id*; an Annotation left with no field joins *emptied*, for
    :func:`remove_annotations` to take out once. True when any entry was
    dropped."""
    dropped = False
    for annotation in annotations:
        if _endpoint_id(annotation.subject) != spdx_id or annotation in emptied:
            continue
        statement = annotation.statement
        if _drop_annotation_field(annotation, field_name, evidence) is None:
            emptied.add(annotation)
        elif annotation.statement == statement:
            continue
        dropped = True
    return dropped


def remove_annotations(
    exporter: Spdx3JsonExporter, emptied: set[spdx3.Annotation]
) -> None:
    """Take *emptied* out of *exporter*'s object set, reindexing it once
    (a reindex reads every object)."""
    if emptied:
        object_set = exporter.object_set
        object_set.objects.difference_update(emptied)
        object_set.create_index()


class ModelNames:
    """The base models of a merge and the names fragments give them."""

    def __init__(
        self, exporter: Spdx3JsonExporter, base: Iterable[spdx3.SHACLObject]
    ) -> None:
        self._exporter = exporter
        self._models: dict[int, _BaseModel] = {}
        self._annotations: list[spdx3.Annotation] = []
        #: The open fragment's Annotations: by the id of the fragment
        #: element each is of, and those of an element not in the fragment.
        self._own_annotations: dict[str, list[_Told]] = {}
        self._other_annotations: list[tuple[spdx3.Annotation, _Told]] = []
        #: The base models (object ids) the open fragment has a fold into.
        self._folded: set[int] = set()
        #: Both of the above, of every fragment.
        self._others: list[tuple[list[tuple[spdx3.Annotation, _Told]], set[int]]] = []
        for obj in base:
            if isinstance(obj, spdx3.Annotation):
                self._annotations.append(obj)
            elif isinstance(obj, spdx3.ai_AIPackage) and obj.spdxId:
                self._models[id(obj)] = _BaseModel(
                    obj,
                    "" if _is_empty(obj.name) else str(obj.name),
                    with_parameter_count_note(obj.comment, False),
                )

    def open_fragment(
        self,
        kept: Iterable[spdx3.SHACLObject],
        fragment_ids: set[str],
        folds: Iterable[tuple[spdx3.SHACLObject, spdx3.SHACLObject]],
    ) -> None:
        """Take the Annotations among *kept*, the elements a fragment adds,
        and those among *folds*, (survivor, fragment element) pairs, as
        those of the folds :meth:`record` notes next. Call it while each
        subject is still the fragment's own (an id of *fragment_ids*, before
        it becomes the surviving element's): two fragment models folding into
        one base model then keep their Annotations apart. An Annotation
        naming a base model by the base's id is of each of the fragment's
        folds into that model: with two or more it cannot be told whose it
        is, and a claim in it goes only when each of them restated the value
        replaced, so a stale one may survive. A fragment with no fold into
        the model it names restates no value: its claims stay."""
        self._own_annotations = {}
        self._other_annotations = []
        self._folded = set()
        self._others.append((self._other_annotations, self._folded))
        for held, obj in (*((obj, obj) for obj in kept), *folds):
            if not (
                isinstance(held, spdx3.Annotation) and isinstance(obj, spdx3.Annotation)
            ):
                continue
            parsed = annotation_fields_statement(obj)
            told = _Told(held, frozenset(() if parsed is None else parsed.entries()))
            subject = _endpoint_id(obj.subject)
            if subject in fragment_ids:
                self._own_annotations.setdefault(str(subject), []).append(told)
            else:
                self._other_annotations.append((obj, told))

    def record(
        self, canonical: spdx3.SHACLObject, duplicate: spdx3.SHACLObject
    ) -> frozenset[str]:
        """Note *duplicate*'s name, comment and Annotations when *canonical*
        is a base model; return the fields the fold must leave to
        :meth:`finish`."""
        model = self._models.get(id(canonical))
        if model is None or not isinstance(duplicate, spdx3.ai_AIPackage):
            return frozenset()
        self._folded.add(id(canonical))
        spdx_id = require_spdx_id(model.package)
        annotations = list(self._own_annotations.get(require_spdx_id(duplicate), ()))
        annotations += (  # of the base model, by an id the fragment has not
            told
            for annotation, told in self._other_annotations
            if _endpoint_id(annotation.subject) == spdx_id
        )
        model.folds.append(
            _Fold(
                duplicate,
                with_parameter_count_note(duplicate.comment, False),
                annotations,
            )
        )
        if not model.name:  # a base model with no name takes the fragment's
            return frozenset()
        if not _is_empty(duplicate.name):
            model.names.setdefault(str(duplicate.name))
        return _SKIP_NAME

    def drop_provenance(
        self,
        package: spdx3.SHACLObject,
        field_name: str,
        fragment: spdx3.SHACLObject | None = None,
    ) -> None:
        """Have :meth:`finish` drop the provenance of *field_name* from
        *package* when it is a base model: the base's own, or with *fragment*
        (a model :meth:`record` noted) what that fragment's comment and
        Annotations say. Any other fragment's are never touched."""
        model = self._models.get(id(package))
        if model is None:
            return
        if fragment is None:
            model.dropped.setdefault(field_name)
            return
        for fold in model.folds:
            if fold.fragment is fragment:
                fold.dropped.setdefault(field_name)

    def finish(self, conflicts: MergeConflicts) -> None:
        """Settle every base model's name and provenance, after the last
        fragment; *conflicts* is told of each name dropped."""
        models = (m for m in self._models.values() if m.names or m.dropped)
        emptied: set[spdx3.Annotation] = set()
        for model in sorted(models, key=lambda m: require_spdx_id(m.package)):
            fields = list(model.dropped)
            names = list(model.names)
            if len(names) == 1 and _renames(model.name, names[0]):
                self._rename(model, names[0])
                fields.append(_NAME)
            else:
                firsts: dict[str | None, _Fold] = {}
                for one in model.folds:
                    firsts.setdefault(one.fragment.name, one)
                for name in sorted(names):  # today's field merge, in a fixed order
                    fold = conflicts.again(model.package, firsts[name].fragment)
                    _merge_scalar(model.package, _NAME, model.package.name, name, fold)
            if fields:
                self._drop_provenance(model, fields, emptied)
        remove_annotations(self._exporter, emptied)

    def _rename(self, model: _BaseModel, name: str) -> None:
        package = model.package
        say_model_name_replaced(
            log,
            spdx_id=require_spdx_id(package),
            kept=name,
            dropped=model.name,
        )
        package.name = name

    def _drop_provenance(
        self, model: _BaseModel, fields: list[str], emptied: set[spdx3.Annotation]
    ) -> None:
        """Rebuild the comment of *model* from the base comment without the
        provenance of *fields* and from the fragments' comments in fold order,
        each without the fields that fragment is to drop, and drop the same
        from the base's and the fragments' Annotations (one left with none
        joins *emptied*), less what another fragment states in the same
        Annotation (:meth:`_stated`)."""
        package = model.package
        spdx_id = require_spdx_id(package)
        comment = model.comment
        for field_name in fields:
            comment = drop_comment_provenance(comment, field_name)
        if comment is None:
            del package.comment  # the binding takes no None
        else:
            package.comment = comment
        for fold in model.folds:
            comment = fold.comment
            for field_name in fold.dropped:
                comment = drop_comment_provenance(comment, field_name)
                stated = self._stated(model, field_name)
                drop_annotation_provenance(
                    (t.held for t in fold.annotations if id(t.held) not in stated),
                    spdx_id,
                    field_name,
                    emptied,
                )
            _merge_comment(package, package.comment, comment)
        _finish_parameter_count_note(package)
        for field_name in fields:
            stated = self._stated(model, field_name)
            drop_annotation_provenance(
                (a for a in self._annotations if id(a) not in stated),
                spdx_id,
                field_name,
                emptied,
            )

    def _stated(self, model: _BaseModel, field_name: str) -> set[int]:
        """The object ids of the Annotations in which a fragment states
        *field_name* and keeps it, as its comment does: it did not restate
        the value of *model* replaced, having no fold into it or another
        value."""
        told: list[_Told] = []
        for others, folded in self._others:
            if id(model.package) not in folded:
                told += (one for _, one in others)
        for fold in model.folds:
            if field_name not in fold.dropped:
                told += fold.annotations
        key = fields_statement_key(field_name)
        return {id(one.held) for one in told if key in one.fields}


def _renames(base_name: str, fragment_name: str) -> bool:
    """True when *fragment_name* replaces *base_name*: a different name,
    not the same path at another depth."""
    return _differs(base_name, fragment_name) and not _paths_suffix_match(
        base_name, fragment_name
    )
