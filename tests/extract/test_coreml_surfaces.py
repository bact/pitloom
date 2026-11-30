# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Core ML ``.mlmodel`` on every surface: ``loom model FILE``, ``loom
model DIR``, the library's model route, a project scan (``loom project``,
the library, the Hatchling hook) and a wheel. Each reads it (no library, no
gate) with the same facts, its ``weight-reader-missing`` line said once per
model whose weights the reader does not read and never for an ML Program
whose count is measured. Beside ``model.safetensors`` and a Hugging Face
config, a ``model.mlmodel`` is its own package linked by ``hasVariant``
(choice B4), a differently named one (``coreml_model.mlmodel``: no
conventional name) its own package with no link. The SBOM is schema-valid,
names no temporary path, and is the same bytes twice.

See also: tests/extract/ai_model/test_coreml.py (the facts),
tests/extract/test_coreml_directory_surfaces.py (an ``.mlpackage`` or
``.mlmodelc``, choice B2), tests/extract/test_tflite_surfaces.py (the same
for TensorFlow Lite) and
tests/extract/scanner/test_scanner_failed_read_coreml.py (a file that does
not parse).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from tests._loom_child import run_loom
from tests._model_fixtures import fixture_path, make_hf_folder
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests.extract._model_surface_writers import (
    SCANS,
    SURFACES,
    graph,
    packages,
    variants,
    write_sbom,
)

pytestmark = pytest.mark.platform

_ROOT = fixture_path(AiModelFormat.COREML).parent
_SILERO = fixture_path(AiModelFormat.COREML)  # silero-vad-ml-program.mlmodel
_NN = _ROOT / "nn-classifier.mlmodel"
_GENERATED = (
    "Pitloom test fixture: GLM classifier",
    "Pitloom test fixture: neural network classifier",
    "Pitloom test fixture: pipeline (scaler then GLM regressor)",
    "Pitloom test fixture: tree ensemble regressor",
)
#: Each fixture: its description, version, licence, originator, first input
#: and parameter count (``None``: not measured, ``weight-reader-missing``).
_EXPECTED: dict[str, tuple[str | None, ...]] = {
    "glm-classifier.mlmodel": (_GENERATED[0], "0.0.1", "CC0-1.0", "x", None),
    "jina-embeddings-v2-small-en-ml-program.mlmodel": (
        "jina-embeddings-v2-small-en-airgap (feature-extraction)",
        None,
        None,
        "input_ids",
        "32890617",
    ),
    "nn-classifier.mlmodel": (_GENERATED[1], "0.0.1", "CC0-1.0", "x", None),
    "pipeline-scaler-glm.mlmodel": (_GENERATED[2], "0.0.1", "CC0-1.0", "x", None),
    "silero-vad-ml-program.mlmodel": (
        "Silero VAD Unified Model (STFT + Encoder + Decoder)",
        "6.0.0",
        None,
        "audio_input",
        "309221",
    ),
    "tiny.mlmodel": (None, None, None, None, None),
    "tree-regressor.mlmodel": (_GENERATED[3], "0.0.1", "CC0-1.0", "f0", None),
}
_AUTHORS = {
    "silero-vad-ml-program.mlmodel": ["Fluid Infernece + Silero Team"],  # sic
    "jina-embeddings-v2-small-en-ml-program.mlmodel": [],
    "tiny.mlmodel": [],
}
_WEIGHTS = (
    b"no reader for the weights of this model type; parameter count not "
    b"measured [weight-reader-missing]"
)
_VARIANT = (
    "Inferred, not measured: the coreml file is another serialisation of the "
    "model of the safetensors file; basis: same directory, whose config.json "
    "is a Hugging Face model config, each format met once there, and file "
    "names alike (one stem, or both Hugging Face conventional weight file "
    "names)"
)


def _by_id(elements: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {e["spdxId"]: e for e in elements if "spdxId" in e}


def _related(
    elements: list[dict[str, Any]], package: dict[str, Any], kind: str
) -> list[Any]:
    """What *package*'s *kind* relationships point at."""
    index = _by_id(elements)
    return [
        index[target]
        for e in elements
        if e.get("type") == "Relationship"
        and e.get("relationshipType") == kind
        and e["from"] == package["spdxId"]
        for target in e["to"]
    ]


@pytest.mark.parametrize("name", sorted(_EXPECTED))
def test_loom_model_reads_each_fixture(tmp_path: Path, name: str) -> None:
    description, version, licence, first_input, count = _EXPECTED[name]
    model = tmp_path / name
    shutil.copyfile(_ROOT / name, model)
    out = tmp_path / "out.json"
    done = run_loom(["model", str(model), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    elements = graph(out)
    [package] = packages(elements).values()
    assert package["name"] == Path(name).stem
    assert package.get("description") == description
    assert package.get("software_packageVersion") == version
    licences = _related(elements, package, "hasDeclaredLicense")
    assert [x["simplelicensing_licenseExpression"] for x in licences] == (
        [licence] if licence else []
    )
    originators = [
        _by_id(elements)[agent]["name"] for agent in package.get("originatedBy", [])
    ]
    assert originators == _AUTHORS.get(name, ["Pitloom test suite"])
    io = json.loads(package.get("ai_informationAboutApplication", "{}"))
    assert [i["name"] for i in io.get("inputs", [])][:1] == (
        [first_input] if first_input else []
    )
    hyper = {e["key"]: e["value"] for e in package.get("ai_hyperparameter", [])}
    assert hyper.get("parameters") == count
    said = done.stderr.count(_WEIGHTS)
    if count is None:
        assert said == 1
        assert (
            f"parameter_count: Source: {name} | Evidence: not_measured | "
            "Reason: weight-reader-missing"
        ) in package["comment"]
    else:
        assert said == 0
        assert "Field: mlProgram const operations" in package["comment"]
    assert b"[reader-missing]" not in done.stderr
    assert_no_path(tmp_path, out.read_text(encoding="utf-8"))
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", SURFACES)
def test_every_surface_reads_an_ml_program_alike(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        out, codes = write_sbom(surface, tmp_path, {"m.mlmodel": _SILERO}, caplog)
    text = out.read_text(encoding="utf-8")
    [package] = [p for n, p in packages(graph(out)).items() if n.endswith("m.mlmodel")]
    assert package["name"] == "m"
    hyper = {e["key"]: e["value"] for e in package["ai_hyperparameter"]}
    assert hyper["parameters"] == "309221"
    io = json.loads(package["ai_informationAboutApplication"])
    assert io["inputs"][0] == {
        "dtype": "float32",
        "feature_type": "multiArrayType",
        "name": "audio_input",
        "shape": [1, 576],
    }
    assert package["description"].startswith("Silero VAD")
    assert "reader-missing" not in package["comment"]
    assert "Field: mlProgram const operations" in package["comment"]
    assert not {"reader-missing", "weight-reader-missing"} & set(codes)
    assert_no_path(tmp_path, text)
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", [*SURFACES, "cli-project"])
def test_the_weight_line_is_said_once_per_model_whose_weights_are_not_read(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Two classical models and an ML Program: one ``weight-reader-missing``
    each for the first two (one per model, as ``reader-missing``), none for
    the third, and never ``reader-missing`` beside it."""
    files = {
        "a.mlmodel": _NN,
        "b.mlmodel": _ROOT / "glm-classifier.mlmodel",
        "c.mlmodel": _SILERO,
    }
    single = surface in ("cli-model", "cli-folder", "library-model")
    if single:
        files = {"a.mlmodel": _NN}  # one model named: its one line
    with caplog.at_level(logging.INFO):
        out, codes = write_sbom(surface, tmp_path, files, caplog)
    weights = 1 if single else 2
    assert codes.count("weight-reader-missing") == weights
    assert "reader-missing" not in codes
    comments = [p["comment"] for p in packages(graph(out)).values()]
    assert sum("Reason: weight-reader-missing" in c for c in comments) == weights


def _hf_write(
    surface: str, tmp_path: Path, name: str, caplog: pytest.LogCaptureFixture
) -> Path:
    """The SBOM *surface* writes for a Hugging Face folder
    (``model.safetensors``, ``config.json``, the tokenizer files) holding
    the ML Program fixture as *name*."""
    hf = make_hf_folder(tmp_path / "hf-src")
    shutil.copyfile(_SILERO, hf / name)
    files = {p.name: p for p in sorted(hf.iterdir())}
    return write_sbom(surface, tmp_path, files, caplog)[0]


@pytest.mark.parametrize("surface", SCANS)
def test_a_model_mlmodel_beside_model_safetensors_is_its_variant(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    out = _hf_write(surface, tmp_path, "model.mlmodel", caplog)
    elements = graph(out)
    assert sorted(name.rsplit("/", 1)[-1] for name in packages(elements)) == [
        "model.mlmodel",
        "model.safetensors",
    ]
    [(primary, variant, comment)] = variants(elements)
    assert primary.endswith("model.safetensors") and variant.endswith("model.mlmodel")
    assert comment == _VARIANT
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", ["project", "wheel"])
def test_coreml_model_mlmodel_is_its_own_model_with_no_link(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    """``coreml_model.mlmodel`` (``distilbert/distilgpt2``'s name, uploaded
    by hand) is no conventional weight name: another stem, no variant."""
    out = _hf_write(surface, tmp_path, "coreml_model.mlmodel", caplog)
    elements = graph(out)
    assert len(packages(elements)) == 2
    assert variants(elements) == []


def test_loom_model_on_the_folder_reads_its_safetensors_and_names_the_mlmodel(
    tmp_path: Path,
) -> None:
    """``loom model DIR``: the folder's model file Pitloom finds by a read
    suffix is read, as before; a ``.mlmodel`` (no ``extensions``, choice B3)
    is a model of its own, said and not listed, as a ``.tflite`` is."""
    hf = make_hf_folder(tmp_path / "hf")
    shutil.copyfile(_SILERO, hf / "model.mlmodel")
    out = tmp_path / "out.json"
    done = run_loom(["model", str(hf), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    assert list(packages(graph(out))) == ["model.safetensors"]
    assert (
        b"INFO: FILE=model.safetensors: read as its directory's model; 1 other "
        b"model(s) there, of a format Pitloom knows by its content (model.mlmodel), "
        b"are models of their own and not listed [target-ambiguous]"
    ) in done.stderr


@pytest.mark.parametrize("config", [False, True], ids=["alone", "config"])
def test_loom_model_on_a_folder_whose_only_model_is_an_mlmodel_reads_it(
    tmp_path: Path, config: bool
) -> None:
    folder = tmp_path / "m"
    folder.mkdir()
    shutil.copyfile(_NN, folder / "nn.mlmodel")
    if config:
        shutil.copyfile(
            make_hf_folder(tmp_path / "hf") / "config.json", folder / "config.json"
        )
    out = tmp_path / "out.json"
    done = run_loom(["model", str(folder), "-o", str(out)], tmp_path)
    assert done.returncode == 0, done.stderr
    [package] = packages(graph(out)).values()
    assert package["description"] == _GENERATED[1]
    assert done.stderr.count(_WEIGHTS) == 1
    assert b"[reader-missing]" not in done.stderr


@pytest.mark.parametrize("surface", ["cli-model", "project", "wheel"])
def test_the_same_input_gives_the_same_bytes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    surface: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    files = {"m.mlmodel": _ROOT / "jina-embeddings-v2-small-en-ml-program.mlmodel"}
    first = write_sbom(surface, tmp_path / "one", files, caplog)[0].read_bytes()
    second = write_sbom(surface, tmp_path / "two", files, caplog)[0].read_bytes()
    assert first == second
    assert b"2023-11-14T22:13:20Z" in first  # the pinned time: not vacuous
    [package] = packages(json.loads(first)["@graph"]).values()
    keys = [
        entry.split(":", 1)[0]
        for entry in package["comment"].split("; ")
        if entry.startswith("properties.user_defined.")
    ]
    assert len(keys) == 8 and keys == sorted(keys)  # the map's order: sorted
