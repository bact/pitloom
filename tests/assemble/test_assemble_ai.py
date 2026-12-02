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

from pitloom.assemble.spdx3._document_model import _ai_model_identity
from pitloom.assemble.spdx3.ai import (
    _build_ai_package,
    add_ai_models,
)
from pitloom.assemble.spdx3.document import build_model
from pitloom.core.ai_metadata import (
    FILE_NAME_STEM_PROVENANCE,
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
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
