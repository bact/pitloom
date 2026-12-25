# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each surface that finds a model file gives the same entry for a file in a
format Pitloom recognises and has no reader for: ``loom model`` and the
library's model route, a project scan (``loom project``, the library, the
Hatchling hook) and a wheel. The SBOM is schema-valid, names no temporary
path, and is the same bytes on a second run.

See also: tests/extract/scanner/test_scanner_unread_formats.py (the entries).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import hashlib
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
from pitloom.core.project import ProjectFile
from pitloom.extract._model_directory_walk import ListedFile
from pitloom.extract._unread_entry import measure_beside
from pitloom.extract.scan_candidates import BesideFiles
from pitloom.extract.scanner_project import local_model_candidate, project_candidates
from pitloom.logging_config import CODE_ATTR
from tests._loom_child import run_loom
from tests._model_fixtures import write_model_project
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_FIXTURES = Path(__file__).parents[1] / "fixtures" / "aimodels"
#: format -> its fixture folder and the name of its model file.
_MODELS = {
    AiModelFormat.FLAX: ("flax", "flax_model.msgpack"),
    AiModelFormat.OPENVINO: ("openvino", "openvino_model.xml"),
    AiModelFormat.RUST_OT: ("rust_ot", "rust_model.ot"),
}
_SURFACES = ["cli-model", "library-model", "library-project", "hook", "wheel"]


def _put(fmt: AiModelFormat, folder: Path) -> Path:
    """The fixture of *fmt* (and its ``.bin``) in *folder*; the model
    file."""
    folder.mkdir(parents=True, exist_ok=True)
    source = _FIXTURES / _MODELS[fmt][0]
    for part in source.iterdir():
        if part.suffix not in {".md", ".py"}:
            shutil.copyfile(part, folder / part.name)
    return folder / _MODELS[fmt][1]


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
        model = _put(fmt, staged)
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


#: How every surface ends the outcome of a format with no reader, whatever
#: names the source and whatever holds it.
_OUTCOME_TAIL = " | Outcome: failed | Reason: no-reader | Reason-Class: unable"


def _provenance(sbom: dict[str, Any]) -> dict[str, Any]:
    """The structured provenance of the one model of *sbom*."""
    package = _package(sbom)
    [statement] = [
        e["statement"]
        for e in sbom["@graph"]
        if e.get("type") == "Annotation"
        and e.get("subject") == package["spdxId"]
        and '"kind":"fields"' in e["statement"]
    ]
    loaded: dict[str, Any] = json.loads(statement)
    return loaded


@pytest.mark.parametrize("surface", _SURFACES)
@pytest.mark.parametrize("fmt", sorted(_MODELS, key=str), ids=str)
def test_every_surface_lists_the_file_with_the_same_facts(
    tmp_path: Path, surface: str, fmt: AiModelFormat
) -> None:
    out = _write(surface, fmt, tmp_path)
    text = out.read_text(encoding="utf-8")
    sbom = json.loads(text)
    package = _package(sbom)
    name = _MODELS[fmt][1]
    assert package["name"] == Path(name).stem
    assert f"pkg:generic/{name}?checksum=sha256:" in package["software_packageUrl"]
    assert {d["algorithm"] for d in package["verifiedUsing"]} == {"sha256", "sha512"}
    # no fact of the content: its name only, and nothing made up for the rest
    assert "ai_typeOfModel" not in package
    assert "ai_hyperparameter" not in package
    provenance = _provenance(sbom)
    assert set(provenance["field"]) == {"model_format", "name"}
    # its format, told by its bytes or by the name its format gives the file
    told = provenance["field"]["model_format"]
    signature = fmt == AiModelFormat.OPENVINO
    assert told["technique"] == (
        "format-signature" if signature else "conventional-file-name"
    )
    assert told["source"].endswith(name)
    assert f"Model file format: {fmt}\n" in package["comment"]
    # one outcome, the same on every surface: the file as its own content
    [outcome] = provenance["source_outcome"]
    assert outcome.endswith(_OUTCOME_TAIL)
    assert " | Kind: artifact-content" in outcome
    assert ("Container:" in outcome) is (surface == "wheel")
    assert outcome.split(" | ", 1)[0].endswith(name)
    assert outcome in package["comment"]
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
    assert codes.count("no-reader") == len(_MODELS)


def test_a_beside_file_with_known_digests_has_a_size_only_when_it_is_there(
    tmp_path: Path,
) -> None:
    candidate = local_model_candidate(tmp_path / "m.mlmodel")
    known = HexDigests("a" * 64, "b" * 128)
    candidate = dataclasses.replace(
        candidate, beside=BesideFiles(measured=lambda _name: known)
    )
    (tmp_path / "here.bin").write_bytes(b"1234")
    assert measure_beside(candidate, "here.bin") == ListedFile(
        "here.bin", "a" * 64, "b" * 128, 4
    )
    # Gone since the producer measured it: still its digests, no size.
    assert measure_beside(candidate, "gone.bin") == ListedFile(
        "gone.bin", "a" * 64, "b" * 128, None
    )


def test_a_file_on_disk_that_the_projects_list_does_not_hold_is_not_measured(
    tmp_path: Path,
) -> None:
    for name in ("m.mlmodel", "listed.bin", "unlisted.bin"):
        (tmp_path / name).write_bytes(b"1234")
    files = [ProjectFile(name, f"pkg/{name}") for name in ("m.mlmodel", "listed.bin")]
    candidate = next(iter(project_candidates(tmp_path, files)))
    digest = hashlib.sha256(b"1234").hexdigest()
    assert measure_beside(candidate, "listed.bin").sha256 == digest  # the control
    assert measure_beside(candidate, "unlisted.bin") == ListedFile("unlisted.bin")
