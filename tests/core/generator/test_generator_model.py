# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.assemble.spdx3.document build()/build_deployed():
basic AI-model assembly, usage-file lifecycle scoping, and registry-based
id reuse for the assembler and Deployed SBOMs.

See also: tests/core/generator/test_generator_model_enrichment.py for license
handling, external identifiers, dataset-creator attribution, and
generate_model_sbom() enrichment variants.
tests/core/generator/test_generator_model_fragments.py for enrich_model() fragment
tests, id-consistency, and base-model lineage.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.model_usage import ModelUsage, UsageAccess
from pitloom.core.project import FilesOrigin, ProjectFile, ProjectMetadata
from pitloom.id_registry import IdRegistry
from tests._assembling import build, build_deployed
from tests._claim_entries import file_entry


def test_assembler_ai_model_with_inputs_outputs() -> None:
    """Test that AI model metadata with inputs/outputs is serialised into SPDX 3."""
    project = ProjectMetadata(name="ai-project", version="0.1.0")
    ai_model = AiModelMetadata(
        format_info=AiModelFormatInfo(model_format=AiModelFormat.PYTORCH_PT2),
        name="linear-model",
        version="1.0.0",
        type_of_model="linear regression",
        inputs=[{"name": "x"}],
        outputs=[{"name": "linear"}],
        hyperparameters={"trainable": True},
        provenance={"input": file_entry("model.pt2", "models/model.json")},
    )
    doc = DocumentModel(
        project=project, creation_metadata=CreationMetadata(), ai_models=[ai_model]
    )

    exporter = build(doc)
    data = json.loads(exporter.to_json(pretty=True))
    graph = data["@graph"]

    ai_pkgs = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert len(ai_pkgs) == 1
    pkg = ai_pkgs[0]
    assert pkg["name"] == "linear-model"
    assert pkg["software_packageVersion"] == "1.0.0"
    assert pkg["ai_typeOfModel"] == ["linear regression"]

    assert pkg["ai_informationAboutApplication"] == (  # RFC 8785
        '{"input":[{"name":"x"}],"output":[{"name":"linear"}]}'
    )

    hp = pkg["ai_hyperparameter"]
    assert any(e["key"] == "trainable" and e["value"] == "true" for e in hp)

    # profileConformance must include "ai"
    spdx_docs = [e for e in graph if e.get("type") == "SpdxDocument"]
    assert "ai" in spdx_docs[0]["profileConformance"]

    # contains relationship from main package to AI package
    rels = [e for e in graph if e.get("type") == "Relationship"]
    contains_rels = [r for r in rels if r.get("relationshipType") == "contains"]
    assert len(contains_rels) == 1
    assert any(pkg["spdxId"] in r["to"] for r in contains_rels)

    # no licence relationship *from the AI package* when ai_model.license is
    # not set (the main project package gets its own NOASSERTION fallback
    # when it has no declared licence either -- see build()'s license block
    # -- which is a separate, expected relationship, not this one).
    ai_pkg_license_rels = [
        r
        for r in rels
        if r.get("relationshipType") in ("hasDeclaredLicense", "hasConcludedLicense")
        and r.get("from") == pkg["spdxId"]
    ]
    assert not ai_pkg_license_rels


@pytest.mark.parametrize(
    "access",
    list(UsageAccess),
    ids=[access.name.lower() for access in UsageAccess],
)
def test_assembler_usage_file_hasdatafile_is_lifecycle_scoped_runtime(
    access: UsageAccess,
) -> None:
    """The ``hasDataFile`` relationship from a usage file (e.g. predict.py)
    to the model file is a ``LifecycleScopedRelationship`` with ``scope:
    runtime`` whatever the access: opening a file carries no intention, so a
    write is not scoped ``build`` (contrast with ``pitloom.loom``'s
    ``generates`` edges, which declare theirs). Its ``comment`` is the
    access, in a fixed vocabulary."""
    project = ProjectMetadata(
        name="ai-project",
        version="0.1.0",
        files=[
            ProjectFile(
                physical_path="src/pkg/model.bin",
                distribution_path="pkg/model.bin",
                digest_sha256="a" * 64,
            ),
            ProjectFile(
                physical_path="src/pkg/predict.py",
                distribution_path="pkg/predict.py",
                digest_sha256="b" * 64,
            ),
        ],
    )
    ai_model = AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name="model.bin",
            file_path_relative="pkg/model.bin",
            model_format=AiModelFormat.PYTORCH_PT2,
        ),
        name="usage-model",
        usage_files=[ModelUsage("pkg/predict.py", access)],
    )
    doc = DocumentModel(
        project=project, creation_metadata=CreationMetadata(), ai_models=[ai_model]
    )

    exporter = build(doc)
    data = json.loads(exporter.to_json(pretty=True))
    graph = data["@graph"]

    has_data_file = [
        e
        for e in graph
        if e.get("type") == "LifecycleScopedRelationship"
        and e.get("relationshipType") == "hasDataFile"
    ]
    assert len(has_data_file) == 1
    assert has_data_file[0]["scope"] == "runtime"
    assert has_data_file[0]["comment"] == access.value

    # Plain "Relationship"-typed elements must not include a hasDataFile
    # edge -- it was reclassified, not duplicated.
    assert not any(
        e.get("type") == "Relationship" and e.get("relationshipType") == "hasDataFile"
        for e in graph
    )


def test_assembler_ai_model_reuses_registry_entity_by_file_key(
    tmp_path: Path,
) -> None:
    """A scan-discovered AI model reuses the registry id held under its
    own file's key (its path from the registry's root, e.g.
    "src/sentimentdemo/model.bin", as a loom ``set_model(path=...)`` keys
    it), so the two become one element once merged."""
    sha = hashlib.sha256(b"model").hexdigest()
    model_file = ProjectFile(
        "src/sentimentdemo/model.bin", "sentimentdemo/model.bin", digest_sha256=sha
    )
    project = ProjectMetadata(name="ai-project", version="0.1.0", files=[model_file])
    ai_model = AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name="model.bin",
            file_path_relative="sentimentdemo/model.bin",
            physical_path="src/sentimentdemo/model.bin",
            model_format=AiModelFormat.FASTTEXT,
        ),
    )
    doc = DocumentModel(
        project=project,
        creation_metadata=CreationMetadata(),
        ai_models=[ai_model],
        files_origin=FilesOrigin(project_dir=tmp_path),
    )

    registry = IdRegistry.new("ai-project", project_root=tmp_path)
    registered_id = registry.register(
        "ai_AIPackage", "src/sentimentdemo/model.bin", sha256=sha
    )
    registry.register("ai_AIPackage", "model", sha256=sha)  # a stem: never used

    exporter = build(doc, registry=registry)
    data = json.loads(exporter.to_json(pretty=True))
    graph = data["@graph"]

    ai_pkgs = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert len(ai_pkgs) == 1
    assert ai_pkgs[0]["spdxId"] == registered_id


def test_assembler_ai_model_reuses_registry_entity_by_file_stem() -> None:
    """A model whose file is not among the document's files, in a document
    with no project directory, is keyed by its name: the file's stem when
    it names none."""
    project = ProjectMetadata(name="ai-project", version="0.1.0")
    ai_model = AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name="model.bin",
            model_format=AiModelFormat.FASTTEXT,
        ),
    )
    doc = DocumentModel(
        project=project, creation_metadata=CreationMetadata(), ai_models=[ai_model]
    )

    registry = IdRegistry.new("ai-project")
    registered_id = registry.register("ai_AIPackage", "model")

    exporter = build(doc, registry=registry)
    graph = json.loads(exporter.to_json())["@graph"]

    ai_pkgs = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert len(ai_pkgs) == 1
    assert ai_pkgs[0]["spdxId"] == registered_id


def test_assembler_ai_model_no_registry_match_mints_fresh_id() -> None:
    """No matching registry entity -> unchanged behaviour: a fresh id is
    minted, and it does not collide with an unrelated registered entity."""
    project = ProjectMetadata(name="ai-project", version="0.1.0")
    ai_model = AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name="model.bin",
            physical_path="src/sentimentdemo/model.bin",
            model_format=AiModelFormat.FASTTEXT,
        ),
    )
    doc = DocumentModel(
        project=project, creation_metadata=CreationMetadata(), ai_models=[ai_model]
    )

    registry = IdRegistry.new("ai-project")
    unrelated_id = registry.register("ai_AIPackage", "some-other-model")

    exporter = build(doc, registry=registry)
    graph = json.loads(exporter.to_json())["@graph"]

    ai_pkgs = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert len(ai_pkgs) == 1
    assert ai_pkgs[0]["spdxId"] != unrelated_id


def test_build_deployed_reuses_registry_entity_by_name() -> None:
    """A Deployed SBOM's installed packages must reuse a registered
    ``software_Package`` entity's spdxId (looked up by package name), so
    the same package referenced elsewhere (e.g. a Source or Analyzed SBOM)
    unifies with it once merged, instead of always minting a fresh id."""
    project = ProjectMetadata(name="deployed-environment", version="0.0.0")
    doc = DocumentModel(project=project, creation_metadata=CreationMetadata())
    env_tree = [
        {
            "package": {
                "key": "requests",
                "package_name": "requests",
                "installed_version": "2.31.0",
            }
        }
    ]

    registry = IdRegistry.new("deployed-environment")
    registered_id = registry.register("software_Package", "requests@2.31.0")

    exporter = build_deployed(doc, env_tree, registry=registry)
    graph = json.loads(exporter.to_json())["@graph"]

    packages = [e for e in graph if e.get("type") == "software_Package"]
    requests_pkg = next(p for p in packages if p["name"] == "requests")
    assert requests_pkg["spdxId"] == registered_id


def test_build_deployed_reuses_registry_entity_by_canonicalized_name() -> None:
    """An entry registered under a package's declared name (``"PyYAML"``,
    as ``--entity`` writes it) is found by the deployed lookup, which
    shows and looks the package up by its PEP 503 name (``"pyyaml"``):
    the registry canonicalizes both sides
    (:func:`pitloom.id_registry._types._element_key`)."""
    project = ProjectMetadata(name="deployed-environment", version="0.0.0")
    doc = DocumentModel(project=project, creation_metadata=CreationMetadata())
    env_tree = [
        {
            "package": {
                "key": "pyyaml",
                "package_name": "PyYAML",
                "installed_version": "6.0",
            }
        }
    ]

    registry = IdRegistry.new("deployed-environment")
    registered_id = registry.register("software_Package", "PyYAML@6.0")

    exporter = build_deployed(doc, env_tree, registry=registry)
    graph = json.loads(exporter.to_json())["@graph"]

    packages = [e for e in graph if e.get("type") == "software_Package"]
    pyyaml_pkg = next(p for p in packages if p["name"] == "pyyaml")
    assert pyyaml_pkg["spdxId"] == registered_id


def test_build_deployed_no_registry_match_mints_fresh_id() -> None:
    """No matching registry entity -> unchanged behaviour: a fresh id is
    minted for the installed package."""
    project = ProjectMetadata(name="deployed-environment", version="0.0.0")
    doc = DocumentModel(project=project, creation_metadata=CreationMetadata())
    env_tree = [
        {
            "package": {
                "key": "requests",
                "package_name": "requests",
                "installed_version": "2.31.0",
            }
        }
    ]

    registry = IdRegistry.new("deployed-environment")
    unrelated_id = registry.register("software_Package", "some-other-package")

    exporter = build_deployed(doc, env_tree, registry=registry)
    graph = json.loads(exporter.to_json())["@graph"]

    packages = [e for e in graph if e.get("type") == "software_Package"]
    requests_pkg = next(p for p in packages if p["name"] == "requests")
    assert requests_pkg["spdxId"] != unrelated_id
