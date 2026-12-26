# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merged document's run records claim nothing of an element no record's
run wrote (owner, 2026-12-09): every record carries its scope, an element
of a fragment with no record (another tool's, one of 0.25.x) is in none;
records equal scope aside fold into one reaching each run's elements, a
differing one keeps its own. Through ``loom merge``'s library half.

See also: tests/assemble/test_run_record.py (the record and its fold).
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom, generate_model_sbom
from pitloom.assemble.spdx3._run_record import run_statement
from pitloom.assemble.spdx3._run_record_merge import RunReach
from pitloom.assemble.spdx3._run_record_open import scope_parts
from pitloom.assemble.spdx3._run_record_values import element_hashes
from pitloom.core.canonical_json import canonical_json
from pitloom.core.run_settings import RunSettings
from pitloom.export.spdx3_json import Spdx3JsonExporter

pytestmark = pytest.mark.platform  # fragment files on disk

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels"
_GGUF = _FIXTURES / "gguf" / "stories260K.gguf"
_SAFETENSORS = _FIXTURES / "safetensors" / "phi-tiny-random.safetensors"
_OTHER_FILE = "https://example.org/other-tool#File-1"


def _graph(text: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    return graph


def _is_record(element: dict[str, Any]) -> bool:
    return element.get("type") == "Annotation" and '"kind":"run"' in str(
        element.get("statement")
    )


def _model_fragment(source: Path, tmp_path: Path) -> list[dict[str, Any]]:
    out = tmp_path / f"{source.stem}.json"
    generate_model_sbom(source, output_path=out, offline=True)
    return _graph(out.read_text(encoding="utf-8"))


def _write(folder: Path, name: str, graph: list[dict[str, Any]]) -> None:
    folder.mkdir(exist_ok=True)
    document = {"@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"}
    document["@graph"] = graph  # type: ignore[assignment]
    (folder / name).write_text(json.dumps(document), encoding="utf-8")


def _reached(graph: list[dict[str, Any]]) -> dict[str, set[str]]:
    """Each run record's statement (settings) to the ids its scope reaches."""
    ids = {str(e["spdxId"]) for e in graph if "spdxId" in e and not _is_record(e)}
    found: dict[str, set[str]] = {}
    for element in filter(_is_record, graph):
        statement = json.loads(element["statement"])
        scope = statement["scope"]
        namespace = scope.get("namespace", "\0")
        reached = {i for i in ids if i == namespace or i.startswith(namespace + "#")}
        found[json.dumps(statement["setting"], sort_keys=True)] = reached | set(
            scope.get("element", ())
        )
    return found


def _other_tool() -> list[dict[str, Any]]:
    """A fragment of another tool: a file with a SHA-256, no run record."""
    return [
        {
            "type": "CreationInfo",
            "@id": "_:ci",
            "specVersion": "3.0.1",
            "created": "2026-01-01T00:00:00Z",
            "createdBy": ["https://example.org/other-tool#Agent-1"],
        },
        {
            "type": "Agent",
            "spdxId": "https://example.org/other-tool#Agent-1",
            "creationInfo": "_:ci",
            "name": "another tool",
        },
        {
            "type": "software_File",
            "spdxId": _OTHER_FILE,
            "creationInfo": "_:ci",
            "name": "data.bin",
            "verifiedUsing": [
                {"type": "Hash", "algorithm": "sha256", "hashValue": "ab" * 32}
            ],
        },
    ]


@pytest.mark.parametrize("other", ["another-tool", "release-0.25"])
def test_an_element_of_a_fragment_with_no_record_is_in_no_scope(
    other: str, tmp_path: Path
) -> None:
    pitloom = _model_fragment(_GGUF, tmp_path)
    if other == "another-tool":
        foreign = _other_tool()
        outside = {_OTHER_FILE}
    else:  # a Pitloom fragment of 0.25.x: no run record
        foreign = [
            e for e in _model_fragment(_SAFETENSORS, tmp_path) if not _is_record(e)
        ]
        outside = {str(e["spdxId"]) for e in foreign if "spdxId" in e}
    folder = tmp_path / "fragments"
    _write(folder, "a.json", pitloom)
    _write(folder, "b.json", foreign)
    merged = _graph(generate_merged_sbom(folder))
    reached = set().union(*_reached(merged).values())
    present = {str(e["spdxId"]) for e in merged if "spdxId" in e}
    assert outside & present  # the foreign elements are merged
    assert not outside & reached
    assert {str(e["spdxId"]) for e in pitloom if "spdxId" in e} & present & reached


def test_two_pitloom_runs_of_one_setting_fold_into_one_reaching_both(
    tmp_path: Path,
) -> None:
    one = _model_fragment(_GGUF, tmp_path)
    two = _model_fragment(_SAFETENSORS, tmp_path)
    folder = tmp_path / "fragments"
    _write(folder, "a.json", one)
    _write(folder, "b.json", two)
    merged = _graph(generate_merged_sbom(folder))
    own, reached = sorted(_reached(merged).values(), key=len)
    assert not own  # the merge's own record: it wrote no element
    for run in (one, two):
        packages = {str(e["spdxId"]) for e in run if e["type"] == "ai_AIPackage"}
        assert packages <= reached


def test_a_run_of_other_settings_keeps_its_own_record_and_scope(
    tmp_path: Path,
) -> None:
    one = _model_fragment(_GGUF, tmp_path)
    two = _model_fragment(_SAFETENSORS, tmp_path)
    for element in filter(_is_record, two):
        statement = json.loads(element["statement"])
        statement["setting"]["model_reader"] = "safe-only"
        element["statement"] = json.dumps(statement, sort_keys=True)
    folder = tmp_path / "fragments"
    _write(folder, "a.json", one)
    _write(folder, "b.json", two)
    reached = _reached(_graph(generate_merged_sbom(folder)))
    assert len(reached) == 3  # each run's, and the merge's own
    safe = next(ids for key, ids in reached.items() if "safe-only" in key)
    rest = next(
        ids
        for key, ids in reached.items()
        if "safe-only" not in key and "provenance_detail" in key
    )
    two_ids = {str(e["spdxId"]) for e in two if e["type"] == "ai_AIPackage"}
    assert two_ids <= safe and not two_ids & rest


def test_element_hashes_counts_only_hashes_that_hold_a_string_value() -> None:
    """A ``Hash`` built in code may lack its value (the bindings allow it
    unset): no pair. An empty string is a string: it is counted, as today."""
    unset = spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256)
    empty = spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha1, hashValue="")
    full = spdx3.Hash(algorithm=spdx3.HashAlgorithm.md5, hashValue="ab")
    element = spdx3.software_File(verifiedUsing=[unset, empty, full])
    assert element_hashes(element) == {("sha1", ""), ("md5", "ab")}
    assert element_hashes(spdx3.software_File()) == frozenset()
    # The argument is any object: a digest naming no algorithm gives no pair.
    nameless = SimpleNamespace(algorithm="", hashValue="ab")
    assert element_hashes(SimpleNamespace(verifiedUsing=[nameless])) == frozenset()


@pytest.mark.parametrize("scope", [["a"], 7, "packages", None])
def test_a_scope_that_is_no_map_reaches_nothing(scope: Any) -> None:
    """No public path feeds it: a record is checked before it is adopted and
    Pitloom's own is written with a map, so the helper is tested as a unit."""
    assert scope_parts({"scope": scope}) == (None, set())
    assert scope_parts({}) == (None, set())


def _run_record(record_id: str, namespace: str) -> spdx3.Annotation:
    """A run record of every default setting, reaching *namespace*."""
    statement = run_statement(RunSettings(output=None), {"namespace": namespace})
    return spdx3.Annotation(
        spdxId=record_id,
        annotationType=spdx3.AnnotationType.other,
        contentType="application/json",
        subject=namespace,
        statement=canonical_json(statement),
    )


def test_the_fold_keeps_the_merged_documents_own_record_whatever_its_id() -> None:
    """Two equal records of one namespace fold into the merged document's
    own, also when an adopted one sorts before it by id."""
    namespace = "https://example.org/doc"
    own = _run_record(f"{namespace}#Annotation-run-ffffffffffffffff", namespace)
    exporter = Spdx3JsonExporter()
    exporter.object_set.add(own)
    reach = RunReach(exporter.object_set.objects, namespace)
    adopted = _run_record(f"{namespace}#Annotation-run-0000000000000000", namespace)
    exporter.object_set.add(adopted)
    assert str(adopted.spdxId) < str(own.spdxId)  # not vacuous
    reach.finish(exporter)
    kept = [
        str(o.spdxId)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Annotation)
    ]
    assert kept == [str(own.spdxId)]
