# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's base models, model family and converted-from model in SPDX
3.0.1, through both assemblers (a project's ``add_ai_models`` and ``loom
model``'s ``build_model``).

See also: :mod:`tests.assemble.test_assemble_ai` (one base model: stub,
cache, comment) and :mod:`tests.core.test_base_model` (the record).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from collections.abc import Sequence

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.ai import add_ai_models
from pitloom.assemble.spdx3.document import build_enrichment_fragment, build_model
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model import BaseModelReference
from pitloom.core.creation import CreationMetadata
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.logging_config import CODE_ATTR

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

_CREATION = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")


def _project(models: Sequence[AiModelMetadata]) -> Spdx3JsonExporter:
    """The models as a project's assembler adds them."""
    exporter = Spdx3JsonExporter()
    add_ai_models(
        list(models), "urn:main", {}, _make_ci(), _DOC_NAME, _DOC_UUID, exporter
    )
    return exporter


def _of(exporter: Spdx3JsonExporter, kind: type[spdx3.Element]) -> list[spdx3.Element]:
    return [o for o in exporter.object_set.objects if isinstance(o, kind)]


def _lineage(exporter: Spdx3JsonExporter) -> list[spdx3.Relationship]:
    rels = [
        r
        for r in _of(exporter, spdx3.Relationship)
        if isinstance(r, spdx3.Relationship)
    ]
    lineage = [
        r for r in rels if r.relationshipType == spdx3.RelationshipType.descendantOf
    ]
    # by the number ending the id: the order they were drawn
    return sorted(lineage, key=lambda r: int(str(r.spdxId).rsplit("-", 1)[-1]))


def _to(edge: spdx3.Relationship) -> str:
    """The one element *edge* points to, by id."""
    (target,) = edge.to
    return str(target)


def _named(exporter: Spdx3JsonExporter) -> dict[str, spdx3.ai_AIPackage]:
    return {
        str(p.name): p
        for p in _of(exporter, spdx3.ai_AIPackage)
        if isinstance(p, spdx3.ai_AIPackage)
    }


def _named_all(exporter: Spdx3JsonExporter) -> list[tuple[str, spdx3.ai_AIPackage]]:
    """Every model package with its name (two may share one)."""
    return [
        (str(p.name), p)
        for p in _of(exporter, spdx3.ai_AIPackage)
        if isinstance(p, spdx3.ai_AIPackage)
    ]


def _model(
    name: str, *refs: BaseModelReference, model_family: str | None = None
) -> AiModelMetadata:
    return AiModelMetadata(name=name, base_models=list(refs), model_family=model_family)


def test_one_edge_per_base_model_in_stated_order_with_its_kind() -> None:
    model = _model(
        "merged",
        BaseModelReference("org/b", relation="merge"),
        BaseModelReference("org/a"),
        BaseModelReference("org/c", relation="merge"),
    )
    exporter = _project([model])
    packages = _named(exporter)
    edges = _lineage(exporter)
    assert [packages_name(packages, _to(e)) for e in edges] == ["b", "a", "c"]
    assert [e.comment for e in edges] == [
        "base_model_relation:merge",
        None,  # no kind stated: no comment
        "base_model_relation:merge",
    ]
    # the end types: a model package descends from a model package
    for edge in edges:
        assert edge.from_ == require_spdx_id(packages["merged"])
        assert isinstance(exporter.object_set.find_by_id(_to(edge)), spdx3.ai_AIPackage)


def packages_name(packages: dict[str, spdx3.ai_AIPackage], spdx_id: str) -> str:
    return next(name for name, pkg in packages.items() if pkg.spdxId == spdx_id)


def test_two_versions_of_one_base_are_two_packages() -> None:
    model = _model(
        "m",
        BaseModelReference("org/base", version="1.0"),
        BaseModelReference("org/base"),  # no version stated
        BaseModelReference("org/base", version="2.0"),
    )
    exporter = _project([model])
    stubs = [p for name, p in _named_all(exporter) if name == "base"]
    versions = sorted(str(p.software_packageVersion) for p in stubs)
    assert versions == ["1.0", "2.0", "None"]
    assert len({p.spdxId for p in stubs}) == 3
    assert len(_lineage(exporter)) == 3


@pytest.mark.parametrize("base_first", [True, False], ids=["base-first", "base-later"])
def test_a_base_that_is_a_model_of_the_document_is_that_package(
    base_first: bool,
) -> None:
    """In either order of the scan, two models naming one base (in two
    spellings) and the base itself scanned: no stub, one element."""
    base = AiModelMetadata(
        name="gpt2", extra_data={"hf.model_id": "openai-community/gpt2"}
    )
    tuned = [
        _model(f"tuned-{i}", BaseModelReference(spelling, relation="finetune"))
        for i, spelling in enumerate(("openai-community/gpt2", "OpenAI-Community/GPT2"))
    ]
    exporter = _project([base, *tuned] if base_first else [*tuned, base])
    packages = _named(exporter)
    assert sorted(packages) == ["gpt2", "tuned-0", "tuned-1"]
    edges = _lineage(exporter)
    assert [_to(e) for e in edges] == [packages["gpt2"].spdxId] * 2


def test_a_model_naming_itself_draws_no_edge() -> None:
    model = AiModelMetadata(
        name="me",
        extra_data={"hf.model_id": "org/me"},
        base_models=[BaseModelReference("org/me")],
    )
    assert not _lineage(_project([model]))


def _family(pkg: spdx3.ai_AIPackage) -> list[str]:
    return [
        str(e.value)
        for e in pkg.ai_hyperparameter
        if isinstance(e, spdx3.DictionaryEntry) and e.key == "model_family"
    ]


@pytest.mark.parametrize(
    ("family", "hyperparameters", "expected"),
    [
        ("llama", {}, ["llama"]),
        (None, {}, []),
        ("  ", {}, []),
        ("llama", {"model_family": "stated"}, ["stated"]),  # a stated key kept
    ],
    ids=["family", "none", "blank", "stated-key"],
)
def test_the_model_family_is_a_hyperparameter(
    family: str | None, hyperparameters: dict[str, object], expected: list[str]
) -> None:
    model = AiModelMetadata(
        name="m", model_family=family, hyperparameters=dict(hyperparameters)
    )
    for exporter in (_project([model]), build_model(model, _CREATION)):
        assert _family(_named(exporter)["m"]) == expected


def test_the_converted_from_model_is_a_web_page_never_a_relationship() -> None:
    source = BaseModelReference(
        "o/m", url="https://example.org/paper", repo_url="https://huggingface.co/o/m"
    )
    same = BaseModelReference(
        "o/m", url="https://h.example/o/m", repo_url="https://h.example/o/m"
    )
    for converted, expected in (
        (
            source,
            [
                ("Source model page", "https://example.org/paper"),
                ("Source model repository", "https://huggingface.co/o/m"),
            ],
        ),
        (same, [("Source model page", "https://h.example/o/m")]),  # one link once
    ):
        exporter = _project([AiModelMetadata(name="m", converted_from=converted)])
        refs = _named(exporter)["m"].externalRef
        assert [
            (r.comment, r.locator[0]) for r in refs if isinstance(r, spdx3.ExternalRef)
        ] == expected
        assert len(refs) == len(expected)
        assert not _lineage(exporter)


def test_both_assemblers_draw_the_same_lineage() -> None:
    """Drift guard: the project route and ``loom model``'s route give the same
    edges, stubs and comments for one model."""

    def model() -> AiModelMetadata:
        return _model(
            "m",
            BaseModelReference("org/a", relation="finetune"),
            BaseModelReference("org/b", version="3"),
            model_family="fam",
        )

    shapes = []
    for exporter in (_project([model()]), build_model(model(), _CREATION)):
        packages = _named(exporter)
        shapes.append(
            (
                [
                    (packages_name(packages, _to(e)), e.comment)
                    for e in _lineage(exporter)
                ],
                sorted(packages),
                _family(packages["m"]),
            )
        )
    assert shapes[0] == shapes[1]
    assert len(shapes[0][0]) == 2


def test_a_base_model_the_card_added_is_drawn_under_the_enrichment_run() -> None:
    model = _model("m", BaseModelReference("org/file"), BaseModelReference("org/card"))
    result = EnrichmentResult(
        "readme",
        [
            EnrichedField(
                "base_models:org/card",
                None,
                "org/card",
                "declared",
                "Source: README.md",
            )
        ],
    )
    exporter = build_model(model, _CREATION, enrichment_results=[result])
    packages = _named(exporter)
    doc_ci = packages["m"].creationInfo
    by_target = {packages_name(packages, _to(e)): e for e in _lineage(exporter)}
    assert by_target["file"].creationInfo is doc_ci
    assert by_target["card"].creationInfo is not doc_ci
    assert packages["card"].creationInfo is by_target["card"].creationInfo


def _card_added(model_id: str) -> EnrichmentResult:
    """An enrichment run that added the base model *model_id*."""
    return EnrichmentResult(
        "readme",
        [
            EnrichedField(
                f"base_models:{model_id}",
                None,
                model_id,
                "declared",
                "Source: README.md",
            )
        ],
    )


@pytest.mark.parametrize(
    ("hub_id", "named"),
    [
        ("org/me", "org/me"),
        ("org/me", "ORG/Me"),
        ("org/me", "https://huggingface.co/org/me"),
        (None, "me"),  # no Hub id: its own name
    ],
    ids=["same", "letter-case", "hub-page", "by-name"],
)
def test_both_routes_seed_the_model_itself(hub_id: str | None, named: str) -> None:
    """Drift guard over ``build_model`` and ``loom enrich``'s fragment: a
    card base that names the model itself (an element already) is its
    package: no stub, no edge, on either route. No catalogued line fits
    "left out: names itself", so it is DEBUG only."""
    extra = {} if hub_id is None else {"hf.model_id": hub_id}

    def model() -> AiModelMetadata:
        return AiModelMetadata(
            name="me", extra_data=dict(extra), base_models=[BaseModelReference(named)]
        )

    whole = build_model(model(), _CREATION, enrichment_results=[_card_added(named)])
    fragment = build_enrichment_fragment(model(), [_card_added(named)], _CREATION)
    assert [name for name, _ in _named_all(whole)] == ["me"]
    assert _named_all(fragment) == []
    assert _lineage(whole) == _lineage(fragment) == []


def test_a_fragment_still_stubs_another_base() -> None:
    """Not vacuous: a card base that is not the model gets its stub and edge."""
    model = AiModelMetadata(
        name="me",
        extra_data={"hf.model_id": "org/me"},
        base_models=[BaseModelReference("org/other")],
    )
    fragment = build_enrichment_fragment(model, [_card_added("org/other")], _CREATION)
    assert [name for name, _ in _named_all(fragment)] == ["other"]
    assert len(_lineage(fragment)) == 1


@pytest.mark.parametrize(
    "versions",
    [(None, "1.0"), ("1.0", None), ("1.0", "2.0"), (None, None), ("1.0", "1.0")],
    ids=str,
)
def test_a_stub_is_shared_by_the_same_base_model_rule(
    versions: tuple[str | None, str | None],
) -> None:
    """Two models naming ``org/x``: one stated version and none name one base
    model (``same_base_model``), one stub, built from the richer reference
    whatever the order; two versions stay two stubs."""
    models = [
        _model(f"m{i}", BaseModelReference("org/x", version=v))
        for i, v in enumerate(versions)
    ]
    exporter = _project(models)
    stubs = [p for name, p in _named_all(exporter) if name == "x"]
    stated = {v for v in versions if v is not None}
    assert sorted(str(p.software_packageVersion) for p in stubs) == sorted(
        stated or {"None"}
    )
    targets = [_to(e) for e in _lineage(exporter)]
    assert len(targets) == 2 and len(set(targets)) == len(stubs)


def test_one_model_warns_once_with_its_deferred_lineage(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A model whose base is a model of the document built after it: its
    deferred edge's text is settled with the rest, one ``text-unsafe``."""
    first = _model("a\u202e", BaseModelReference("org/b", relation="merge\u202e"))
    base = AiModelMetadata(name="b", extra_data={"hf.model_id": "org/b"})
    with caplog.at_level(logging.WARNING):
        exporter = _project([first, base])
    [edge] = _lineage(exporter)
    assert _to(edge) == _named(exporter)["b"].spdxId  # deferred, then drawn
    unsafe = [r for r in caplog.records if getattr(r, CODE_ATTR, "") == "text-unsafe"]
    assert len(unsafe) == 1
    assert "comment" in unsafe[0].getMessage() and "name" in unsafe[0].getMessage()
