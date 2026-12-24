# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The property three reviews of the run record kept breaking, pinned over
combinations: merges of 2 or 3 fragments drawn from two Pitloom runs of
one wheel (``safe-only``, ``all``: one document id), fragments of another
tool (their own file; an id of Pitloom's reused with a SHA-1 added, or
with the SHA-256 replaced) and a merged SBOM, in every order.

For every merged output:

- a default reaches a hash only if a fragment carried that hash on an
  element its own record (equal to the reaching one, scope aside)
  reached;
- every hash a Pitloom record reached in its input is reached by a
  default, or named by a written-out ``verified_using`` entry;
- an element is in the scope of one record at most;
- a second merge of the same inputs gives the same bytes.

See also: tests/assemble/test_run_record_remerge.py (the cases one by
one).
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_wheel_sbom
from tests.assemble.test_run_record_remerge import _other, _wheel

pytestmark = pytest.mark.platform  # fragments on disk

_KINDS = {"software_File", "ai_AIPackage"}
_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"


def _records(graph: list[Any]) -> list[tuple[str, dict[str, Any]]]:
    found = []
    for element in graph:
        if element.get("type") == "Annotation":
            try:
                statement = json.loads(element["statement"])
            except ValueError:
                continue
            if isinstance(statement, dict) and statement.get("kind") == "run":
                unscoped = {k: v for k, v in statement.items() if k != "scope"}
                found.append((json.dumps(unscoped, sort_keys=True), statement))
    return found


def _reaches(statement: dict[str, Any], spdx_id: str) -> bool:
    scope = statement.get("scope", {})
    namespace = scope.get("namespace")
    inside = namespace is not None and (
        spdx_id == namespace or spdx_id.startswith(namespace + "#")
    )
    return inside or spdx_id in scope.get("element", ())


def _hashes(element: dict[str, Any]) -> frozenset[tuple[str, str]]:
    return frozenset(
        (h["algorithm"], h["hashValue"]) for h in element.get("verifiedUsing", ())
    )


def _covered(graph: list[Any]) -> list[tuple[str, frozenset[tuple[str, str]]]]:
    """``(record, hashes)`` of each element of a default's kind a record
    of *graph* reaches (its record unscoped)."""
    found = []
    for key, statement in _records(graph):
        for element in graph:
            if element.get("type") in _KINDS and _reaches(statement, element["spdxId"]):
                found.append((key, _hashes(element)))
    return found


def _written_out(graph: list[Any]) -> dict[str, str]:
    found = {}
    for element in graph:
        if element.get("type") == "Annotation":
            claims = json.loads(element["statement"]).get("field", {})
            if isinstance(claims, dict) and "verified_using" in claims:
                found[element["subject"]] = str(claims["verified_using"].get("value"))
    return found


def _check(inputs: list[list[Any]], merged: list[Any]) -> None:
    carried = {pair for graph in inputs for pair in _covered(graph)}
    written = _written_out(merged)
    for key, statement in _records(merged):
        for element in merged:
            spdx_id = element.get("spdxId", "")
            if element.get("type") not in _KINDS or spdx_id in written:
                continue
            if _reaches(statement, spdx_id) and _hashes(element):
                assert (key, _hashes(element)) in carried, spdx_id
    reached = {
        pair
        for _key, statement in _records(merged)
        for element in merged
        if element.get("type") in _KINDS and _reaches(statement, element["spdxId"])
        for pair in _hashes(element)
    }
    named = " ".join(written.values())
    for element in merged:
        if element.get("type") in _KINDS:
            reaching = [
                s for _k, s in _records(merged) if _reaches(s, element["spdxId"])
            ]
            assert len(reaching) <= 1, element["spdxId"]
    for _key, hashes in carried:
        for algorithm, value in hashes:
            assert (algorithm, value) in reached or f"{algorithm}:{value}" in named


@pytest.fixture(name="inputs", scope="module")
def _inputs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[Any]]:
    folder = tmp_path_factory.mktemp("inputs")
    wheel = _wheel(folder / "demo-1.0-py3-none-any.whl")
    found: dict[str, list[Any]] = {}
    for name, trust in (("A", False), ("B", True)):
        out = folder / f"{name}.json"
        generate_wheel_sbom(wheel, output_path=out, trust_model_files=trust)
        found[name] = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    files = [e for e in found["A"] if e["type"] == "software_File"]
    unhashed = next(e["spdxId"] for e in files if not e.get("verifiedUsing"))
    hashed = next(e["spdxId"] for e in files if e.get("verifiedUsing"))
    found["F0"] = _other()
    found["F1"] = _other(unhashed)
    found["F3"] = _other(hashed)
    replaced = _other(hashed, "sha256")
    replaced[-1]["verifiedUsing"][0]["hashValue"] = "c" * 64
    found["F2"] = replaced
    found["M"] = _merge(folder / "m", [found["A"], found["F1"]])
    return found


def _merge(folder: Path, graphs: list[list[Any]]) -> list[Any]:
    folder.mkdir(parents=True)
    for index, graph in enumerate(graphs):
        text = json.dumps({"@context": _CONTEXT, "@graph": graph})
        (folder / f"{index}.json").write_text(text, encoding="utf-8")
    merged: list[Any] = json.loads(generate_merged_sbom(folder))["@graph"]
    return merged


_PAIRS = list(itertools.permutations(["A", "B", "F0", "F1", "F2", "F3", "M"], 2))
_TRIPLES = list(itertools.permutations(["A", "B", "F2", "F3"], 3))
_COMBINATIONS = _PAIRS + _TRIPLES


@pytest.mark.parametrize(
    "names", _COMBINATIONS, ids=["-".join(c) for c in _COMBINATIONS]
)
def test_a_default_reaches_only_what_its_run_carried(
    inputs: dict[str, list[Any]], names: tuple[str, ...], tmp_path: Path
) -> None:
    graphs = [inputs[name] for name in names]
    merged = _merge(tmp_path / "one", graphs)
    _check(graphs, merged)
    assert merged == _merge(tmp_path / "two", graphs)


def test_the_same_value_from_two_equal_runs_stays_covered(
    inputs: dict[str, list[Any]], tmp_path: Path
) -> None:
    """A fold of one element from two fragments that carry the same hashes
    under equal records leaves it reached by a default, with no entry
    written out (a merge that marked every fold touched would write one)."""
    merged = _merge(tmp_path / "m", [inputs["A"], inputs["A"]])
    written = _written_out(merged)
    hashed = [e for e in merged if e.get("type") in _KINDS and _hashes(e)]
    assert hashed
    for element in hashed:
        assert element["spdxId"] not in written
        assert any(_reaches(s, element["spdxId"]) for _, s in _records(merged))
