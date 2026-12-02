# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The datasets a base model's own card states, in SPDX 3.0.1: relationships
from the base model's package (a stub, or the document's own model it is),
never from the model that names the base; one package per dataset in a
document; the same on every assembler.

See also: tests/assemble/test_ai_lineage.py (the edges),
tests/extract/remote/test_huggingface_base.py (the read) and
tests/enrich/test_base_datasets.py (the gate).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from collections.abc import Sequence

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.ai import add_ai_models
from pitloom.assemble.spdx3.document import build_enrichment_fragment, build_model
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model import BaseModelReference
from pitloom.core.creation import CreationMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

pytestmark = pytest.mark.platform

_CREATION = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_EDGE = tuple[str, str, str | None]  # from name, to name, comment


def _ds(
    name: str, role: str = "trainedOn", version: str | None = None
) -> DatasetReference:
    return DatasetReference(role, DatasetMetadata(name=name, version=version))


def _base(
    model_id: str, *names: str, datasets: bool = True, relation: str | None = None
) -> BaseModelReference:
    return BaseModelReference(
        model_id,
        relation=relation,
        datasets=[_ds(n) for n in names] if datasets else None,
    )


def _model(
    name: str, bases: Sequence[BaseModelReference] = (), own: Sequence[str] = ()
) -> AiModelMetadata:
    return AiModelMetadata(
        name=name, base_models=list(bases), datasets=[_ds(n) for n in own]
    )


def _project(models: Sequence[AiModelMetadata]) -> Spdx3JsonExporter:
    exporter = Spdx3JsonExporter()
    add_ai_models(
        list(models), "urn:main", {}, _make_ci(), _DOC_NAME, _DOC_UUID, exporter
    )
    return exporter


def _single(model: AiModelMetadata) -> Spdx3JsonExporter:
    return build_model(model, _CREATION)


def _names(exporter: Spdx3JsonExporter) -> dict[str, str]:
    """Each AI or dataset package's id -> its name."""
    return {
        str(o.spdxId): str(o.name)
        for o in exporter.object_set.objects
        if isinstance(o, (spdx3.ai_AIPackage, spdx3.dataset_DatasetPackage))
    }


def _datasets(exporter: Spdx3JsonExporter) -> list[str]:
    return sorted(
        str(o.name)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.dataset_DatasetPackage)
    )


def _edges(exporter: Spdx3JsonExporter, kind: str = "trainedOn") -> list[_EDGE]:
    """The relationships of type *kind*: (from, to, comment), by name, sorted."""
    names = _names(exporter)
    return sorted(
        (names[str(r.from_)], names[str(t)], r.comment)
        for r in exporter.object_set.objects
        if isinstance(r, spdx3.Relationship)
        and r.relationshipType == getattr(spdx3.RelationshipType, kind)
        for t in r.to
    )


@pytest.mark.parametrize("single", [False, True], ids=["project", "model"])
def test_a_bases_datasets_hang_from_the_base_never_the_model(single: bool) -> None:
    model = _model("ft", [_base("org/base", "o/d", "o/e", relation="finetune")])
    exporter = _single(model) if single else _project([model])
    assert _datasets(exporter) == ["o/d", "o/e"]
    assert _edges(exporter) == [("org/base", "o/d", None), ("org/base", "o/e", None)]
    # the fine-tune is a descendant of the base, and trained on nothing
    assert [(f, t) for f, t, _ in _edges(exporter, "descendantOf")] == [
        ("ft", "org/base")
    ]


@pytest.mark.parametrize(
    "datasets",
    [None, []],
    ids=["unread", "read-and-none"],
)
def test_a_base_with_no_datasets_adds_no_dataset_elements(
    datasets: list[DatasetReference] | None,
) -> None:
    base = BaseModelReference("org/base", datasets=datasets)
    exporter = _project([_model("ft", [base])])
    assert _datasets(exporter) == []
    assert _edges(exporter) == []
    assert [(f, t) for f, t, _ in _edges(exporter, "descendantOf")] == [
        ("ft", "org/base")
    ]


def test_a_dataset_the_model_and_its_base_both_name_is_one_package() -> None:
    model = _model("ft", [_base("org/base", "O/Shared", "o/only")], own=["o/shared"])
    for exporter in (_project([model]), _single(model)):
        assert len(_datasets(exporter)) == 2
        assert _edges(exporter) == [
            ("ft", "o/shared", None),
            ("org/base", "o/only", None),
            ("org/base", "o/shared", None),
        ]


def test_two_bases_naming_one_dataset_share_its_package() -> None:
    model = _model("merge", [_base("org/a", "o/d"), _base("org/b", "o/d", "o/e")])
    exporter = _project([model])
    assert _datasets(exporter) == ["o/d", "o/e"]
    assert _edges(exporter) == [
        ("org/a", "o/d", None),
        ("org/b", "o/d", None),
        ("org/b", "o/e", None),
    ]


def test_a_base_two_models_name_is_drawn_once() -> None:
    models = [
        _model("one", [_base("org/base", "o/d")]),
        _model("two", [_base("org/base", "o/d")]),
    ]
    exporter = _project(models)
    assert _datasets(exporter) == ["o/d"]
    assert _edges(exporter) == [("org/base", "o/d", None)]


@pytest.mark.parametrize("order", ["base-first", "base-last"])
def test_a_base_that_is_a_model_of_the_run_gets_them_without_a_repeat(
    order: str,
) -> None:
    real = _model("org/base", own=["o/d"])
    real.datasets.append(_ds("o/own", "finetunedOn"))
    ft = _model("org/ft", [_base("org/base", "o/d", "o/new", "o/own")])
    exporter = _project([real, ft] if order == "base-first" else [ft, real])
    names = list(_names(exporter).values())
    assert names.count("org/base") == 1  # no stub beside the real package
    assert _datasets(exporter) == ["o/d", "o/new", "o/own"]
    # its own relationships stay as they were (o/own: finetunedOn, as trainedOn
    # with a comment); the base's statement adds only o/new
    assert _edges(exporter) == [
        ("org/base", "o/d", None),
        ("org/base", "o/new", None),
        ("org/base", "o/own", "dataset_role:finetunedOn"),
    ]


def test_the_routes_give_the_same_relationships() -> None:
    model = _model(
        "ft",
        [
            _base("org/base", "o/d", "o/e"),
            _base("org/b2", "o/e"),
            _base("x", datasets=False),
        ],
        own=["o/e", "o/own"],
    )
    project, single = _project([model]), _single(model)
    for kind in ("trainedOn", "descendantOf"):
        assert _edges(project, kind) == _edges(single, kind)
    assert _datasets(project) == _datasets(single)


def test_the_output_is_the_same_on_every_run() -> None:
    def sbom() -> str:
        model = _model(
            "ft", [_base("org/base", "o/d", "o/e"), _base("org/b2", "o/e", "o/f")]
        )
        return _single(model).to_json()

    first = sbom()
    assert first == sbom()
    assert "o/f" in first  # not a vacuous pass


def test_only_a_base_datasets_still_declares_the_dataset_profile() -> None:
    sbom = json.loads(_single(_model("ft", [_base("org/base", "o/d")])).to_json())
    (document,) = [e for e in sbom["@graph"] if e["type"] == "SpdxDocument"]
    assert "dataset" in document["profileConformance"]
    bare = json.loads(_single(_model("ft", [_base("org/base")])).to_json())
    (plain,) = [e for e in bare["@graph"] if e["type"] == "SpdxDocument"]
    assert "dataset" not in plain["profileConformance"]


def test_the_datasets_a_run_read_are_in_the_enrichment_fragment_under_its_info() -> (
    None
):
    model = _model("ft", [_base("org/base", "o/d", relation="finetune")])
    result = EnrichmentResult(
        source_name="base-model-datasets",
        fields=[
            EnrichedField(
                field="base_model_datasets:org/base",
                before=None,
                after="o/d",
                role="declared",
                source="Source: Hugging Face Hub",
            )
        ],
    )
    exporter = build_enrichment_fragment(model, [result], _CREATION)
    packages = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, (spdx3.ai_AIPackage, spdx3.dataset_DatasetPackage))
    ]
    assert sorted(str(p.name) for p in packages) == ["o/d", "org/base"]
    # the file states the base: no descendantOf here, the base document has it
    names = _names(exporter)
    trained = [
        (names.get(str(r.from_)), names[str(t)])
        for r in exporter.object_set.objects
        if isinstance(r, spdx3.Relationship)
        and r.relationshipType == spdx3.RelationshipType.trainedOn
        for t in r.to
    ]
    assert trained == [("org/base", "o/d")]
    assert not [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Relationship)
        and o.relationshipType == spdx3.RelationshipType.descendantOf
    ]
    # elements of the run carry its creation info, not the document's
    dataset = next(p for p in packages if isinstance(p, spdx3.dataset_DatasetPackage))
    base = next(p for p in packages if isinstance(p, spdx3.ai_AIPackage))
    assert dataset.creationInfo is not None and base.creationInfo is not None
    assert dataset.creationInfo is base.creationInfo


def _versioned(model_id: str, *entries: tuple[str, str | None]) -> BaseModelReference:
    return BaseModelReference(
        model_id, datasets=[_ds(name, version=version) for name, version in entries]
    )


def _dataset_versions(exporter: Spdx3JsonExporter) -> list[tuple[str, str]]:
    """Each dataset package: (name, version, ``""`` for none), sorted."""
    return sorted(
        (str(o.name), str(o.software_packageVersion or ""))
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.dataset_DatasetPackage)
    )


@pytest.mark.parametrize(
    ("own", "stated"),
    [
        pytest.param(None, "v2", id="model-unversioned-base-versioned"),
        pytest.param("v2", None, id="model-versioned-base-unversioned"),
        pytest.param("v1", "v2", id="two-versions"),
    ],
)
def test_a_base_dataset_reuses_a_package_only_on_an_exact_version(
    own: str | None, stated: str | None
) -> None:
    model = AiModelMetadata(
        name="ft",
        base_models=[_versioned("org/base", ("o/x", stated))],
        datasets=[_ds("o/x", version=own)],
    )
    for exporter in (_project([model]), _single(model)):
        # two packages: the base's version is never folded into the model's
        assert _dataset_versions(exporter) == sorted(
            [("o/x", own or ""), ("o/x", stated or "")]
        )
        names = _names(exporter)
        froms = sorted(
            (names[str(r.from_)], str(t))
            for r in exporter.object_set.objects
            if isinstance(r, spdx3.Relationship)
            and r.relationshipType == spdx3.RelationshipType.trainedOn
            for t in r.to
        )
        assert len({to for _, to in froms}) == 2  # each edge to its own package


def test_an_unversioned_base_dataset_does_not_bind_to_the_first_version() -> None:
    def sbom(first: str, second: str) -> list[tuple[str, str | None]]:
        models = [
            _model("a", own=[]),
            _model("b", [_versioned("org/base", ("o/x", None))]),
        ]
        models[0].datasets = [_ds("o/x", version=first), _ds("o/x", version=second)]
        exporter = _project(models)
        names = _names(exporter)
        versions = {
            str(o.spdxId): o.software_packageVersion
            for o in exporter.object_set.objects
            if isinstance(o, spdx3.dataset_DatasetPackage)
        }
        return sorted(
            (names[str(r.from_)], versions[str(t)])
            for r in exporter.object_set.objects
            if isinstance(r, spdx3.Relationship)
            and r.relationshipType == spdx3.RelationshipType.trainedOn
            for t in r.to
            if names[str(r.from_)] == "org/base"
        )

    # the base's unversioned entry is its own package, whatever the order
    assert sbom("v1", "v2") == sbom("v2", "v1") == [("org/base", None)]
