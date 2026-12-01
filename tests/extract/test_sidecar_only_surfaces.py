# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each surface that finds a model file gives the same entry for a file in a
format Pitloom recognises but does not read: ``loom model`` and the library's
model route, a project scan (``loom project``, the library, the Hatchling
hook) and a wheel. So does a TensorFlow Lite or Core ML file that does not
parse (each read since choice U4; never thinner than before, choice B3), its
weights' facts ``model-unreadable``. The SBOM is schema-valid, names no
temporary path, and is the same bytes on a second run.

See also: tests/extract/scanner/test_scanner_sidecar_only.py (the entries) and
tests/extract/test_hf_sidecar.py (the same surfaces for a read format).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.file_hash import HexDigests
from pitloom.extract._model_directory_walk import ListedFile
from pitloom.extract._sidecar_only_entry import measure_beside
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.logging_config import CODE_ATTR
from tests._loom_child import run_loom
from tests._model_fixtures import (
    COREML_UNREADABLE,
    make_hf_folder,
    write_model_project,
)
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_FIXTURES = Path(__file__).parents[1] / "fixtures" / "aimodels"
#: format -> its fixture folder and the name of its model file. TensorFlow
#: Lite's is the 32-byte placeholder, recognised and not parsed (B3); Core
#: ML's (the fixture parses) is written as :data:`_UNPARSED` holds it.
_MODELS = {
    AiModelFormat.TFLITE: ("tflite", "tiny.tflite"),
    AiModelFormat.FLAX: ("flax", "flax_model.msgpack"),
    AiModelFormat.COREML: ("coreml", "tiny.mlmodel"),
    AiModelFormat.OPENVINO: ("openvino", "openvino_model.xml"),
    AiModelFormat.RUST_OT: ("rust_ot", "rust_model.ot"),
}
#: The bytes of a model file recognised and not parsed, by format, where
#: its fixture parses: a Core ML file whose description runs past its end.
_UNPARSED = {AiModelFormat.COREML: COREML_UNREADABLE}
#: Why the weights' facts are not measured: no reader, or (TensorFlow Lite,
#: Core ML, choice B3) a reader that failed.
_REASONS = {
    AiModelFormat.TFLITE: "model-unreadable",
    AiModelFormat.COREML: "model-unreadable",
}
_NO_READER = "reader-missing"
_SURFACES = ["cli-model", "library-model", "library-project", "hook", "wheel"]
#: What a model read out of a wheel member lacks: the folder's sidecars.
_NO_SIDECARS = {"wheel"}


def _put(fmt: AiModelFormat, folder: Path, *, sidecars: bool = True) -> Path:
    """The fixture of *fmt* (and its ``.bin``) in *folder*, beside the
    Hugging Face sidecar files when *sidecars*; the model file."""
    if sidecars:
        make_hf_folder(folder)
        (folder / "model.safetensors").unlink()
    folder.mkdir(parents=True, exist_ok=True)
    source = _FIXTURES / _MODELS[fmt][0] / _MODELS[fmt][1]
    if fmt in _UNPARSED:
        (folder / source.name).write_bytes(_UNPARSED[fmt])
    else:
        shutil.copyfile(source, folder / source.name)
    if fmt is AiModelFormat.OPENVINO:  # the pair's weights
        shutil.copyfile(source.with_suffix(".bin"), folder / f"{source.stem}.bin")
    return folder / source.name


def _package(sbom: dict[str, Any]) -> dict[str, Any]:
    packages: list[dict[str, Any]] = [
        e for e in sbom["@graph"] if e.get("type") == "ai_AIPackage"
    ]
    [package] = packages
    return package


def _write(surface: str, fmt: AiModelFormat, tmp_path: Path) -> Path:
    """The SBOM *surface* writes for a model of *fmt*."""
    out = tmp_path / "out.spdx3.json"
    if surface in ("cli-model", "library-model"):
        model = _put(fmt, tmp_path / "hf")
        if surface == "cli-model":
            done = run_loom(["model", str(model), "-o", str(out)], tmp_path)
            assert done.returncode == 0, done.stderr
        else:
            generate_model_sbom(model, output_path=out)
    elif surface == "wheel":
        staged = tmp_path / "staged"
        model = _put(fmt, staged, sidecars=False)
        members = {f"demo/{p.name}": p.read_bytes() for p in staged.iterdir()}
        wheel = write_model_wheel(tmp_path / "dist", members)
        generate_wheel_sbom(wheel, output_path=out)
    else:
        project = write_model_project(tmp_path / "proj", [])
        _put(fmt, project / "demo")
        if surface == "library-project":
            generate_project_sbom(project, output_path=out, offline=True)
        else:
            build_data: dict[str, Any] = {}
            hook = make_hook(str(project), {})
            hook.initialize("standard", build_data)
            staged_file = staged_sbom(build_data)
            assert staged_file is not None
            shutil.copyfile(staged_file, out)
            hook.finalize("standard", build_data, "")
    return out


def _weight_facts(text: str) -> set[str]:
    """The provenance entries of the facts that need the weights."""
    prefix = "Metadata provenance: "
    comment = _package(json.loads(text))["comment"]
    entries = comment.split(prefix, 1)[1].split("\n", 1)[0].split("; ")
    return {e for e in entries if "Evidence: not_measured" in e}


@pytest.mark.parametrize("surface", _SURFACES)
@pytest.mark.parametrize("fmt", sorted(_MODELS, key=str), ids=str)
def test_every_surface_lists_the_file_with_the_same_facts(
    tmp_path: Path, surface: str, fmt: AiModelFormat
) -> None:
    out = _write(surface, fmt, tmp_path)
    text = out.read_text(encoding="utf-8")
    package = _package(json.loads(text))
    name = _MODELS[fmt][1]
    assert package["name"] == Path(name).stem
    assert f"pkg:generic/{name}?checksum=sha256:" in package["software_packageUrl"]
    assert {d["algorithm"] for d in package["verifiedUsing"]} == {"sha256", "sha512"}
    # the weights' facts: not_measured, whatever the surface
    reason = _REASONS.get(fmt, _NO_READER)
    assert _weight_facts(text) == {
        f"{field}: Source: {name} | Evidence: not_measured | Reason: {reason}"
        for field in ("parameter_count", "quantization", "raw_metadata")
    }
    # the sidecars' facts, where the surface reads the folder's files
    typed = package.get("ai_typeOfModel")
    if surface in _NO_SIDECARS:
        assert typed is None
    else:
        assert typed == ["gpt2", "GPT2LMHeadModel"]
        entries = {e["key"]: e["value"] for e in package["ai_hyperparameter"]}
        assert (entries["vocab_size"], entries["tokenizer.class"]) == (
            "50257",
            "GPT2Tokenizer",
        )
    assert_no_path(tmp_path, text)
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", ["cli-model", "library-project", "wheel"])
def test_an_openvino_pair_is_one_package_that_contains_its_weights(
    tmp_path: Path, surface: str
) -> None:
    out = _write(surface, AiModelFormat.OPENVINO, tmp_path)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    weights = [e for e in graph if e.get("name", "").endswith("openvino_model.bin")]
    [file] = [e for e in weights if e["type"] == "software_File"]
    assert {h["algorithm"] for h in file["verifiedUsing"]} == {"sha256", "sha512"}
    [contains] = [
        e
        for e in graph
        if e.get("type") == "Relationship"
        and e.get("comment") == "Weights file of the model"
    ]
    assert contains["to"] == [file["spdxId"]]
    assert contains["from"] == _package({"@graph": graph})["spdxId"]
    assert len([e for e in graph if e.get("type") == "ai_AIPackage"]) == 1


@pytest.mark.parametrize("surface", ["cli-model", "library-project", "wheel"])
def test_the_same_input_gives_the_same_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, surface: str
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    first = _write(surface, AiModelFormat.OPENVINO, tmp_path / "one").read_bytes()
    second = _write(surface, AiModelFormat.OPENVINO, tmp_path / "two").read_bytes()
    assert first == second
    assert b"2023-11-14T22:13:20Z" in first  # the pinned time: not vacuous


def test_a_project_scan_says_the_no_reader_line_once_per_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = write_model_project(tmp_path / "proj", [])
    for fmt in _MODELS:
        _put(fmt, project / "demo" / str(fmt))
    out = tmp_path / "out.json"
    with caplog.at_level("INFO"):
        generate_project_sbom(project, output_path=out, offline=True)
    codes = [getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)]
    assert codes.count(_NO_READER) == len(_MODELS) - len(_REASONS)
    # each TensorFlow Lite or Core ML file that does not parse: its one
    # warning (B3)
    assert codes.count("model-unreadable") == len(_REASONS)


def test_a_beside_file_with_known_digests_has_a_size_only_when_it_is_there(
    tmp_path: Path,
) -> None:
    candidate = local_model_candidate(tmp_path / "m.tflite")
    known = HexDigests("a" * 64, "b" * 128)
    candidate = dataclasses.replace(candidate, measured=lambda _name: known)
    (tmp_path / "here.bin").write_bytes(b"1234")
    assert measure_beside(candidate, "here.bin") == ListedFile(
        "here.bin", "a" * 64, "b" * 128, 4
    )
    # Gone since the producer measured it: still its digests, no size.
    assert measure_beside(candidate, "gone.bin") == ListedFile(
        "gone.bin", "a" * 64, "b" * 128, None
    )
