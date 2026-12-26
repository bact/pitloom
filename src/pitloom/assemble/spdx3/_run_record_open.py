# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The run records of a fragment about to merge: which there are, those
of a later Pitloom less the defaults this version does not know, and the
elements a scope names.

See also: :mod:`pitloom.assemble.spdx3._run_record_merge` (the caller).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._run_record import (
    SCOPE_KEY,
    default_kinds,
    run_record_statement,
    under,
)
from pitloom.assemble.spdx3._run_record_check import (
    known_defaults,
    run_record_is_valid,
)
from pitloom.core.canonical_json import canonical_json
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.messages.fragment_merges import say_defaults_unknown

__all__ = [
    "leave_out_unknown",
    "reached_by",
    "run_records",
    "scope_parts",
    "unscoped_text",
]

log = logging.getLogger(__name__)


def run_records(
    objects: Iterable[spdx3.SHACLObject],
) -> list[tuple[spdx3.Annotation, dict[str, Any]]]:
    """Every run record of *objects*, with its statement, by id."""
    found = []
    for obj in objects:
        if isinstance(obj, spdx3.Annotation):
            statement = run_record_statement(obj)
            if statement is not None:
                found.append((obj, statement))
    return sorted(found, key=lambda r: str(r[0].spdxId))


def leave_out_unknown(objects: list[spdx3.SHACLObject], file: str) -> set[int]:
    """Leave unknown defaults out of *file*'s valid run records, and say it: a
    merge can keep a default true only for a field it knows. Return the
    ``id()`` of each record that lost one and holds no default of hashes: the
    one left out can be that, under a misspelt name."""
    left_out: dict[str, str] = {}  # field -> the first record with it
    hashless = set()
    for annotation, statement in run_records(objects):
        if run_record_is_valid(statement):
            known, unknown = known_defaults(statement)
            for name in unknown:
                left_out.setdefault(name, str(annotation.spdxId))
            if unknown:
                annotation.statement = canonical_json(known)
                if VERIFIED_USING_FIELD not in known["default"]:
                    hashless.add(id(annotation))
    if left_out:
        names = tuple(sorted(left_out))
        say_defaults_unknown(log, file, min(left_out.values()), names)
    return hashless


def scope_parts(statement: Mapping[str, Any]) -> tuple[str | None, set[str]]:
    """The namespace and the listed ids of the scope of *statement*."""
    scope = statement.get(SCOPE_KEY)
    if not isinstance(scope, dict):
        return None, set()
    namespace = scope.get("namespace")
    listed = scope.get("element")
    return (
        namespace if isinstance(namespace, str) else None,
        {i for i in listed if isinstance(i, str)}
        if isinstance(listed, list)
        else set(),
    )


def reached_by(
    statement: Mapping[str, Any], objects: Iterable[spdx3.SHACLObject]
) -> tuple[list[spdx3.Element], int]:
    """The elements of *objects* of the record's kinds its scope names, and
    how many names fall outside *objects* (a listed id none of them has, a
    namespace none is under)."""
    kinds = default_kinds(statement)
    namespace, listed = scope_parts(statement)
    elements = [o for o in objects if isinstance(o, spdx3.Element) and o.spdxId]
    ids = {str(e.spdxId) for e in elements}
    reached = [
        e
        for e in elements
        if type(e).__name__ in kinds
        and (
            str(e.spdxId) in listed
            or (namespace is not None and under(str(e.spdxId), namespace))
        )
    ]
    outside = len(listed - ids)
    if namespace is not None and not any(under(i, namespace) for i in ids):
        outside += 1
    return reached, outside


def unscoped_text(statement: Mapping[str, Any]) -> str:
    """*statement* as canonical JSON, its scope aside (O-11)."""
    return canonical_json({k: v for k, v in statement.items() if k != SCOPE_KEY})
