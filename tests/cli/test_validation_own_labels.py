# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A finding of ``loom fragment validate A B ...`` or ``loom validate-wheel
A B ...`` describes the blank nodes of its own document, with the labels the
document states.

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
from pyshacl.rdfutil.stringify import stringify_blank_node

from pitloom import __main__
from pitloom.cli.commands import _spdx3_validation as checking
from tests._small_sbom import small_sbom, write_json
from tests._spdx3_validate import use_offline_model
from tests.assemble.conftest import _embed_sbom_entry, _make_dummy_wheel

_CORE: Any = spdx3_validate.core
_TERMS = "https://spdx.org/rdf/3.0.1/terms/Core/"
#: Few shapes, to check many documents in little time.
_SHAPES = f"""
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix core: <{_TERMS}> .
core:SpdxDocument a sh:NodeShape .
core:created a <http://www.w3.org/2002/07/owl#DatatypeProperty> .
core:CreationInfo a sh:NodeShape ; sh:targetClass core:CreationInfo ;
    sh:property [ sh:path <https://example.org/none> ; sh:minCount 1 ] .
"""


@pytest.fixture(name="graphs")
def _graphs(monkeypatch: pytest.MonkeyPatch) -> list[tuple[rdflib.Graph, bool]]:
    """Each graph as handed to the validator, and whether it is one
    document's."""
    use_offline_model(monkeypatch)
    return []


def _restart_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Number the runs from 1, with none of the texts that pyshacl keeps by
    ``(id(graph), label)``: a new graph at a freed id would be shown another's."""
    monkeypatch.setattr(checking, "_RUNS", itertools.count(1))
    monkeypatch.setattr(stringify_blank_node, "dict_cache", {}, raising=False)


def _validate(
    graphs: list[tuple[rdflib.Graph, bool]] | None, paths: list[str], shapes: str
) -> list[checking.Finding]:
    def load(version: Any) -> tuple[Any, rdflib.Graph]:
        schema, _ = _CORE.load_validation_data(version)
        return schema, rdflib.Graph().parse(data=shapes, format="turtle")

    def check(graph: rdflib.Graph, *args: Any) -> Any:
        if graphs is not None:
            held = rdflib.Graph()
            held += graph
            graphs.append((held, args[-1]))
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
    """In this run and the one before."""
    paths = [_sbom(tmp_path, number) for number in range(3)]
    for _ in range(2):
        _validate(graphs, paths, _SHAPES)
    labels = [_labels(graph) for graph, _ in graphs]
    assert len(labels) == 6
    assert len(set().union(*labels)) == sum(map(len, labels)) == 6
    document = _CORE.Document.load(paths[0])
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
    _restart_runs(monkeypatch)
    paths = [_sbom(tmp_path, 0), _sbom(tmp_path, 1, label)]
    found = _validate(graphs, paths, _SHAPES)
    shown = [re.findall(r"Focus Node: (.*)", text) for _, _, text in found]
    assert shown == [["_:c"], [label]]
    first, second = (_labels(graph) for graph, _ in graphs)
    assert not (first | {"c"}) & (second | {label.removeprefix("_:")})


@pytest.mark.usefixtures("graphs")
@pytest.mark.parametrize(
    "comment",
    [
        "see c-loom-1-0",
        {"@value": "x", "@type": "https://example.org/t-loom-1-0"},
        {"@value": "x", "@language": "en-loom-1-0"},
    ],
    ids=["text", "datatype", "language"],
)
def test_a_text_with_such_an_ending_is_shown_as_stated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, comment: str | dict[str, str]
) -> None:
    """A finding quotes a comment that is in no label."""
    _restart_runs(monkeypatch)
    path = Path(_sbom(tmp_path, 0))
    sbom = json.loads(path.read_bytes())
    info = next(e for e in sbom["@graph"] if e["type"] == "CreationInfo")
    info["comment"] = comment
    write_json(tmp_path, path.name, sbom)
    *_, (_, kind, text) = _validate(None, [str(path)], _SHAPES)
    assert kind == "shacl"
    assert re.search(r"\b(c|t|en)-loom-1-0\b", text)


@pytest.mark.usefixtures("graphs")
def test_each_place_of_a_label_is_shown_as_stated(tmp_path: Path) -> None:
    """One finding has the node as what it is about and as the value refused."""
    shapes = f"{_SHAPES}core:CreationInfo sh:nodeKind sh:IRI .\n"
    found = _validate(None, [_sbom(tmp_path, 0)], shapes)
    (text,) = [text for _, _, text in found if "Node Kind" in text]
    assert re.findall(r"(Focus|Value) Node: (.*)", text) == [
        ("Focus", "_:c"),
        ("Value", "_:c"),
    ]


def test_the_merged_check_joins_equal_labels(
    tmp_path: Path, graphs: list[tuple[rdflib.Graph, bool]]
) -> None:
    """Two documents that share a label are one node there, shown with it, and
    no two merged checks share a label."""
    shapes = _SHAPES.replace("<https://example.org/none>", "core:created")
    shapes = shapes.replace("sh:minCount", "sh:maxCount")
    paths = [_sbom(tmp_path, number) for number in range(2)]
    for _ in range(2):
        ((source, _, text),) = _validate(graphs, paths, shapes)
        assert source == "(merged)"
        assert set(re.findall(r'"(20\d\d)-01-01', text)) == {"2000", "2001"}
        assert "Focus Node: _:c\n" in text
    assert [alone for _, alone in graphs] == [True, True, False] * 2
    labels = [_labels(graph) for graph, _ in graphs]
    assert [len(own) for own in labels] == [1] * 6
    assert len(set().union(*labels)) == 6


@pytest.fixture(name="_quick")
def _quick_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """The validator with few shapes and its schema checked once, for many runs."""
    use_offline_model(monkeypatch)
    version = _CORE.find_version(small_sbom()["@context"])
    schema, _ = _CORE.load_validation_data(version)
    validator = _CORE.schema_validator(schema)
    shapes = rdflib.Graph().parse(data=_SHAPES, format="turtle")
    monkeypatch.setattr(_CORE, "load_validation_data", lambda _: (schema, shapes))
    monkeypatch.setattr(_CORE, "schema_validator", lambda _: validator)


@pytest.mark.usefixtures("_quick")
def test_documents_checked_one_by_one_are_kept_apart(tmp_path: Path) -> None:
    """In one process, as ``validate-wheel`` does."""
    for number in range(60):
        ((_, _, text),) = checking.validate_documents(
            _CORE, [_sbom(tmp_path, number)], check_merged=False
        )
        assert re.findall(r'"(20\d\d)-01-01', text) == [str(2000 + number)]
        assert "Focus Node: _:c\n" in text


@pytest.mark.usefixtures("_quick")
def test_validate_wheel_describes_each_wheel_by_its_own_sbom(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    wheels = []
    for number in range(60):
        wheel = _make_dummy_wheel(tmp_path, f"p{number}", "1.0.0")
        text = Path(_sbom(tmp_path, number)).read_text(encoding="utf-8")
        _embed_sbom_entry(wheel, "s.spdx3.json", text)
        wheels.append(str(wheel))
    monkeypatch.setattr("sys.argv", ["loom", "validate-wheel", *wheels])
    assert __main__.main() == 1
    years = re.findall(r'"(20\d\d)-01-01', capsys.readouterr().err)
    assert years == [str(2000 + number) for number in range(60)]
