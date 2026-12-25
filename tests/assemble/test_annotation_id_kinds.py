# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The word in the id of each record is the ``kind`` of its statement, on the
routes that write one.

See also: tests/test_annotation_id_sites.py (no place writes an id with no
kind), tests/core/test_annotation_id.py (the builder).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_wheel_sbom
from pitloom.assemble.spdx3._document_conflicts import attach_field_conflicts
from pitloom.core.annotation_id import statement_kind
from pitloom.core.field_conflict import UntypedConflict
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests.assemble.test_run_record_remerge import _merge, _other, _wheel
from tests.assemble.test_statement_escapes_drift import _ROUTES

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

pytestmark = pytest.mark.platform  # wheels and fragments on disk

_ID = re.compile(r".*#Annotation-(.+)-(?:\d+|[0-9a-f]{16})")


def _kinds(records: list[tuple[str, str | None]]) -> set[str]:
    """The kinds of *records* (id, statement), each named by its id."""
    found = set()
    for spdx_id, statement in records:
        kind = statement_kind(statement)
        named = _ID.fullmatch(spdx_id)
        assert kind is not None and named is not None, spdx_id
        assert named[1] == kind
        found.add(kind)
    return found


def _held(objects: list[Any]) -> list[tuple[str, str | None]]:
    return [
        (str(o.spdxId), o.statement) for o in objects if isinstance(o, spdx3.Annotation)
    ]


def _written(graph: list[Any]) -> list[tuple[str, str | None]]:
    return [
        (e["spdxId"], e["statement"]) for e in graph if e.get("type") == "Annotation"
    ]


@pytest.mark.parametrize("route", _ROUTES)
def test_the_records_of_an_enriched_model(route: str) -> None:
    objects, _ = _ROUTES[route][1]("enrichment")
    assert {"fields", "enrichment"} <= _kinds(_held(objects))


def test_a_dependencys_conflict() -> None:
    exporter = Spdx3JsonExporter()
    info = _make_ci()
    package = spdx3.software_Package(spdxId="urn:t#P", name="p", creationInfo=info)
    sides = UntypedConflict(
        ({"value": "MIT", "role": "x"}, {"value": "BSD-3-Clause", "role": "x"})
    )
    attach_field_conflicts(
        {"license": [sides]},
        package,
        (info, _DOC_NAME, _DOC_UUID),
        exporter,
    )
    assert _kinds(_held(list(exporter.object_set.objects))) == {"conflict"}


def test_the_records_a_merge_moves_and_writes_out(tmp_path: Path) -> None:
    """Two runs of one wheel and another tool's hash on its file: a run record
    under a digest, and the claim of the hash written out under another."""
    wheel = _wheel(tmp_path / "demo-1.0-py3-none-any.whl")
    graphs = {}
    for name, trust in (("a", False), ("b", True)):
        text = generate_wheel_sbom(wheel, trust_model_files=trust)
        graphs[name] = json.loads(text)["@graph"]
    target = next(
        e["spdxId"]
        for e in graphs["a"]
        if e["type"] == "software_File" and e.get("verifiedUsing")
    )
    merged = _written(_merge(tmp_path / "m", **graphs, c=_other(target)))
    digests = [r for r in merged if re.search(r"-[0-9a-f]{16}$", r[0])]
    assert _kinds(digests) == {"fields", "run"}
    _kinds(merged)
