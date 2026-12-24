# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A value Pitloom generated for a base model, which a fragment replaces.

A base ``ai_AIPackage`` (the project SBOM a project build, the Hatchling hook
or ``embed-wheel --project-dir`` merges into) may carry a value Pitloom made
from the model file's own format, not read from it: the description of a
CRFsuite model built from its labels, the domain of a fastText model derived
from its type. Its provenance says so, by the technique of its claim
(``label-summary``, ``format-implied``). A fragment's different value for that
property replaces it, with one ``INFO:`` per property, and the property's
provenance is dropped, with that of a fragment that restated the generated
value: it says nothing of the value kept. Any other conflict is the plain
field merge: the base's value is kept and the fragment's dropped with a
``fragment-conflict`` warning.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller),
:mod:`pitloom.assemble.spdx3._fragments_model_names` (the same for a name) and
:mod:`pitloom.assemble.spdx3._fragments_props` (field merging).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_equal import same_json
from pitloom.assemble.spdx3._fragments_model_names import ModelNames
from pitloom.assemble.spdx3._fragments_props import (
    _differs,
    _is_empty,
    merge_value,
)
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._provenance_comment import read_provenance_comment_line
from pitloom.assemble.spdx3.provenance import annotation_fields_statement
from pitloom.core.claim import ParsedClaim
from pitloom.core.claim.technique_names import GENERATED_TECHNIQUES
from pitloom.core.provenance import (
    PROVENANCE_PROPERTY_FIELDS,
)
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.messages.fragment_merges import (
    say_generated_value_replaced,
)

log = logging.getLogger(__name__)


def _comment_methods(comment: str | None) -> dict[str, str | None]:
    """How each field of the provenance lines in *comment* got its value:
    the ``Technique`` of a claim string, ``None`` for a claim without one
    and for an entry of today's form (none says a value was generated)."""
    methods: dict[str, str | None] = {}
    for line in (comment or "").split("\n"):
        found = read_provenance_comment_line(line)
        if found is None:
            continue
        for part in found.parts:
            name, sep, source = part.partition(": ")
            if sep:
                methods[name] = _technique(found.entry(source))
    return methods


def _technique(entry: str | ParsedClaim) -> str | None:
    """The technique of *entry*, a claim as read; ``None`` for one without
    and for an entry of today's form."""
    if isinstance(entry, ParsedClaim):
        return entry.claim.technique
    return None


def _annotation_methods(annotation: spdx3.Annotation) -> dict[str, str | None]:
    """How each field a Pitloom ``fields`` provenance statement of
    *annotation* names got its value (its claim's ``Technique``), for
    either version; empty for any other annotation."""
    parsed = annotation_fields_statement(annotation)
    return {} if parsed is None else parsed.methods()


def _equivalent(old: object, new: object) -> bool:
    """Whether *new* says what *old* does: the same list in another order, or
    the same JSON text in another spelling."""
    if not _differs(old, new):
        return True
    if isinstance(old, (spdx3.ListProxy, list)) and isinstance(
        new, (spdx3.ListProxy, list)
    ):
        return set(old) == set(new)
    if isinstance(old, str) and isinstance(new, str):
        return same_json(old, new)
    return False


def _align(
    canonical: spdx3.SHACLObject, duplicate: spdx3.SHACLObject, pyname: str
) -> None:
    """Give *duplicate* the value of *pyname* that *canonical* has, so the
    plain field merge that follows finds nothing to union or to warn about."""
    current = getattr(canonical, pyname)
    if isinstance(current, (spdx3.ListProxy, list)):
        current = list(current)
    setattr(duplicate, pyname, current)


def _agreed(sources: list[dict[str, str | None]]) -> dict[str, str | None]:
    """The method of each field when every source that names it agrees that
    it is generated, else ``None`` for it: the sources come from a set, and a
    field they disagree on is read as not generated, in any order."""
    methods: dict[str, str | None] = {}
    for source in sources:
        for name, method in source.items():
            if name not in methods:
                methods[name] = method
            elif method not in GENERATED_TECHNIQUES or methods[name] not in (
                GENERATED_TECHNIQUES
            ):
                methods[name] = None
    return methods


def generated_properties(methods: dict[str, str | None]) -> frozenset[str]:
    """The properties of a model whose provenance *methods* (field -> method)
    are all generated, from :data:`PROVENANCE_PROPERTY_FIELDS`."""
    generated: set[str] = set()
    for pyname, fields in PROVENANCE_PROPERTY_FIELDS.items():
        present = [methods[name] for name in fields if name in methods]
        if present and all(method in GENERATED_TECHNIQUES for method in present):
            generated.add(pyname)
    return frozenset(generated)


# pylint: disable-next=too-few-public-methods
class GeneratedValues:
    """The base models of a merge and the properties Pitloom generated."""

    def __init__(
        self, model_names: ModelNames, base: Iterable[spdx3.SHACLObject]
    ) -> None:
        self._model_names = model_names
        objects = list(base)
        annotations = [o for o in objects if isinstance(o, spdx3.Annotation)]
        self._generated: dict[int, set[str]] = {}
        #: The generated value each replaced property had, by model: a later
        #: fragment that says the same is no new value.
        self._replaced: dict[int, dict[str, object]] = {}
        #: The fragments that restated each property still generated, by
        #: model: their provenance of it goes with the base's.
        self._restated: dict[int, dict[str, list[spdx3.SHACLObject]]] = {}
        for obj in objects:
            if not isinstance(obj, spdx3.ai_AIPackage) or not obj.spdxId:
                continue
            sources = [_comment_methods(obj.comment)]
            sources += [
                _annotation_methods(annotation)
                for annotation in annotations
                if _endpoint_id(annotation.subject) == str(obj.spdxId)
            ]
            properties = generated_properties(_agreed(sources))
            if properties:
                self._generated[id(obj)] = set(properties)

    def replace(
        self, canonical: spdx3.SHACLObject, duplicate: spdx3.SHACLObject
    ) -> list[str]:
        """Give *canonical*, when it is a base model with generated values,
        the value *duplicate* has for each of them that differs, and return
        their properties; :meth:`ModelNames.record` has noted the pair."""
        replaced: list[str] = []
        if not isinstance(canonical, spdx3.ai_AIPackage):
            return replaced
        self._restate(canonical, duplicate)
        properties = self._generated.get(id(canonical))
        if not properties:
            return replaced
        for pyname in sorted(properties):
            new = getattr(duplicate, pyname, None)
            old = getattr(canonical, pyname, None)
            if _is_empty(new):
                continue
            if _equivalent(old, new):  # a respelling: the plain merge sees none
                _align(canonical, duplicate, pyname)
                self._restated.setdefault(id(canonical), {}).setdefault(
                    pyname, []
                ).append(duplicate)
                continue
            if isinstance(new, (spdx3.ListProxy, list, tuple)):
                new = list(new)
            self._replaced.setdefault(id(canonical), {})[pyname] = (
                list(old) if isinstance(old, (spdx3.ListProxy, list)) else old
            )
            setattr(canonical, pyname, new)
            replaced.append(pyname)
            properties.discard(pyname)
            if not _is_empty(old):  # nothing was generated for an empty value
                say_generated_value_replaced(
                    log,
                    spdx_id=require_spdx_id(canonical),
                    prop=pyname,
                    kept=merge_value(new),
                    dropped=merge_value(old),
                )
            restated = self._restated.get(id(canonical), {}).get(pyname, [])
            for fragment in (None, *restated):
                self._drop_provenance(canonical, pyname, fragment)
        return replaced

    def _drop_provenance(
        self,
        canonical: spdx3.SHACLObject,
        pyname: str,
        fragment: spdx3.SHACLObject | None,
    ) -> None:
        """Drop what the base, or *fragment*, says of the fields of *pyname*."""
        for name in sorted(PROVENANCE_PROPERTY_FIELDS[pyname]):
            self._model_names.drop_provenance(canonical, name, fragment)

    def _restate(
        self, canonical: spdx3.ai_AIPackage, duplicate: spdx3.SHACLObject
    ) -> None:
        """Give *duplicate* the value *canonical* now has for a property it
        replaced, where *duplicate* says what was replaced: the plain merge
        that follows then finds nothing to union or to warn about, in any
        order of fragments. Its provenance of the property goes, as the
        base's did."""
        for pyname, old in self._replaced.get(id(canonical), {}).items():
            new = getattr(duplicate, pyname, None)
            if _is_empty(new) or not _equivalent(old, new):
                continue
            _align(canonical, duplicate, pyname)
            self._drop_provenance(canonical, pyname, duplicate)
