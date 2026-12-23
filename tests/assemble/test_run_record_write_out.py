# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry a merge writes out for the hashes a default stood for goes where
the element's own provenance is: onto a ``fields/1`` Annotation (its entries
move to ``legacy``), and never over a ``verified_using`` entry the element
holds, in either form. A foreign SHA-1 on a hashed file makes it touched
(RR-3 as built).

See also: tests/assemble/test_run_record_remerge.py (the merge table),
tests/assemble/test_run_record_forged.py (the form follows the provenance).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_wheel_sbom
from pitloom.core.claim import FIELDS_SCHEMA_V1, FIELDS_SCHEMA_V2
from pitloom.core.provenance import ProvenanceConfig
from tests.assemble.test_run_record_remerge import _merge, _other, _vu_entry, _wheel

pytestmark = pytest.mark.platform  # wheels and fragments on disk

_NEW = "Metadata provenance/2: "
_OWN = (
    "verified_using: Source: mine | Kind: artifact-content | Asserter: user | "
    "Method: declared | Basis: declared | Value: sha256:00"
)


@pytest.fixture(name="hashed", scope="module")
def _hashed(tmp_path_factory: pytest.TempPathFactory) -> tuple[list[Any], str]:
    """The wheel's SBOM (both provenance forms), and the id of a hashed file."""
    folder = tmp_path_factory.mktemp("write-out")
    wheel = _wheel(folder / "demo-1.0-py3-none-any.whl")
    out = folder / "both.json"
    generate_wheel_sbom(
        wheel, output_path=out, provenance=ProvenanceConfig(format="both")
    )
    graph: list[Any] = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    found = next(
        e["spdxId"]
        for e in graph
        if e["type"] == "software_File" and e.get("verifiedUsing")
    )
    return graph, str(found)


def _annotation(subject: str, statement: dict[str, Any], graph: list[Any]) -> Any:
    info = next(e["creationInfo"] for e in graph if e.get("spdxId") == subject)
    return {
        "type": "Annotation",
        "spdxId": subject.split("#")[0] + "#Annotation-held",
        "annotationType": "other",
        "contentType": "application/json",
        "creationInfo": info,
        "subject": subject,
        "statement": json.dumps(statement, sort_keys=True),
    }


def _edited(
    hashed: tuple[list[Any], str], comment: str | None, *added: Any
) -> list[Any]:
    """The SBOM with a comment on the hashed file and *added* elements."""
    graph, target = json.loads(json.dumps(hashed[0])), hashed[1]
    for element in graph:
        if element.get("spdxId") == target and comment is not None:
            element["comment"] = comment
    return [*graph, *added]


def _element(graph: list[dict[str, Any]], spdx_id: str) -> dict[str, Any]:
    return next(e for e in graph if e.get("spdxId") == spdx_id)


@pytest.mark.parametrize("legacy", [True, False], ids=["legacy", "empty"])
def test_a_fields_1_annotation_becomes_2_with_its_entries_as_legacy(
    hashed: tuple[list[Any], str], legacy: bool, tmp_path: Path
) -> None:
    graph, target = hashed
    old = {"name": {"source": "x"}} if legacy else {}
    held = _annotation(
        target, {"schema": FIELDS_SCHEMA_V1, "kind": "fields", "fields": old}, graph
    )
    merged = _merge(tmp_path / "m", a=_edited(hashed, None, held), b=_other(target))
    statement = json.loads(_element(merged, held["spdxId"])["statement"])
    assert statement["schema"] == FIELDS_SCHEMA_V2
    assert statement.get("legacy") == (old or None)
    assert "verified_using" in statement["field"]


@pytest.mark.parametrize("form", ["annotation", "comment"])
def test_an_entry_the_element_holds_is_not_replaced(
    hashed: tuple[list[Any], str], form: str, tmp_path: Path
) -> None:
    graph, target = hashed
    held = _annotation(
        target,
        {
            "schema": FIELDS_SCHEMA_V2,
            "kind": "fields",
            "field": {"verified_using": {"asserter": "user", "basis": "declared"}},
        },
        graph,
    )
    own = _NEW + _OWN
    fragment = (
        _edited(hashed, None, held) if form == "annotation" else _edited(hashed, own)
    )
    merged = _merge(tmp_path / "m", a=fragment, b=_other(target))
    if form == "annotation":
        assert _vu_entry(merged, target) == {"asserter": "user", "basis": "declared"}
    else:
        assert _element(merged, target)["comment"] == own
        assert _vu_entry(merged, target) is None


def test_an_entry_in_the_second_of_two_annotations_is_not_restated(
    hashed: tuple[list[Any], str], tmp_path: Path
) -> None:
    """An element may hold two ``fields`` Annotations: the first by id says
    nothing of the hashes, the second does."""
    graph, target = hashed
    claims: dict[str, dict[str, Any]] = {
        "a": {"name": {"asserter": "user", "basis": "declared"}},
        "b": {"verified_using": {"asserter": "user", "basis": "declared"}},
    }
    held = []
    for letter, claim in claims.items():
        statement = {"schema": FIELDS_SCHEMA_V2, "kind": "fields", "field": claim}
        annotation = _annotation(target, statement, graph)
        annotation["spdxId"] += f"-{letter}"
        held.append(annotation)
    merged = _merge(tmp_path / "m", a=_edited(hashed, None, *held), b=_other(target))
    for annotation in held:
        kept = _element(merged, annotation["spdxId"])["statement"]
        assert json.loads(kept) == json.loads(annotation["statement"])


def test_a_foreign_sha1_on_a_hashed_file_gets_the_entry_for_the_measured_ones(
    hashed: tuple[list[Any], str], tmp_path: Path
) -> None:
    graph, target = hashed
    merged = _merge(tmp_path / "m", a=graph, b=_other(target))
    sha1 = next(
        h for h in _element(merged, target)["verifiedUsing"] if h["algorithm"] == "sha1"
    )
    entry = _vu_entry(merged, target)
    assert entry is not None
    assert (entry["asserter"], entry["basis"], entry["technique"]) == (
        "sbom-tool",
        "measured",
        "content-hash",
    )
    assert (
        entry["value"].startswith("sha256:") and sha1["hashValue"] not in entry["value"]
    )
