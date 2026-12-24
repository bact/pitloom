# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The merge table of the second review of the run record: two runs of one
wheel (``safe-only``, ``all``: one document id), a fragment of another
tool, a re-merge of a merged SBOM. Each default reaches only a hash its own
run wrote; a hash a fold mixed in leaves every scope, and what a default
stood for is written out (RR-3 as built).

See also: tests/assemble/test_run_record_merge.py (scopes of separate
runs), tests/assemble/test_run_record.py (the record).
"""

from __future__ import annotations

import base64
import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_wheel_sbom

pytestmark = pytest.mark.platform  # wheels and fragments on disk

_GGUF = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels" / "gguf"
_OTHER = "https://example.org/othertool/doc1"


def _wheel(path: Path) -> Path:
    """A wheel holding the GGUF fixture, its member times fixed."""
    files = {
        "demo/__init__.py": b'"""d"""\n',
        "demo/stories260K.gguf": (_GGUF / "stories260K.gguf").read_bytes(),
        "demo-1.0.dist-info/METADATA": b"Metadata-Version: 2.4\nName: demo\n"
        b"Version: 1.0\nLicense-Expression: MIT\n",
        "demo-1.0.dist-info/WHEEL": b"Wheel-Version: 1.0\nGenerator: hand\n"
        b"Root-Is-Purelib: true\nTag: py3-none-any\n",
    }
    rows = []
    for name, data in files.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest())
        rows.append(f"{name},sha256={digest.rstrip(b'=').decode()},{len(data)}")
    rows.append("demo-1.0.dist-info/RECORD,,")
    files["demo-1.0.dist-info/RECORD"] = ("\n".join(rows) + "\n").encode()
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), data)
    return path


@pytest.fixture(name="runs", scope="module")
def _runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[Any]]:
    """The wheel's SBOM without and with ``--trust-model-files``."""
    folder = tmp_path_factory.mktemp("runs")
    wheel = _wheel(folder / "demo-1.0-py3-none-any.whl")
    found = {}
    for name, trust in (("safe", False), ("all", True)):
        out = folder / f"{name}.json"
        generate_wheel_sbom(wheel, output_path=out, trust_model_files=trust)
        found[name] = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    return found


def _other(reuse: str | None = None, algorithm: str = "sha1") -> list[Any]:
    """Another tool's fragment: its own file, and optionally an element
    reusing *reuse*'s id with a hash of *algorithm*."""
    graph: list[Any] = [
        {
            "@id": "_:ci",
            "type": "CreationInfo",
            "specVersion": "3.0.1",
            "created": "2024-01-01T00:00:00Z",
            "createdBy": [_OTHER + "#agent"],
        },
        {"type": "Organization", "spdxId": _OTHER + "#agent", "creationInfo": "_:ci"},
        {
            "type": "software_File",
            "spdxId": _OTHER + "#file-x",
            "name": "x.bin",
            "creationInfo": "_:ci",
            "verifiedUsing": [
                {"type": "Hash", "algorithm": "sha256", "hashValue": "a" * 64}
            ],
        },
        {
            "type": "SpdxDocument",
            "spdxId": _OTHER,
            "creationInfo": "_:ci",
            "rootElement": [_OTHER + "#file-x"],
        },
    ]
    if reuse is not None:
        graph.append(
            {
                "type": "software_File",
                "spdxId": reuse,
                "name": "demo",
                "creationInfo": "_:ci",
                "verifiedUsing": [
                    {"type": "Hash", "algorithm": algorithm, "hashValue": "b" * 40}
                ],
            }
        )
    return graph


def _merge(folder: Path, **fragments: list[Any]) -> list[Any]:
    folder.mkdir()
    context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
    for name, graph in fragments.items():
        text = json.dumps({"@context": context, "@graph": graph})
        (folder / f"{name}.json").write_text(text, encoding="utf-8")
    merged: list[Any] = json.loads(generate_merged_sbom(folder))["@graph"]
    return merged


def _records(graph: list[Any]) -> list[dict[str, Any]]:
    return [
        json.loads(e["statement"])
        for e in graph
        if e.get("type") == "Annotation" and '"kind":"run"' in e["statement"]
    ]


def _reached(graph: list[Any]) -> set[str]:
    ids = {e["spdxId"] for e in graph if "spdxId" in e}
    found: set[str] = set()
    for record in _records(graph):
        scope = record.get("scope", {})
        namespace = scope.get("namespace", "\0")
        found |= {i for i in ids if i == namespace or i.startswith(namespace + "#")}
        found |= set(scope.get("element", ()))
    return found


def _by_name(graph: list[dict[str, Any]], kind: str, name: str) -> dict[str, Any]:
    return next(e for e in graph if e["type"] == kind and e.get("name") == name)


def _vu_entry(graph: list[Any], spdx_id: str) -> dict[str, Any] | None:
    for element in graph:
        if element.get("type") == "Annotation" and element.get("subject") == spdx_id:
            claims = json.loads(element["statement"]).get("field", {})
            if "verified_using" in claims:
                found: dict[str, Any] = claims["verified_using"]
                return found
    return None


def test_a_merged_sbom_merges_again_and_again_the_same_way(
    runs: dict[str, list[Any]], tmp_path: Path
) -> None:
    """M1: a fragment's record is on the merged document, so a merge of a
    merge finds its subject, three times over, byte-stable."""
    graph = _merge(tmp_path / "m0", a=runs["safe"], b=_other())
    for n in range(1, 4):
        again = _merge(tmp_path / f"m{n}", merged=graph)
        assert again == _merge(tmp_path / f"m{n}b", merged=graph)
        assert {r["setting"]["model_reader"] for r in _records(again)} == {
            "safe-only",
            "all",
        }
        graph = again


def test_two_runs_of_one_document_keep_both_records(
    runs: dict[str, list[Any]], tmp_path: Path
) -> None:
    """S1: ``safe-only`` and ``all`` share a document id: the differing
    record stays, under an id from its statement, the same in either
    order; the merge's own record is a third, of the limits alone."""
    one = _merge(tmp_path / "ab", a=runs["safe"], b=runs["all"])
    two = _merge(tmp_path / "ba", a=runs["all"], b=runs["safe"])
    for graph in (one, two):
        readers = sorted(r["setting"]["model_reader"] for r in _records(graph))
        assert readers == ["all", "all", "safe-only"]  # one is the merge's own
    safe = [
        next(r for r in _records(g) if r["setting"]["model_reader"] == "safe-only")
        for g in (one, two)
    ]
    assert safe[0] == safe[1]  # the run's own record, whatever the order
    record_ids = [
        {
            e["spdxId"].rsplit("#", 1)[1]
            for e in g
            if '"kind":"run"' in e.get("statement", "")
        }
        for g in (one, two)
    ]
    assert record_ids[0] == record_ids[1]


def test_another_tools_file_is_reached_by_no_default(
    runs: dict[str, list[Any]], tmp_path: Path
) -> None:
    graph = _merge(tmp_path / "m", a=runs["safe"], b=_other())
    assert _OTHER + "#file-x" not in _reached(graph)


@pytest.mark.parametrize("first", [True, False], ids=["other-first", "pitloom-first"])
def test_a_foreign_hash_on_an_unhashed_element_gets_no_default(
    runs: dict[str, list[Any]], first: bool, tmp_path: Path
) -> None:
    """M2: another tool reuses the id of an element with no hash and adds
    a SHA-1: the element leaves every scope, and nothing is written for a
    hash no run with a record wrote."""
    unhashed = next(
        e["spdxId"]
        for e in runs["safe"]
        if e["type"] == "software_File" and not e.get("verifiedUsing")
    )
    order = (
        {"a": _other(unhashed), "b": runs["safe"]}
        if first
        else {"a": runs["safe"], "b": _other(unhashed)}
    )
    graph = _merge(tmp_path / "m", **order)
    element = next(e for e in graph if e.get("spdxId") == unhashed)
    assert [h["algorithm"] for h in element["verifiedUsing"]] == ["sha1"]
    assert unhashed not in _reached(graph)
    assert _vu_entry(graph, unhashed) is None


def test_a_hash_added_to_a_hashed_file_writes_out_what_was_measured(
    runs: dict[str, list[Any]], tmp_path: Path
) -> None:
    """M2: a foreign SHA-1 on a file Pitloom hashed: the file leaves every
    scope; Pitloom's hashes get their entry, naming each, the SHA-1 none."""
    hashed = next(
        e
        for e in runs["safe"]
        if e["type"] == "software_File" and e.get("verifiedUsing")
    )
    graph = _merge(tmp_path / "m", a=runs["safe"], b=_other(hashed["spdxId"]))
    assert hashed["spdxId"] not in _reached(graph)
    entry = _vu_entry(graph, hashed["spdxId"])
    assert entry is not None
    assert (entry["asserter"], entry["basis"], entry["technique"]) == (
        "sbom-tool",
        "measured",
        "content-hash",
    )
    measured = sorted(
        f"{h['algorithm']}:{h['hashValue']}" for h in hashed["verifiedUsing"]
    )
    assert entry["value"] == ", ".join(measured)
    assert "sha1" not in entry["value"]


def test_a_unified_model_is_reached_only_by_runs_that_wrote_its_hash(
    runs: dict[str, list[Any]], tmp_path: Path
) -> None:
    """Case (c): the two runs' models unify into one element; every hash on
    it is the same in both runs, so each record's default is true of it."""
    graph = _merge(tmp_path / "m", a=runs["safe"], b=runs["all"])
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    hashes = {(h["algorithm"], h["hashValue"]) for h in model["verifiedUsing"]}
    for run in runs.values():
        (own,) = [e for e in run if e["type"] == "ai_AIPackage"]
        assert {
            (h["algorithm"], h["hashValue"]) for h in own["verifiedUsing"]
        } == hashes
    assert model["spdxId"] in _reached(graph)
