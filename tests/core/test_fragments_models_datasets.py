# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for AI model, dataset, and training run fragment merging."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pitloom import loom
from pitloom.assemble.spdx3.document import build
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.config import FragmentConfig
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.model_parameters import PARAMETER_COUNT_KEY, PARAMETER_COUNT_NOTE
from pitloom.core.project import ProjectMetadata
from pitloom.id_registry import IdRegistry
from tests._license_graph import fragment_graph, write_fragment
from tests.warning_helpers import logged_warnings

from .conftest import (
    _AI_MODEL_FRAGMENT,
    _DATASET_FRAGMENT,
    _TRAINING_RUN_FRAGMENT,
    _by_type,
    _entries,
    _hyperparams,
    _merge_and_parse,
    _metrics,
    _relationships,
    _resolve,
)


class TestAiModelFragment:
    """ai-model-fragment.spdx3.json fields survive the merge."""

    def test_ai_package_present(self) -> None:
        graph, _ = _merge_and_parse(_AI_MODEL_FRAGMENT)
        ai_pkgs = _by_type(graph, "ai_AIPackage")
        assert len(ai_pkgs) == 1, "Expected exactly one ai_AIPackage in merged output"

    def test_name_and_version_preserved(self) -> None:
        graph, _ = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        assert pkg["name"] == "resnet-tiny-classifier"
        assert pkg["software_packageVersion"] == "1.0.0"

    def test_type_of_model_preserved(self) -> None:
        graph, _ = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        type_of_model = pkg.get("ai_typeOfModel", [])
        assert "classification" in type_of_model
        assert "convolutional" in type_of_model

    def test_hyperparameters_all_preserved(self) -> None:
        graph, index = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        hp = _hyperparams(pkg, index)
        assert hp.get("learning_rate") == "0.001"
        assert hp.get("batch_size") == "32"
        assert hp.get("epochs") == "50"
        assert len(hp) == 3, f"Expected 3 hyperparameters, got {len(hp)}: {hp}"

    def test_metrics_all_preserved(self) -> None:
        graph, index = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        m = _metrics(pkg, index)
        assert m.get("accuracy") == "0.9234"
        assert m.get("f1") == "0.9187"
        assert len(m) == 2, f"Expected 2 metrics, got {len(m)}: {m}"

    def test_domain_preserved(self) -> None:
        graph, _ = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        domain = pkg.get("ai_domain", [])
        assert "image classification" in domain
        assert "computer vision" in domain

    def test_autonomy_type_preserved(self) -> None:
        graph, _ = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        assert pkg.get("ai_autonomyType") == "yes"

    def test_energy_consumption_preserved(self) -> None:
        graph, index = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]

        energy = _resolve(pkg.get("ai_energyConsumption"), index)
        assert isinstance(energy, dict), "ai_energyConsumption was dropped during merge"

        training = _entries(energy, "ai_trainingEnergyConsumption", index)
        assert len(training) == 1
        assert training[0].get("ai_energyQuantity") == "0.5"
        assert training[0].get("ai_energyUnit") == "kilowattHour"

        inference = _entries(energy, "ai_inferenceEnergyConsumption", index)
        assert len(inference) == 1
        assert inference[0].get("ai_energyQuantity") == "0.001"

    def test_sensitive_personal_info_preserved(self) -> None:
        graph, _ = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        assert pkg.get("ai_useSensitivePersonalInformation") == "no"

    def test_description_preserved(self) -> None:
        graph, _ = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        assert "image classification" in pkg.get("description", "")

    def test_primary_purpose_preserved(self) -> None:
        graph, _ = _merge_and_parse(_AI_MODEL_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        assert pkg.get("software_primaryPurpose") == "model"


class TestDatasetFragment:
    """dataset-fragment.spdx3.json fields survive the merge."""

    def test_dataset_package_present(self) -> None:
        graph, _ = _merge_and_parse(_DATASET_FRAGMENT)
        ds_pkgs = _by_type(graph, "dataset_DatasetPackage")
        assert len(ds_pkgs) == 1, "Expected exactly one dataset_DatasetPackage"

    def test_name_preserved(self) -> None:
        graph, _ = _merge_and_parse(_DATASET_FRAGMENT)
        pkg = _by_type(graph, "dataset_DatasetPackage")[0]
        assert pkg["name"] == "tiny-image-dataset"

    def test_dataset_type_preserved(self) -> None:
        graph, _ = _merge_and_parse(_DATASET_FRAGMENT)
        pkg = _by_type(graph, "dataset_DatasetPackage")[0]
        assert pkg.get("dataset_datasetType") == ["image"]

    def test_dataset_size_preserved(self) -> None:
        graph, _ = _merge_and_parse(_DATASET_FRAGMENT)
        pkg = _by_type(graph, "dataset_DatasetPackage")[0]
        assert pkg.get("dataset_datasetSize") == 50000

    def test_dataset_availability_preserved(self) -> None:
        graph, _ = _merge_and_parse(_DATASET_FRAGMENT)
        pkg = _by_type(graph, "dataset_DatasetPackage")[0]
        assert pkg.get("dataset_datasetAvailability") == "directDownload"

    def test_description_preserved(self) -> None:
        graph, _ = _merge_and_parse(_DATASET_FRAGMENT)
        pkg = _by_type(graph, "dataset_DatasetPackage")[0]
        assert "image dataset" in pkg.get("description", "")

    def test_download_location_preserved(self) -> None:
        graph, _ = _merge_and_parse(_DATASET_FRAGMENT)
        pkg = _by_type(graph, "dataset_DatasetPackage")[0]
        assert "example.org/datasets/tiny-image" in pkg.get(
            "software_downloadLocation", ""
        )


class TestTrainingRunFragment:
    """training-run-fragment.spdx3.json elements survive the merge."""

    def test_ai_package_present(self) -> None:
        graph, _ = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        ai_pkgs = _by_type(graph, "ai_AIPackage")
        assert len(ai_pkgs) == 1

    def test_two_dataset_packages_present(self) -> None:
        graph, _ = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        ds_pkgs = _by_type(graph, "dataset_DatasetPackage")
        assert len(ds_pkgs) == 2, f"Expected 2 datasets, got {len(ds_pkgs)}"

    def test_dataset_names_preserved(self) -> None:
        graph, _ = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        names = {e["name"] for e in _by_type(graph, "dataset_DatasetPackage")}
        assert "tabular-train-dataset" in names
        assert "tabular-test-dataset" in names

    def test_trained_on_relationship_present(self) -> None:
        graph, _ = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        rels = _relationships(graph)
        trained_on = [r for r in rels if r.get("relationshipType") == "trainedOn"]
        assert len(trained_on) == 1, "trainedOn relationship was dropped during merge"

    def test_tested_on_relationship_present(self) -> None:
        graph, _ = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        rels = _relationships(graph)
        tested_on = [r for r in rels if r.get("relationshipType") == "testedOn"]
        assert len(tested_on) == 1, "testedOn relationship was dropped during merge"

    def test_trained_on_provenance_links_correct(self) -> None:
        """trainedOn must point from the AI model to the training dataset."""
        graph, _ = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        rels = _relationships(graph)
        trained_on = next(r for r in rels if r.get("relationshipType") == "trainedOn")
        assert "linear-regressor-01" in trained_on["from"]
        assert any("tabular-train-01" in t for t in trained_on["to"])

    def test_tested_on_provenance_links_correct(self) -> None:
        """testedOn must point from the AI model to the test dataset."""
        graph, _ = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        rels = _relationships(graph)
        tested_on = next(r for r in rels if r.get("relationshipType") == "testedOn")
        assert "linear-regressor-01" in tested_on["from"]
        assert any("tabular-test-01" in t for t in tested_on["to"])

    def test_ai_hyperparameters_preserved(self) -> None:
        graph, index = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        hp = _hyperparams(pkg, index)
        assert hp.get("lr") == "0.01"
        assert hp.get("momentum") == "0.9"

    def test_ai_metrics_preserved(self) -> None:
        graph, index = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        pkg = _by_type(graph, "ai_AIPackage")[0]
        m = _metrics(pkg, index)
        assert m.get("val_loss") == "0.0423"
        assert m.get("val_accuracy") == "0.9876"

    def test_dataset_sizes_preserved(self) -> None:
        graph, _ = _merge_and_parse(_TRAINING_RUN_FRAGMENT)
        sizes = {
            e["name"]: e.get("dataset_datasetSize")
            for e in _by_type(graph, "dataset_DatasetPackage")
        }
        assert sizes["tabular-train-dataset"] == 10000
        assert sizes["tabular-test-dataset"] == 2000


def test_a_scanned_model_merges_with_a_loom_fragment_of_the_same_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A scan's originators and count meet a loom fragment declaring the
    same model (one registry id) with its own ``parameters``: the scan's
    entry wins as any keyed entry does, with a warning for the dropped
    value, the Agents stay one per name and the comments join with no
    conflict."""
    registry = IdRegistry.new("p")
    model_id = registry.register("ai_AIPackage", "m")
    model = AiModelMetadata(
        name="m",
        originators=["Ann", "Org"],
        parameter_count=7,
        format_info=AiModelFormatInfo(
            file_name="m.gguf", model_format=AiModelFormat.GGUF
        ),
    )
    doc = DocumentModel(
        project=ProjectMetadata(name="p", version="1"),
        creation_metadata=CreationMetadata(creation_datetime="2026-01-01T00:00:00Z"),
        ai_models=[model],
    )
    exporter = build(doc, registry=registry, offline=True)
    with loom.run(tmp_path / "frag.spdx3.json", id_registry=registry):
        loom.set_model("m", hyperparameters={PARAMETER_COUNT_KEY: "7B", "lr": "0.1"})
    caplog.clear()
    merge_fragments(tmp_path, [FragmentConfig(path="frag.spdx3.json")], exporter)

    graph = json.loads(exporter.to_json())["@graph"]
    (package,) = _by_type(graph, "ai_AIPackage")
    assert package["spdxId"] == model_id  # the same element, merged
    hyper = [(e["key"], e["value"]) for e in package["ai_hyperparameter"]]
    assert hyper == [(PARAMETER_COUNT_KEY, "7"), ("lr", "0.1")]
    agents = _by_type(graph, "Agent")
    assert sorted(e["name"] for e in agents) == ["Ann", "Org"]
    assert package["originatedBy"] == [e["spdxId"] for e in agents]
    assert "suppliedBy" not in package
    # The merge derives the note: the first line, not a "; " segment; the
    # format line follows it, then the claims of the format and the fragment
    assert package["comment"].startswith(
        f"{PARAMETER_COUNT_NOTE}\nModel file format: gguf\n"
    )
    assert "model_format: Source: " in package["comment"]
    assert "\nMetadata provenance/2: package: Source: " in package["comment"]
    assert package["comment"].count(PARAMETER_COUNT_NOTE) == 1
    # "7B" is dropped with one WARNING: naming the key, the kept and dropped value
    (warning,) = logged_warnings(caplog)
    assert f"ai_hyperparameter key {PARAMETER_COUNT_KEY!r} differs; " in warning
    assert warning.endswith("kept '7', dropped '7B'")


_FRAGMENT_AGENT = "https://spdx.org/spdxdocs/frag#B"


@pytest.mark.parametrize(
    ("fragment_supplier", "conflicts"),
    [(None, 0), ("base", 0), ("Hub", 0), ("Other", 1)],
    ids=["absent", "same-id", "same-name", "other"],
)
def test_a_hub_supplier_survives_a_fragment_of_the_same_model(
    tmp_path: Path,
    fragment_supplier: str | None,
    conflicts: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``suppliedBy`` is single-valued: a fragment re-declaring the model
    with none, the same Agent or an Agent of the same name merges quietly;
    another supplier is a ``fragment-conflict`` warning and the base's is
    kept (pinned as merged today)."""
    registry = IdRegistry.new("p")
    model_id = registry.register("ai_AIPackage", "m")
    model = AiModelMetadata(
        name="m",
        originators=["Hub"],
        supplier="Hub",
        format_info=AiModelFormatInfo(file_name=None),
    )
    doc = DocumentModel(
        project=ProjectMetadata(name="p", version="1"),
        creation_metadata=CreationMetadata(creation_datetime="2026-01-01T00:00:00Z"),
        ai_models=[model],
    )
    exporter = build(doc, registry=registry, offline=True)
    (agent,) = _by_type(json.loads(exporter.to_json())["@graph"], "Agent")
    package = {"type": "ai_AIPackage", "spdxId": model_id, "name": "m"}
    elements = [package]
    if fragment_supplier == "base":
        package["suppliedBy"] = agent["spdxId"]
    elif fragment_supplier is not None:
        elements.insert(
            0, {"type": "Agent", "spdxId": _FRAGMENT_AGENT, "name": fragment_supplier}
        )
        package["suppliedBy"] = _FRAGMENT_AGENT
    write_fragment(tmp_path / "f.spdx3.json", fragment_graph(elements))
    caplog.clear()
    merge_fragments(tmp_path, [FragmentConfig(path="f.spdx3.json")], exporter)

    graph = json.loads(exporter.to_json())["@graph"]
    (merged,) = _by_type(graph, "ai_AIPackage")
    assert merged["suppliedBy"] == agent["spdxId"]
    assert merged["originatedBy"] == [agent["spdxId"]]
    supplier_conflicts = [
        m for m in logged_warnings(caplog) if ": suppliedBy differs;" in m
    ]
    assert len(supplier_conflicts) == conflicts
    assert len(logged_warnings(caplog)) == conflicts
