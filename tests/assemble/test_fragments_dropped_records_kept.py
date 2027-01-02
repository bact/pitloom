# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a merge reads for the record of a model's declared licences, and what of
the merged documents it leaves or rewrites.

See also: tests/assemble/test_fragments_dropped_records.py (the record).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import fragments
from pitloom.assemble.spdx3._fragments_concluded import PitloomConclusions
from pitloom.assemble.spdx3._fragments_dropped_records import record_dropped_licences
from pitloom.assemble.spdx3._fragments_renamed import RenamedIds
from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.export import spdx3_json
from pitloom.export._spdx3_credentials import _mask
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import fragment_graph, license_targets

from .fragment_licences_shared import merge_files
from .test_fragments_dropped_records import (
    NS,
    _another,
    _edit,
    _kept,
    _one_run,
    _records,
    _values,
)
from .test_fragments_model_licences import _parts

pytestmark = pytest.mark.platform  # files written, read and merged


def _claim(**more: str) -> dict[str, str]:
    return {"asserter": "originator", "basis": "declared", "value": "MIT"} | more


_CONCLUDED = _claim(
    asserter="sbom-tool",
    basis="inferred",
    method="synthesized",
    rule="sole-statement",
)
#: A claim of a run that is not read: no enrichment's, or one of Pitloom's
#: conclusion.
_NOT_DECLARED = [
    ("https://example.org/schema", _claim(source="OTHER", kind="package-file")),
    (ENRICHMENT_SCHEMA_URL, _CONCLUDED),
]


@pytest.mark.parametrize(
    ("schema", "claim"), _NOT_DECLARED, ids=["another-schema", "a-conclusion"]
)
def test_only_the_claims_of_declared_licences_are_read(
    tmp_path: Path, schema: str, claim: dict[str, str]
) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    expected = _one_run(tmp_path, package)

    def change(graph: list[dict[str, Any]]) -> None:
        note = next(e for e in graph if e["type"] == "Annotation")
        said = {"schema": schema, "field": {"license": claim}}
        graph.append(note | {"spdxId": f"{NS}#N", "statement": json.dumps(said)})

    _edit(fragment, change)
    assert _records(merge_files(tmp_path, [sbom, fragment]), package) == expected


def test_a_licence_with_no_claim_beside_two_gives_no_record(tmp_path: Path) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    elements: list[dict[str, Any]] = [
        {"type": "ai_AIPackage", "spdxId": package, "name": "m"},
        {
            "type": "simplelicensing_LicenseExpression",
            "spdxId": f"{NS}#L",
            "simplelicensing_licenseExpression": "BSD-3-Clause",
        },
        {
            "type": "Relationship",
            "spdxId": f"{NS}#R",
            "from": package,
            "to": [f"{NS}#L"],
            "relationshipType": "hasDeclaredLicense",
        },
    ]
    other = tmp_path / "other.json"
    other.write_text(json.dumps(fragment_graph(elements, NS)), encoding="utf-8")
    assert not _records(merge_files(tmp_path, [sbom, fragment, other]), package)


def _the_record(graph: list[dict[str, Any]]) -> dict[str, Any]:
    return next(
        e
        for e in graph
        if e["type"] == "Annotation" and '"kind":"conflict"' in e["statement"]
    )


def test_a_record_of_another_tool_is_not_replaced(tmp_path: Path) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    merged = _kept(tmp_path, [sbom, fragment], "first.json")

    def change(graph: list[dict[str, Any]]) -> None:
        _the_record(graph)["spdxId"] = f"{NS}#N"

    _edit(merged, change)
    graph = merge_files(tmp_path, [merged, _another(tmp_path, "isc", b"")])
    assert _values(_records(graph, package)) == ["Apache-2.0", "MIT"]


def test_a_model_with_a_concluded_licence_keeps_its_record(tmp_path: Path) -> None:
    """A conclusion that is not Pitloom's stays, and so does the record."""
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    merged = _kept(tmp_path, [sbom, fragment], "first.json")

    def change(graph: list[dict[str, Any]]) -> None:
        declared = next(
            e for e in graph if e.get("relationshipType") == "hasDeclaredLicense"
        )
        graph.append(
            declared | {"spdxId": f"{NS}#R", "relationshipType": "hasConcludedLicense"}
        )

    _edit(merged, change)
    graph = merge_files(tmp_path, [merged, _another(tmp_path, "isc", b"")])
    assert license_targets(graph, ("hasConcludedLicense",))
    assert _values(_records(graph, package)) == ["Apache-2.0", "MIT"]


def test_a_root_that_is_a_replaced_record_follows_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The merge's renamed ids are told too, for what it says after."""
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    merged = _kept(tmp_path, [sbom, fragment], "first.json")

    def change(graph: list[dict[str, Any]]) -> None:
        document = next(e for e in graph if e["type"] == "SpdxDocument")
        document["rootElement"].append(_the_record(graph)["spdxId"])

    _edit(merged, change)
    replaced = _the_record(json.loads(merged.read_text("utf-8"))["@graph"])["spdxId"]
    told: list[dict[str, str]] = []
    follow = RenamedIds.follow

    def spy(ids: RenamedIds, moved: dict[str, str]) -> None:
        told.append(dict(moved))
        follow(ids, moved)

    monkeypatch.setattr(RenamedIds, "follow", spy)
    graph = merge_files(tmp_path, [sbom, merged, _another(tmp_path, "isc", b"")])
    assert _values(_records(graph, package)) == ["Apache-2.0", "ISC", "MIT"]
    held = {e.get("spdxId") for e in graph}
    (document,) = (e for e in graph if e["type"] == "SpdxDocument")
    assert set(document["rootElement"]) <= held
    new = _the_record(graph)["spdxId"]
    assert new in document["rootElement"] and told[-1][replaced] == new


def test_the_new_record_masks_its_own_copy_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    own: list[set[str]] = []
    real = _mask.mask_graph_values

    def spy(graph: Any, limits: Any) -> Any:
        own.append(set(limits.own))
        return real(graph, limits)

    monkeypatch.setattr(spdx3_json, "mask_graph_values", spy)
    graph = merge_files(tmp_path, [sbom, fragment])
    assert _values(_records(graph, package)) == ["Apache-2.0", "MIT"]
    assert _the_record(graph)["spdxId"] in own[-1]


def test_a_replaced_id_is_followed_through_an_earlier_one() -> None:
    ids = RenamedIds()
    ids.replaced = {"a": "b", "c": "d"}
    ids.follow({"b": "e"})
    assert ids.replaced == {"a": "e", "b": "e", "c": "d"}


def test_a_document_with_no_creation_info_gets_no_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A record takes the document's; the caller's object need not have one."""
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    told: list[tuple[list[str], dict[str, str]]] = []

    def without(
        exporter: Spdx3JsonExporter,
        document: spdx3.SpdxDocument,
        conclusions: PitloomConclusions,
        roots: list[str],
    ) -> tuple[list[str], dict[str, str]]:
        assert package in conclusions.left_with_none
        bare = spdx3.SpdxDocument()
        bare.spdxId = document.spdxId
        assert bare.creationInfo is None
        told.append(record_dropped_licences(exporter, bare, conclusions, roots))
        assert told[0][0] == roots
        return told[0]

    monkeypatch.setattr(fragments, "record_dropped_licences", without)
    graph = merge_files(tmp_path, [sbom, fragment])
    assert [moved for _, moved in told] == [{}]
    assert not _records(graph, package)
