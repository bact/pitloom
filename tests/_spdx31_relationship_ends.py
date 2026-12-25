# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Apply the SPDX 3.1 draft's relationship-end rules to a 3.0.1 SBOM.

The draft model has ``sh:sparql`` rules on ``Relationship`` saying which
class a relationship type needs, and which types its ``from`` and ``to``
must have; the 3.0.1 model has none. A test tool only: the model is a
draft, so a finding is information, never a gate on a user.

A rule reads only the relationship's own classes and type, and the classes
and ``relationshipType`` of its two ends. So each distinct combination is
checked once, on a small made-up graph, whatever the size of the SBOM
(``pyshacl`` over a whole large SBOM does not finish in minutes).

See also: tests/fixtures/spdx-model/README.md,
working-docs/implementation/validator-limits.md.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

import pyshacl
from rdflib import OWL, RDF, RDFS, BNode, Graph, Namespace, URIRef
from rdflib.term import Node

_MODEL_DIR = Path(__file__).parent / "fixtures" / "spdx-model"
MODEL = _MODEL_DIR / "v3.1-dev" / "spdx-model.ttl"
_CONTEXT = _MODEL_DIR / "v3.0.1" / "spdx-context.jsonld"

_OLD = "https://spdx.org/rdf/3.0.1/terms/"
_NEW = "https://spdx.org/rdf/3/terms/"
_SH = Namespace("http://www.w3.org/ns/shacl#")
_CORE = Namespace(_NEW + "Core/")
_EX = Namespace("https://example.org/case/")

# What a rule can read of a node: its classes and its relationshipType.
_End = tuple[tuple[Node, ...], tuple[Node, ...]]
_Case = tuple[_End, _End, _End]


@functools.lru_cache(maxsize=1)
def _model() -> tuple[Graph, Graph, Graph]:
    """The whole draft model, its rules as one shape, its class hierarchy."""
    model = Graph().parse(MODEL, format="turtle")
    shapes = Graph()
    for prefix, namespace in (("rdf", RDF), ("rdfs", RDFS), ("sh", _SH)):
        shapes.bind(prefix, namespace)
    shape = _EX.RelationshipRules
    shapes.add((shape, RDF.type, _SH.NodeShape))
    shapes.add((shape, _SH.targetClass, _EX.Case))
    for rule in model.objects(_CORE.Relationship, _SH.sparql):
        shapes.add((shape, _SH.sparql, rule))
        for triple in model.triples((rule, None, None)):
            shapes.add(triple)
    hierarchy = Graph()
    for triple in model.triples((None, RDFS.subClassOf, None)):
        hierarchy.add(triple)
    return model, shapes, hierarchy


def rule_count() -> int:
    """How many rules the draft has on ``Relationship``."""
    return sum(1 for _ in _model()[1].objects(_EX.RelationshipRules, _SH.sparql))


def _expand(sbom: str) -> Graph:
    """The SBOM as triples in the draft's namespace, without network access."""
    document = json.loads(sbom)
    document["@context"] = json.loads(_CONTEXT.read_bytes())["@context"]
    graph = Graph()
    for triple in Graph().parse(data=json.dumps(document), format="json-ld"):
        subject, predicate, obj = (
            URIRef(_NEW + term[len(_OLD) :])
            if isinstance(term, URIRef) and term.startswith(_OLD)
            else term
            for term in triple
        )
        graph.add((subject, predicate, obj))
    return graph


def _end(graph: Graph, node: Node) -> _End:
    types = set(graph.objects(node, RDF.type))
    if not types:  # an individual of the model, such as NoAssertionLicense
        model = _model()[0]
        for name in (node, *model.subjects(OWL.sameAs, node)):
            types.update(model.objects(name, RDF.type))
        types.discard(OWL.NamedIndividual)
    return (
        tuple(sorted(types, key=str)),
        tuple(sorted(graph.objects(node, _CORE.relationshipType), key=str)),
    )


def _cases(graph: Graph) -> list[_Case]:
    found: set[_Case] = set()
    for relationship in graph.subjects(_CORE.relationshipType, None):
        own = _end(graph, relationship)
        for source in graph.objects(relationship, _CORE["from"]):
            for target in graph.objects(relationship, _CORE.to):
                found.add((own, _end(graph, source), _end(graph, target)))
    return sorted(found, key=str)


def _add_node(graph: Graph, node: Node, end: _End) -> None:
    for kind in end[0]:
        graph.add((node, RDF.type, kind))
    for relationship_type in end[1]:
        graph.add((node, _CORE.relationshipType, relationship_type))


def _names(end: _End) -> str:
    names = [str(kind).removeprefix(_NEW).split("/")[-1] for kind in end[0]]
    return "+".join(names) or "(no type)"


def relationship_end_findings(sbom: str) -> list[str]:
    """One line per rule broken and per combination breaking it, sorted:
    ``<rule message> | <class> from <classes> to <classes>``."""
    _, shapes, hierarchy = _model()
    cases = _cases(_expand(sbom))
    data = Graph()
    lines: dict[Node, str] = {}
    for own, source, target in cases:
        case, start, stop = BNode(), BNode(), BNode()
        data.add((case, RDF.type, _EX.Case))
        data.add((case, _CORE["from"], start))
        data.add((case, _CORE.to, stop))
        _add_node(data, case, own)
        _add_node(data, start, source)
        _add_node(data, stop, target)
        lines[case] = f"{_names(own)} from {_names(source)} to {_names(target)}"
    _, report, _ = pyshacl.validate(data, shacl_graph=shapes, ont_graph=hierarchy)
    assert isinstance(report, Graph), report
    return sorted(
        {
            f"{report.value(result, _SH.resultMessage)} | {lines[node]}"
            for result in report.objects(None, _SH.result)
            for node in report.objects(result, _SH.focusNode)
        }
    )
