# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard for the ``escapes=`` collector: every statement writer a
model reaches hands it on. A model with a bidi control in one source a
statement about it reads (its metadata, its licence, a dataset's metadata,
a licence normalised onto an element made earlier, an enrichment change),
one case per source as subjects repeat, is built on the project route, the
model route and the enrichment-fragment route (which holds no model
package: only its dataset and enrichment statements); the subjects of the
Annotations escaped and reachable from the model are exactly the subjects
its collector noted. A statement-writing call (package, dataset, licence,
enrichment annotation) made without ``escapes=`` drops its subject here;
the ``finish``/``escaped_properties`` sites are guarded by other tests.

See also: tests/assemble/test_display_text_related.py (the warning's
labels), tests/test_statement_escape_surfaces.py (each CLI surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import (
    _display_text,
    _document_enrichment,
    _document_model,
    ai,
)
from pitloom.assemble.spdx3._document_enrichment import build_enrichment_fragment
from pitloom.assemble.spdx3._document_model import (
    _ai_model_identity,
)
from pitloom.assemble.spdx3.ai import add_ai_models
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.provenance import ProvenanceConfig
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract.license_refs import classifier_expression
from tests._assembling import build_model

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

_RLO = "\u202e"
_CONFIG = ProvenanceConfig(format="annotation")
_PACKAGE = "ai_AIPackage"
_DATASET = "dataset_DatasetPackage"
_EXPRESSION = "simplelicensing_LicenseExpression"
_TEXT = "simplelicensing_SimpleLicensingText"
# The model's licence per case: an id, a text, classifier names
_LICENCES = {
    "licence": "Apache-2.0",
    "licence-text": "Own terms v1",
    "classifier": classifier_expression(["Foo Licence", "Bar Licence"]),
}


def _dataset(name: str, licence: str, sources: dict[str, str]) -> DatasetReference:
    return DatasetReference(
        relationship_type="training",
        metadata=DatasetMetadata(
            name=name, creator="c", license=licence, provenance=sources
        ),
    )


def _model(case: str) -> AiModelMetadata:
    """A model whose only control is in the source *case* names. Dataset
    ``d``'s ``MIT`` comes first, so ``e``'s ``mit`` reuses its element and
    notes the normalisation on ``e``'s licence relationship."""
    mark = {case: _RLO}
    return AiModelMetadata(
        name="m",
        license=_LICENCES.get(case, "Apache-2.0"),
        provenance={
            "name": f"Source: m{mark.get('metadata', '')}.gguf",
            "license": f"Source: l{_RLO if case in _LICENCES else ''}.gguf",
        },
        datasets=[
            _dataset("d", "MIT", {"name": f"Source: d{mark.get('dataset', '')}"}),
            _dataset("e", "mit", {"license": f"Source: e{mark.get('relation', '')}"}),
        ],
    )


def _enrichment(case: str, datasets: bool = False) -> list[EnrichmentResult]:
    """One enrichment change; *datasets* adds the two dataset elements it
    creates (the enrichment-fragment route builds only those)."""
    after = f"s{_RLO}" if case == "enrichment" else "s"
    fields = [EnrichedField("summary", None, after, "detected", "Source: README")]
    if datasets:
        fields += [
            EnrichedField(f"datasets:{name}", None, name, "detected", "Source: README")
            for name in ("d", "e")
        ]
    return [EnrichmentResult(source_name="readme", fields=fields)]


# The source holding the control: the kinds of subject escaped
_CASES = {
    "metadata": {_PACKAGE},
    "licence": {_PACKAGE, _EXPRESSION},
    "licence-text": {_PACKAGE, _TEXT},
    "classifier": {_PACKAGE, _TEXT, _EXPRESSION},
    "dataset": {_DATASET},
    "relation": {_DATASET, "Relationship"},
    "enrichment": {_PACKAGE},
}


class _Spy(_display_text.StatementEscapes):
    """A collector that records itself on creation."""

    made: list[_display_text.StatementEscapes] = []

    def __init__(self) -> None:
        super().__init__()
        _Spy.made.append(self)


def _reachable(objects: list[Any], start: str) -> set[str]:
    """*start* and every element its relationships reach, transitively,
    with those relationships and the texts a licence expression maps a
    ``LicenseRef-`` to."""
    edges: dict[str, list[str]] = {}
    for obj in objects:
        if isinstance(obj, spdx3.Relationship):
            rel_id = str(obj.spdxId)
            edges.setdefault(str(obj.from_), []).append(rel_id)
            edges[rel_id] = [str(t) for t in obj.to]
        for entry in getattr(obj, "simplelicensing_customIdToUri", None) or []:
            edges.setdefault(str(obj.spdxId), []).append(str(entry.value))
    seen: set[str] = set()
    todo = [start]
    while todo:
        node = todo.pop()
        if node not in seen:
            seen.add(node)
            todo += edges.get(node, [])
    return seen


def _project_route(case: str) -> tuple[list[Any], str]:
    exporter = Spdx3JsonExporter()
    model_ids = add_ai_models(
        [_model(case)],
        "urn:main",
        {},
        _make_ci(),
        _DOC_NAME,
        _DOC_UUID,
        exporter,
        provenance_config=_CONFIG,
        enrichment_results_by_model=[_enrichment(case)],
    )
    assert len(model_ids) == 1
    return list(exporter.object_set.objects), model_ids[0]


def _model_route(case: str) -> tuple[list[Any], str]:
    exporter = build_model(
        _model(case),
        CreationMetadata(creation_datetime="2026-01-01T00:00:00Z"),
        provenance=_CONFIG,
        enrichment_results=_enrichment(case),
    )
    objects = list(exporter.object_set.objects)
    (model_id,) = [
        str(o.spdxId)
        for o in objects
        if isinstance(o, spdx3.ai_AIPackage) and o.name == "m"
    ]
    return objects, model_id


def _fragment_route(case: str) -> tuple[list[Any], str]:
    exporter = build_enrichment_fragment(
        _model(case),
        _enrichment(case, datasets=True),
        CreationMetadata(creation_datetime="2026-01-01T00:00:00Z"),
    )
    _, _, model_id = _ai_model_identity(_model(case))
    return list(exporter.object_set.objects), model_id


_ROUTES = {
    "project": (ai, _project_route),
    "model": (_document_model, _model_route),
    "fragment": (_document_enrichment, _fragment_route),
}
# The fragment holds no model package, licence element or text
_NOT_IN_FRAGMENT = {_PACKAGE, _EXPRESSION, _TEXT}


# The fragment writes no statement about the model's own metadata or licence
_PAIRS = [
    (route, case)
    for route in _ROUTES
    for case in _CASES
    if route != "fragment" or case in ("dataset", "relation", "enrichment")
]


@pytest.mark.parametrize(("route", "case"), _PAIRS)
def test_every_escaped_statement_of_a_model_is_noted(
    route: str, case: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, build = _ROUTES[route]
    monkeypatch.setattr(_Spy, "made", [])
    monkeypatch.setattr(module, "StatementEscapes", _Spy)
    objects, model_id = build(case)
    reachable = _reachable(objects, model_id)
    escaped = {
        str(o.subject)
        for o in objects
        if isinstance(o, spdx3.Annotation)
        and "\\u202e" in str(o.statement)
        and str(o.subject) in reachable
    }
    kinds = {type(o).__name__ for o in objects if getattr(o, "spdxId", None) in escaped}
    expected = _CASES[case]
    if route == "fragment":
        expected = expected - _NOT_IN_FRAGMENT
    assert escaped  # not vacuous: the case's statements escaped
    assert kinds == expected
    assert len(_Spy.made) == 1  # one collector per model
    assert _Spy.made[0].subjects == escaped
