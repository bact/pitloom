# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Direct unit tests for pitloom.assemble.spdx3.ai package and lineage building.

See also: :mod:`tests.assemble.test_assemble_ai_metadata`,
:mod:`tests.core.test_ai_metadata` (the name cascade itself).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_lineage import LineageContext, add_base_model_lineage
from pitloom.assemble.spdx3._document_model import _ai_model_identity
from pitloom.assemble.spdx3.ai import _build_ai_package, add_ai_models
from pitloom.assemble.spdx3.document import build_model
from pitloom.core.ai_metadata import (
    FILE_NAME_STEM_PROVENANCE,
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.base_model import BaseModelReference
from pitloom.core.creation import CreationMetadata
from pitloom.core.iri import doc_namespace
from pitloom.core.models import generate_spdx_id
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci


def test_build_ai_package_minimal() -> None:
    ci = _make_ci()
    model = AiModelMetadata(name="tiny-model")
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    assert pkg.name == "tiny-model"
    assert pkg.software_packageVersion is None
    assert not pkg.ai_typeOfModel


@pytest.mark.parametrize(
    ("type_of_model", "architecture", "expected"),
    [
        ("gpt2", "gpt2", ["gpt2"]),
        ("gpt2", "GPT2LMHeadModel", ["gpt2", "GPT2LMHeadModel"]),
        (None, "bert", ["bert"]),
    ],
    ids=["same-value-once", "two-values-in-order", "one-value"],
)
def test_type_of_model_lists_each_value_once(
    type_of_model: str | None, architecture: str, expected: list[str]
) -> None:
    """A GGUF architecture and a config.json model_type can say one value:
    it is listed once, in first-seen order."""
    model = AiModelMetadata(
        name="m", type_of_model=type_of_model, architecture=architecture
    )
    pkg = _build_ai_package(model, _make_ci(), _DOC_NAME, _DOC_UUID)
    assert pkg.ai_typeOfModel == expected


@pytest.mark.parametrize(
    ("name", "expected"), [("  tiny  ", "tiny"), (None, "deepcut")]
)
def test_package_named_by_resolve_name(name: str | None, expected: str) -> None:
    """The package name and its spdxId prefix both use the resolved name."""
    model = AiModelMetadata(
        name=name,
        format_info=AiModelFormatInfo(
            file_name="deepcut.onnx", model_format=AiModelFormat.ONNX
        ),
    )
    pkg = _build_ai_package(model, _make_ci(), _DOC_NAME, _DOC_UUID)
    assert pkg.name == model.resolve_name()[0] == expected
    assert f"#AIPackage-{expected}-" in str(pkg.spdxId)


def test_build_ai_package_entity_spdx_id_override() -> None:
    ci = _make_ci()
    model = AiModelMetadata(name="tiny-model")
    pkg = _build_ai_package(
        model, ci, _DOC_NAME, _DOC_UUID, entity_spdx_id="urn:doc#AIPackage-pinned"
    )
    assert pkg.spdxId == "urn:doc#AIPackage-pinned"


def test_build_ai_package_all_optional_fields() -> None:
    """One comprehensive pass over every optional field _build_ai_package maps."""
    ci = _make_ci()
    model = AiModelMetadata(
        name="full-model",
        version="1.2.3",
        description="A model with everything set.",
        type_of_model="transformer",
        architecture="llama",
        quantization="Q4_K_M",
        hyperparameters={"num_layers": 12, "hidden_size": 768},
        domain=["NLP"],
        inputs=[{"name": "input_ids", "shape": [1, 128]}],
        outputs=[{"name": "logits", "shape": [1, 128, 32000]}],
    )
    model.usage.domains = ["NLP", "text generation"]
    model.usage.limitations = ["English only", "small context window"]
    model.usage.safety_risk_assessment = "medium"
    model.usage.intended_use = ["chatbot"]
    model.usage.unintended_use = ["medical diagnosis"]
    model.usage.known_biases = ["training data skew"]

    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)

    assert pkg.software_packageVersion == "1.2.3"
    assert pkg.description == "A model with everything set."
    assert pkg.ai_typeOfModel == ["transformer", "llama"]
    hyperparameters = [
        entry
        for entry in pkg.ai_hyperparameter
        if isinstance(entry, spdx3.DictionaryEntry)
    ]
    assert len(hyperparameters) == len(pkg.ai_hyperparameter)
    assert hyperparameters[0].key == "quantization"
    assert hyperparameters[0].value == "Q4_K_M"
    hp_keys = {entry.key for entry in hyperparameters}
    assert hp_keys == {"quantization", "num_layers", "hidden_size"}
    assert pkg.ai_domain == ["NLP", "text generation"]
    assert pkg.ai_limitation == "English only; small context window"
    assert pkg.ai_safetyRiskAssessment == spdx3.ai_SafetyRiskAssessmentType.medium
    assert pkg.ai_informationAboutApplication is not None
    assert "chatbot" in pkg.ai_informationAboutApplication
    assert "medical diagnosis" in pkg.ai_informationAboutApplication
    assert pkg.comment == "Known biases: training data skew"


def test_build_ai_package_invalid_safety_risk_ignored() -> None:
    ci = _make_ci()
    model = AiModelMetadata(name="risky-model")
    model.usage.safety_risk_assessment = "not-a-real-risk-level"
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    assert pkg.ai_safetyRiskAssessment is None


def test_build_ai_package_external_identifiers_and_refs() -> None:
    ci = _make_ci()
    model = AiModelMetadata(
        name="cited-model",
        doi="10.1234/example",
        arxiv_ids=["2401.00001"],
        url="https://huggingface.co/org/cited-model",
    )
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    identifier = pkg.externalIdentifier[0]
    assert isinstance(identifier, spdx3.ExternalIdentifier)
    assert identifier.identifier == "10.1234/example"
    ref_0, ref_1 = pkg.externalRef[0], pkg.externalRef[1]
    assert isinstance(ref_0, spdx3.ExternalRef)
    assert isinstance(ref_1, spdx3.ExternalRef)
    assert ref_0.comment == "arXiv:2401.00001"
    assert ref_1.comment == "Model page URL"


def test_add_base_model_lineage_no_base_model_is_noop() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(name="standalone")
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    add_base_model_lineage(pkg, model, ctx)
    assert len(exporter.object_set.objects) == 1


def test_add_base_model_lineage_creates_stub_package() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(
        name="finetuned-model", base_models=[BaseModelReference("org/base-model")]
    )
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    add_base_model_lineage(pkg, model, ctx)

    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships[0].comment is None

    base_packages = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage) and obj.name == "org/base-model"
    ]
    assert len(base_packages) == 1
    base_ref = base_packages[0].externalRef[0]
    assert isinstance(base_ref, spdx3.ExternalRef)
    assert base_ref.locator == ["https://huggingface.co/org/base-model"]
    assert len(relationships) == 1
    assert relationships[0].relationshipType == spdx3.RelationshipType.descendantOf


def test_add_base_model_lineage_reuses_the_document_model_by_key() -> None:
    """A base model that is a model of the document (here by its Hub id) is
    that model's package; a package that only shares its short name is
    not: two models, two ids."""
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    ctx = LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    namesake = spdx3.ai_AIPackage(
        spdxId=generate_spdx_id("AIPackage-base-model", _DOC_NAME, _DOC_UUID),
        name="base-model",
        creationInfo=ci,
    )
    exporter.add_package(namesake)
    hub = AiModelMetadata(
        name="base-model", extra_data={"hf.model_id": "Org/Base-Model"}
    )
    hub_pkg = _build_ai_package(hub, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(hub_pkg)
    add_base_model_lineage(hub_pkg, hub, ctx)

    model = AiModelMetadata(
        name="finetuned-model", base_models=[BaseModelReference("org/base-model")]
    )
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    add_base_model_lineage(pkg, model, ctx)

    packages = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.ai_AIPackage)
    ]
    assert len(packages) == 3  # no stub: the Hub model is the base
    (relationship,) = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Relationship)
    ]
    assert relationship.to == [require_spdx_id(hub_pkg)]
    assert require_spdx_id(namesake) != require_spdx_id(hub_pkg)


def test_add_base_model_lineage_caches_across_calls() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    ctx = LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )

    model_a = AiModelMetadata(
        name="model-a", base_models=[BaseModelReference("org/shared-base")]
    )
    pkg_a = _build_ai_package(model_a, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg_a)
    add_base_model_lineage(pkg_a, model_a, ctx)

    model_b = AiModelMetadata(
        name="model-b", base_models=[BaseModelReference("org/shared-base")]
    )
    pkg_b = _build_ai_package(model_b, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg_b)
    add_base_model_lineage(pkg_b, model_b, ctx)

    base_packages = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage) and obj.name == "org/shared-base"
    ]
    assert len(base_packages) == 1


def test_add_base_model_lineage_relation_comment() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(
        name="quantized-model",
        base_models=[BaseModelReference("org/base-model", relation="quantized")],
    )
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    add_base_model_lineage(pkg, model, ctx)

    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships[0].comment == "base_model_relation:quantized"


def test_add_base_model_lineage_no_relationship_when_build_relationship_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If build_relationship() ever returns None (e.g. from_id somehow
    unset), add_base_model_lineage() must not add a Relationship element
    -- covers the "skip, no relationship built" exit branch."""
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(
        name="finetuned-model", base_models=[BaseModelReference("org/base-model")]
    )
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    monkeypatch.setattr(
        "pitloom.assemble.spdx3._ai_lineage.build_relationship",
        lambda *args, **kwargs: None,
    )
    add_base_model_lineage(pkg, model, ctx)

    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships == []


@pytest.mark.parametrize(
    ("name", "expected"), [("tiny-model", "tiny-model"), (None, "deepcut")]
)
def test_model_document_named_like_package(name: str | None, expected: str) -> None:
    """A single-model SBOM's document and package share one name cascade."""
    model = AiModelMetadata(
        name=name,
        format_info=AiModelFormatInfo(
            file_name="deepcut.onnx", model_format=AiModelFormat.ONNX
        ),
    )
    doc_name, doc_uuid, pkg_id = _ai_model_identity(model)
    assert doc_name == expected
    assert pkg_id.startswith(
        f"{doc_namespace(expected, doc_uuid)}#AIPackage-{expected}-"
    )


def _ai_package_sbom_text(model: AiModelMetadata, surface: str) -> str:
    """The SBOM JSON for *model* built by one assembly *surface*."""
    if surface == "single-model":
        return build_model(model, CreationMetadata()).to_json()
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    main_pkg = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID),
        name="main",
        creationInfo=ci,
    )
    exporter.add_package(main_pkg)
    add_ai_models(
        [model], require_spdx_id(main_pkg), {}, ci, _DOC_NAME, _DOC_UUID, exporter
    )
    return exporter.to_json()


@pytest.mark.parametrize("surface", ["project", "single-model"])
@pytest.mark.parametrize(("name", "derived"), [(None, True), ("tiny", False)])
def test_name_provenance_reaches_the_sbom(
    surface: str, name: str | None, derived: bool
) -> None:
    """Every assembly surface records a file-stem name as derived, and only
    then."""
    model = AiModelMetadata(
        name=name,
        format_info=AiModelFormatInfo(
            file_name="deepcut.onnx", model_format=AiModelFormat.ONNX
        ),
        provenance={"version": "Source: deepcut.onnx | Field: model_version"},
    )
    text = _ai_package_sbom_text(model, surface)
    assert "model_version" in text  # provenance is emitted at all
    assert (FILE_NAME_STEM_PROVENANCE in text) is derived
