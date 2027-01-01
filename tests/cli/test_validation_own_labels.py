# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A finding of ``loom fragment validate A B ...`` describes the blank nodes of
its own document, with the labels the document states.

See also: :mod:`tests.cli.test_validation_files_judged`.
"""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import rdflib
import spdx3_validate

from pitloom.cli.commands import _spdx3_validation as checking
from tests._small_sbom import small_sbom, write_json
from tests._spdx3_validate import use_offline_model

_CORE: Any = spdx3_validate.core
_TERMS = "https://spdx.org/rdf/3.0.1/terms/Core/"
#: Few shapes, to check many documents in little time.
_SHAPES = f"""
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix core: <{_TERMS}> .
core:SpdxDocument a sh:NodeShape .
core:CreationInfo a sh:NodeShape ; sh:targetClass core:CreationInfo ;
    sh:property [ sh:path <https://example.org/none> ; sh:minCount 1 ] .
"""


@pytest.fixture(name="graphs")
def _graphs(monkeypatch: pytest.MonkeyPatch) -> list[tuple[rdflib.Graph, bool]]:
    """Each graph handed to the validator, and whether it is one document's."""
    use_offline_model(monkeypatch)
    return []


def _validate(
    graphs: list[tuple[rdflib.Graph, bool]] | None, paths: list[str], shapes: str
) -> list[checking.Finding]:
    def load(version: Any) -> tuple[Any, rdflib.Graph]:
        schema, _ = _CORE.load_validation_data(version)
        return schema, rdflib.Graph().parse(data=shapes, format="turtle")

    def check(graph: rdflib.Graph, *args: Any) -> Any:
        if graphs is not None:
            graphs.append((graph, args[-1]))
        return _CORE.check_graph(graph, *args)

    names = {name: getattr(_CORE, name) for name in checking.CORE_NAMES}
    core = SimpleNamespace(**{**names, "load_validation_data": load})
    core.check_graph = check
    return checking.validate_documents(core, paths, check_merged=True)


def _sbom(folder: Path, number: int, label: str = "_:c") -> str:
    """An SBOM with a creation time of its own, and the label of its
    ``CreationInfo``."""
    sbom = json.loads(json.dumps(small_sbom()).replace('"_:c"', json.dumps(label)))
    info = next(e for e in sbom["@graph"] if e["type"] == "CreationInfo")
    info["created"] = f"{2000 + number}-01-01T00:00:00Z"
    return write_json(folder, f"{number}.json", sbom)


def _labels(graph: rdflib.Graph) -> set[str]:
    return {str(t) for s, _, o in graph for t in (s, o) if isinstance(t, rdflib.BNode)}


@pytest.mark.usefixtures("graphs")
def test_a_finding_describes_its_own_document(tmp_path: Path) -> None:
    """Of 100: without labels of their own, tens describe another document."""
    paths = [_sbom(tmp_path, number) for number in range(100)]
    found = _validate(None, paths, _SHAPES)
    assert [source for source, _, _ in found] == paths
    for number, (_, kind, text) in enumerate(found):
        assert kind == "shacl"
        assert re.findall(r'"(20\d\d)-01-01', text) == [str(2000 + number)]
        assert "Focus Node: _:c\n" in text


def test_each_document_has_labels_of_its_own(
    tmp_path: Path, graphs: list[tuple[rdflib.Graph, bool]]
) -> None:
    """In this run and the one before; the prefixes stay."""
    paths = [_sbom(tmp_path, number) for number in range(3)]
    for _ in range(2):
        _validate(graphs, paths, _SHAPES)
    labels = [_labels(graph) for graph, _ in graphs]
    assert len(labels) == 6
    assert len(set().union(*labels)) == sum(map(len, labels)) == 6
    document = _CORE.Document.load(paths[0])
    assert set(graphs[0][0].namespaces()) == set(document.graph.namespaces())
    assert len(graphs[0][0]) == len(document.graph)


@pytest.mark.parametrize(
    "label", ["_:c-loom-1-0", "_:c-loom-1-loom-2-1", "_:-loom-1-1-loom-3-0-loom-2-"]
)
def test_a_label_with_such_an_ending_is_shown_as_stated(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    graphs: list[tuple[rdflib.Graph, bool]],
    label: str,
) -> None:
    """The other document has the plain label, which the ending could make the
    same."""
    monkeypatch.setattr(checking, "_RUNS", itertools.count(1))
    paths = [_sbom(tmp_path, 0), _sbom(tmp_path, 1, label)]
    found = _validate(graphs, paths, _SHAPES)
    shown = [re.findall(r"Focus Node: (.*)", text) for _, _, text in found]
    assert shown == [["_:c"], [label]]
    first, second = (_labels(graph) for graph, _ in graphs)
    assert not (first | {"c"}) & (second | {label.removeprefix("_:")})


def test_the_merged_check_is_on_the_labels_as_stated(
    tmp_path: Path, graphs: list[tuple[rdflib.Graph, bool]]
) -> None:
    """Two documents that share a label are one node there."""
    shapes = _SHAPES.replace("sh:minCount 1", "sh:minCount 0")
    assert not _validate(graphs, [_sbom(tmp_path, n) for n in range(2)], shapes)
    *alone, (merged, one_document) = graphs
    assert [one for _, one in alone] == [True, True]
    assert not one_document
    assert _labels(merged) == {"c"}


def test_one_document_is_checked_as_it_is(
    tmp_path: Path, graphs: list[tuple[rdflib.Graph, bool]]
) -> None:
    _validate(graphs, [_sbom(tmp_path, 0)], _SHAPES)
    assert [_labels(graph) for graph, _ in graphs] == [{"c"}]
