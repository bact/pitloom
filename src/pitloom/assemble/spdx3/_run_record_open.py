# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The run records of a fragment about to merge: which there are, and those
of a later Pitloom less the defaults this version does not know.

See also: :mod:`pitloom.assemble.spdx3._run_record_merge` (the caller).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._run_record import run_record_statement
from pitloom.assemble.spdx3._run_record_check import (
    known_defaults,
    run_record_is_valid,
)
from pitloom.core.canonical_json import canonical_json
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.messages.fragment_merges import say_defaults_unknown

__all__ = ["leave_out_unknown", "run_records"]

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
