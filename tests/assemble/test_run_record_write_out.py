# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry a merge writes out for the hashes a default stood for goes where
the element's own provenance is, in an Annotation of its own (one the element
holds stays as it was), and never beside a ``verified_using`` entry the
element holds, in either form. A foreign SHA-1 on a hashed file makes it touched
(RR-3 as built).

See also: tests/assemble/test_run_record_remerge.py (the merge table),
tests/assemble/test_run_record_forged.py (the form follows the provenance).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_wheel_sbom
from pitloom.assemble.spdx3._run_record_write_out import (
    _add_annotation,
    fold_written_out,
)
from pitloom.core.claim import FIELDS_SCHEMA_V2
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests.assemble.test_run_record_remerge import _merge, _other, _vu_entry, _wheel
from tests.provenance_helpers import OLD_FIELDS_SCHEMA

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


@pytest.mark.parametrize("schema", [OLD_FIELDS_SCHEMA, FIELDS_SCHEMA_V2])
def test_an_annotation_the_element_holds_stays_as_it_was(
    hashed: tuple[list[Any], str], schema: str, tmp_path: Path
) -> None:
    graph, target = hashed
    claims: dict[str, Any] = {"name": {"asserter": "user", "basis": "declared"}}
    entries = {"fields": {"name": {"source": "x"}}, "field": claims}
    key = "fields" if schema == OLD_FIELDS_SCHEMA else "field"
    held = _annotation(
        target, {"schema": schema, "kind": "fields", key: entries[key]}, graph
    )
    merged = _merge(tmp_path / "m", a=_edited(hashed, None, held), b=_other(target))
    kept = json.loads(_element(merged, held["spdxId"])["statement"])
    assert kept == json.loads(held["statement"])
    entry = _vu_entry(merged, target)
    # An old statement is not read, so it says no form: the comment is used.
    comment = _element(merged, target).get("comment", "")
    assert ("verified_using: " in comment) is (schema == OLD_FIELDS_SCHEMA)
    assert entry is not None and entry["value"].startswith("sha256:")


@pytest.mark.parametrize("form", ["annotation", "comment", "comment-beside"])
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
    beside = json.loads(json.dumps(held).replace("verified_using", "name"))
    fragment = {
        "annotation": lambda: _edited(hashed, None, held),
        "comment": lambda: _edited(hashed, own),
        "comment-beside": lambda: _edited(hashed, own, beside),
    }[form]()
    merged = _merge(tmp_path / "m", a=fragment, b=_other(target))
    if form == "annotation":
        assert _vu_entry(merged, target) == {"asserter": "user", "basis": "declared"}
    else:
        assert _element(merged, target)["comment"] == own
        assert _vu_entry(merged, target) is None


def test_a_comment_line_the_element_holds_gives_the_form(
    hashed: tuple[list[Any], str], tmp_path: Path
) -> None:
    """In a document of both forms, an element with a comment line only."""
    line = f"{_NEW}name: Source: x | Kind: manifest"
    merged = _merge(tmp_path / "m", a=_edited(hashed, line), b=_other(hashed[1]))
    comment = _element(merged, hashed[1])["comment"]
    assert comment.startswith(f"{line}\n{_NEW}verified_using: ")
    assert _vu_entry(merged, hashed[1]) is None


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
    entries = [
        e
        for e in merged
        if e.get("subject") == target and "verified_using" in e["statement"]
    ]
    assert len(entries) == 1
    assert "verified_using" not in _element(merged, target).get("comment", "")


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


def _alone(value: str, **more: Any) -> str:
    claim = {"asserter": "sbom-tool", "basis": "measured", "method": "derived"}
    claim |= {"technique": "content-hash", "value": value}
    field = {"verified_using": claim, **more}
    return json.dumps({"schema": FIELDS_SCHEMA_V2, "kind": "fields", "field": field})


def test_only_entries_that_stand_alone_and_name_the_same_hashes_fold() -> None:
    """In the Annotations and on the comment lines of one element."""
    name = {"name": {"asserter": "user", "basis": "declared"}}
    entry = "Asserter: sbom-tool | Method: derived | Technique: content-hash"
    lines = [
        f"{_NEW}verified_using: Source: {source} | {entry} | Basis: measured | Value: "
        f"sha256:{value}{more}"
        for source, value, more in [
            ("x", "a", ""),
            ("y", "a", ""),
            ("x", "b", ""),
            ("x", "a", "; name: Source: z"),
        ]
    ]
    element = spdx3.software_File(spdxId="urn:x#File-1", comment="\n".join(lines))
    statements = {
        "1": _alone("sha256:a"),
        "2": _alone("sha256:a"),
        "3": _alone("sha256:b"),
        "4": _alone("sha256:a", **name),
        "5": "verified_using, not JSON",
    }
    exporter = Spdx3JsonExporter()
    exporter.object_set.add(element)
    for subject in ("urn:x#File-1", "urn:x#File-2"):
        for key, statement in statements.items():
            exporter.object_set.add(
                spdx3.Annotation(
                    spdxId=f"{subject}-{key}", subject=subject, statement=statement
                )
            )
    gone = fold_written_out(exporter, [element])
    assert {str(a.spdxId) for a in gone} == {"urn:x#File-1-2"}
    assert element.comment == "\n".join([lines[0], *lines[2:]])


def test_equal_entries_of_two_elements_have_two_ids() -> None:
    """The statement does not name the element, so the id is made from its."""
    exporter = Spdx3JsonExporter()
    for name in ("a", "b"):
        element = spdx3.software_File(
            spdxId=f"urn:x#File-{name}", creationInfo=spdx3.CreationInfo()
        )
        _add_annotation(exporter, "urn:x", element, {"value": "sha256:a"})
    held = exporter.object_set.objects
    ids = [str(o.spdxId) for o in held if isinstance(o, spdx3.Annotation)]
    assert len(set(ids)) == 2
    assert all(i.startswith("urn:x#Annotation-fields-") for i in ids)
