# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The run record: one Annotation on the ``SpdxDocument`` that states what
was in force during the run (``setting``) and what an entry that is not
written means (``default``), in every SBOM, at every detail level.

Its statement is a ``run/1`` statement of its own (never a ``fields``
one): ``{"schema": ..., "kind": "run", "setting": {...}, "default":
{...}, "scope": {...}}``, written as canonical JSON, so ``setting`` is an
object in the order of RFC 8785; with ``"asked": {...}`` only when the
SBOM differs from what was asked for (the address, and the version or
revision asked for).

A default is a claim with no source, for one field: ``verified_using`` (a
hash Pitloom measured), ``package_url`` and ``extra_data.hf.url`` (an
identifier Pitloom composed: a Package URL, and a Hub model's page).

Every record states its scope (``namespace``, ``element``): a default
reaches only the elements of the run that wrote it, of the kinds it
applies to. A merge keeps that true
(:mod:`pitloom.assemble.spdx3._run_record_merge`).

See also: :mod:`pitloom.core.run_settings` (the settings and their names)
and :mod:`pitloom.assemble.spdx3.provenance` (the other statements).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any, Final, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.annotation_id import annotation_id
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import (
    DERIVED,
    INFERRED,
    MEASURED,
    RUN_KIND,
    RUN_SCHEMA,
    SBOM_TOOL,
    SYNTHESIZED,
    TECHNIQUE_CONTENT_HASH,
    Basis,
    Claim,
    MethodClass,
    claim_record,
)
from pitloom.core.claim.technique_names import TECHNIQUE_IDENTIFIER_COMPOSITION
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.internal_error import reraise_internal
from pitloom.core.run_settings import RunSettings
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = [
    "APPLIES_TO_TYPES",
    "DEFAULTS",
    "HASH_DEFAULT_APPLIES_TO",
    "HASH_DEFAULT_KINDS",
    "HUB_URL_FIELD",
    "PACKAGE_URL_FIELD",
    "SCOPE_KEY",
    "add_run_record",
    "composed_claim",
    "default_kinds",
    "default_record",
    "hash_default",
    "run_record_statement",
    "run_statement",
    "scope_of",
    "under",
]

#: The element types the hash default holds for (flip.md O-13, O-16): a
#: file and a model, not a package (a package's hash has no entry until
#: the dependencies step); sorted.
HASH_DEFAULT_APPLIES_TO: Final[tuple[str, ...]] = ("file", "model")
_APPLIES_TO: Final = "applies_to"
_ASKED: Final = "asked"
#: The SPDX 3 class each word of ``applies_to`` names (the user page's
#: table): only an element of the class a default names is in a scope.
APPLIES_TO_TYPES: Final[Mapping[str, str]] = {
    "dataset": "dataset_DatasetPackage",
    "file": "software_File",
    "model": "ai_AIPackage",
    "package": "software_Package",
}
#: The SPDX 3 class names of :data:`HASH_DEFAULT_APPLIES_TO`.
HASH_DEFAULT_KINDS: Final = frozenset(
    APPLIES_TO_TYPES[word] for word in HASH_DEFAULT_APPLIES_TO
)
#: The key of a run record's scope.
SCOPE_KEY: Final = "scope"
#: The field of an element's Package URL.
PACKAGE_URL_FIELD: Final = "package_url"
#: The field of a Hub model's page URL, composed from its id.
HUB_URL_FIELD: Final = "extra_data.hf.url"


class _Default(NamedTuple):
    method: MethodClass
    technique: str
    basis: Basis
    applies_to: tuple[str, ...]


def _composed(*applies_to: str) -> _Default:
    return _Default(SYNTHESIZED, TECHNIQUE_IDENTIFIER_COMPOSITION, INFERRED, applies_to)


#: Each field a default is written for: its facets and the words of
#: ``applies_to`` it may name (sorted); the asserter is ``sbom-tool``.
DEFAULTS: Final[Mapping[str, _Default]] = {
    HUB_URL_FIELD: _composed("model"),
    PACKAGE_URL_FIELD: _composed("dataset", "model", "package"),
    VERIFIED_USING_FIELD: _Default(
        DERIVED, TECHNIQUE_CONTENT_HASH, MEASURED, HASH_DEFAULT_APPLIES_TO
    ),
}


def composed_claim(field: str, value: str | None = None) -> Claim:
    """The claim of *field* as its default states it, with no source; *value*,
    the value it is about (an entry a merge writes out)."""
    default = DEFAULTS[field]
    return Claim(
        field=field,
        asserter=SBOM_TOOL,
        method=default.method,
        technique=default.technique,
        basis=default.basis,
        value=value,
    )


def default_record(field: str) -> dict[str, Any]:
    """The default of *field*: what a value with no entry of its own is, for
    the element types of ``applies_to``; a record with no source. It meets
    :func:`pitloom.core.claim.default_problems` (held by
    ``tests/assemble/test_run_record.py::test_the_default_is_a_claim_with_no_source``).
    """
    record: dict[str, Any] = dict(claim_record(composed_claim(field)))
    record[_APPLIES_TO] = list(DEFAULTS[field].applies_to)
    return record


def hash_default() -> dict[str, Any]:
    """:func:`default_record` of ``verified_using``: a hash with no entry of
    its own was measured by Pitloom from the bytes."""
    return default_record(VERIFIED_USING_FIELD)


def run_statement(
    settings: RunSettings,
    scope: Mapping[str, Any] | None = None,
    asked: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """The ``run/1`` statement of a run with *settings*, reaching the
    elements of *scope* (``namespace``, ``element``; an empty one reaches
    nothing; no key when not given, as a statement for a test only: every
    record written carries one, O-18). *asked*: what was asked for and not
    written (``target``, and ``version`` or ``revision``); no key for
    ``None`` or an empty one."""
    statement: dict[str, Any] = {
        "schema": RUN_SCHEMA,
        "kind": RUN_KIND,
        "setting": settings.written(),
        "default": {field: default_record(field) for field in sorted(DEFAULTS)},
    }
    if scope is not None:
        statement[SCOPE_KEY] = dict(scope)
    if asked:
        statement[_ASKED] = dict(asked)
    return statement


# One value per part of the Annotation.
# pylint: disable-next=too-many-arguments
def add_run_record(
    exporter: Spdx3JsonExporter,
    document_id: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    settings: RunSettings,
    *,
    asked: Mapping[str, str] | None = None,
) -> spdx3.Annotation:
    """Add the run record of a run with *settings* to *exporter*, on the
    ``SpdxDocument`` *document_id*: after every other Annotation of the
    build, under its own id prefix. Its scope
    is the run's: the document's namespace, and by id each element of
    *exporter* outside it (a registry's id), so a merge cannot stretch its
    defaults over another run's elements. Only elements of the kinds a
    default applies to are named (no default reaches any other). *asked*:
    as :func:`run_statement`."""
    kinds = {APPLIES_TO_TYPES[w] for d in DEFAULTS.values() for w in d.applies_to}
    run_ids = {
        str(o.spdxId)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Element) and o.spdxId and type(o).__name__ in kinds
    }
    scope = scope_of(document_id, run_ids, run_ids)
    annotation = spdx3.Annotation(
        spdxId=annotation_id(RUN_KIND, doc_name, doc_uuid),
        creationInfo=creation_info,
        annotationType=spdx3.AnnotationType.other,
        contentType="application/json",
        subject=document_id,
        statement=canonical_json(run_statement(settings, scope, asked)),
    )
    exporter.add_annotation(annotation)
    return annotation


def run_record_statement(annotation: spdx3.Annotation) -> dict[str, Any] | None:
    """The ``run/1`` statement of *annotation*, else ``None``."""
    try:
        statement = json.loads(annotation.statement or "")
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    if isinstance(statement, dict) and statement.get("schema") == RUN_SCHEMA:
        return statement
    return None


def under(spdx_id: str, namespace: str) -> bool:
    """Whether *spdx_id* is the document *namespace* or an id in it."""
    return spdx_id == namespace or spdx_id.startswith(namespace + "#")


def scope_of(namespace: str, run_ids: set[str], all_ids: set[str]) -> dict[str, Any]:
    """The scope of a run whose elements in the document are *run_ids*:
    its *namespace* when every element under it is the run's (RR-4), and
    the run's elements outside it by id; with no namespace, every element
    of the run by id. A key with nothing to say is left out."""
    inside = {i for i in run_ids if under(i, namespace)}
    others = {i for i in all_ids - run_ids if under(i, namespace)}
    scope: dict[str, Any] = {}
    listed = run_ids
    if inside and not others:
        scope["namespace"] = namespace
        listed = run_ids - inside
    if listed:
        scope["element"] = sorted(listed)
    return scope


def default_kinds(
    statement: Mapping[str, Any], field: str | None = None
) -> frozenset[str]:
    """The SPDX 3 class names of the elements the default of *field* of a run
    record *statement* applies to (``applies_to``, :data:`APPLIES_TO_TYPES`);
    with no *field*, any of its defaults (what its scope holds)."""
    defaults = statement.get("default")
    words: set[str] = set()
    if isinstance(defaults, dict) and field is not None:
        defaults = {field: defaults.get(field)}
    for record in defaults.values() if isinstance(defaults, dict) else ():
        listed = record.get("applies_to") if isinstance(record, dict) else None
        words |= {w for w in listed or () if isinstance(w, str)}
    return frozenset(APPLIES_TO_TYPES[w] for w in words if w in APPLIES_TO_TYPES)
