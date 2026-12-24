# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each surface that reads a model on disk takes the same facts from the
Hugging Face files beside it and lists them as files of the model: ``loom
model`` on the file and on its folder, ``loom generate``, the library's
model route, a project scan (``loom project``, the library, the Hatchling
hook). A wheel's member has none read, and ``loom enrich`` lists none. The
SBOM is schema-valid, names no temporary path, and is the same bytes on a
second run.

See also: tests/extract/model_sidecars/test_model_sidecar_facts.py (the
facts and their claims).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    enrich_model,
    generate_git_sbom,
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.config import PitloomConfig
from pitloom.extract import _model_sidecars
from pitloom.extract.ai_model.hf_config import MODEL_CONFIG_MAX_CONTAINERS
from pitloom.extract.remote import git_url
from tests._git_http_server import git
from tests._loom_child import run_loom
from tests._model_fixtures import (
    HF_FOLDER_SIDECARS,
    fixture_path,
    make_hf_model_folder,
    write_model_project,
)
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_LOOSE = ["cli-file", "cli-folder", "cli-generate", "library-model"]
_PROJECT = ["cli-project", "library-project", "hook"]
_COMMENT = "Configuration and tokenizer files of the model"
_METADATA_COMMENT = "Configuration files that describe the model"
_COUNT = "property.tokenizer_vocabulary_size"


def _write(surface: str, tmp_path: Path, *, full: bool = False) -> Path:
    """The SBOM *surface* writes for the fixture folder (at the ``full``
    provenance detail when *full*)."""
    out = tmp_path / "out.spdx3.json"
    tmp_path.mkdir(parents=True, exist_ok=True)
    config = tmp_path / "full.toml"
    config.write_bytes(b'[tool.pitloom.provenance]\ndetail = "full"\n')
    extra = ["--config", str(config)] if full else []
    if surface in _LOOSE:
        folder = make_hf_model_folder(tmp_path / "hf")
        model = folder / "model.safetensors"
        if surface == "library-model":
            generate_model_sbom(model, output_path=out)
            return out
        command = "generate" if surface == "cli-generate" else "model"
        target = folder if surface == "cli-folder" else model
        done = run_loom([command, str(target), "-o", str(out), *extra], tmp_path)
    elif surface == "wheel":
        staged = make_hf_model_folder(tmp_path / "staged")
        members = {f"demo/hf/{p.name}": p.read_bytes() for p in staged.iterdir()}
        generate_wheel_sbom(
            write_model_wheel(tmp_path / "dist", members), output_path=out
        )
        return out
    else:
        project = write_model_project(tmp_path / "proj", [])
        make_hf_model_folder(project / "demo" / "hf")
        if surface == "library-project":
            generate_project_sbom(project, output_path=out, offline=True)
            return out
        if surface == "hook":
            build_data: dict[str, Any] = {}
            hook = make_hook(str(project), {})
            hook.initialize("standard", build_data)
            staged_file = staged_sbom(build_data)
            assert staged_file is not None
            shutil.copyfile(staged_file, out)
            hook.finalize("standard", build_data, "")
            return out
        done = run_loom(["project", str(project), "-o", str(out), *extra], tmp_path)
    assert done.returncode == 0, done.stderr
    return out


def _package(graph: list[dict[str, Any]]) -> dict[str, Any]:
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    return package


def _fields(graph: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """The claims of the one model's ``fields`` annotation, by field."""
    package = _package(graph)
    [statement] = [
        e["statement"]
        for e in graph
        if e.get("type") == "Annotation"
        and e.get("subject") == package["spdxId"]
        and '"kind":"fields"' in e["statement"]
    ]
    fields: dict[str, dict[str, str]] = json.loads(statement)["field"]
    return fields


@pytest.mark.parametrize("surface", [*_LOOSE, *_PROJECT])
def test_every_surface_takes_the_facts_and_lists_the_files(
    tmp_path: Path, surface: str
) -> None:
    out = _write(surface, tmp_path)
    text = out.read_text(encoding="utf-8")
    graph = json.loads(text)["@graph"]
    package = _package(graph)
    assert package["ai_typeOfModel"] == ["gpt2", "GPT2LMHeadModel"]
    stated = {h["key"]: h["value"] for h in package["ai_hyperparameter"]}
    assert stated["vocab_size"] == "50257" and stated["generation.top_p"] == "0.95"
    assert not {"loader_model_type", "tokenizer.class"} & set(stated)
    # the files: one relationship, to file elements that carry their hashes
    [contains] = [e for e in graph if e.get("comment") == _COMMENT]
    assert (contains["type"], contains["relationshipType"]) == (
        "Relationship",
        "contains",
    )
    assert contains["from"] == package["spdxId"]
    files = [e for e in graph if e.get("spdxId") in contains["to"]]
    prefix = "demo/hf/" if surface in _PROJECT else ""
    assert sorted(f["name"] for f in files) == sorted(
        prefix + name for name in HF_FOLDER_SIDECARS
    )
    # and, beside it, that the two config files are metadata about the model
    [metadata] = [e for e in graph if e.get("relationshipType") == "hasMetadata"]
    assert (metadata["type"], metadata["from"], metadata["comment"]) == (
        "Relationship",
        package["spdxId"],
        _METADATA_COMMENT,
    )
    assert set(metadata["to"]) < set(contains["to"])
    assert [f["name"] for f in files if f["spdxId"] in metadata["to"]] == [
        f"{prefix}config.json",
        f"{prefix}generation_config.json",
    ]
    for file in files:
        assert file["type"] == "software_File"
        assert {h["algorithm"] for h in file["verifiedUsing"]} >= {"sha256"}
    # one element per file, whoever else lists it (a project's own files)
    names = [e["name"] for e in graph if e.get("type") == "software_File"]
    assert len(names) == len(set(names))
    # at the minimal detail a plain statement of a file beside the model is
    # implied by its field; the count Pitloom made is kept
    claims = _fields(graph)
    beside = {k: v for k, v in claims.items() if v.get("kind") == "companion-file"}
    assert beside == {
        _COUNT: {
            "asserter": "sbom-tool",
            "basis": "measured",
            "container": "demo/hf" if surface in _PROJECT else "hf",
            "kind": "companion-file",
            "location": "#/model/vocab",
            "method": "derived",
            "source": "tokenizer.json",
            "technique": "element-count",
        }
    }
    assert_no_path(tmp_path, text)
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", ["cli-file", "cli-project"])
def test_the_full_detail_keeps_every_claim(tmp_path: Path, surface: str) -> None:
    graph = json.loads(_write(surface, tmp_path, full=True).read_bytes())["@graph"]
    beside = {
        field: claim
        for field, claim in _fields(graph).items()
        if claim.get("kind") == "companion-file"
    }
    assert set(beside) == {
        "type_of_model",
        "architecture",
        "property.loader_model_type",
        "property.tokenizer_class",
        "property.tokenizer_max_length",
        _COUNT,
        "hyperparameter.generation.max_new_tokens",
        "hyperparameter.generation.temperature",
        "hyperparameter.generation.top_p",
        "hyperparameter.torch_dtype",
        "hyperparameter.vocab_size",
    }
    assert beside["type_of_model"] == {
        "asserter": "originator",
        "basis": "declared",
        "container": "demo/hf" if surface == "cli-project" else "hf",
        "kind": "companion-file",
        "location": "#/model_type",
        "source": "config.json",
    }


def test_a_wheel_s_model_takes_nothing_from_the_files_shipped_beside_it(
    tmp_path: Path,
) -> None:
    out = _write("wheel", tmp_path)
    text = out.read_text(encoding="utf-8")
    graph = json.loads(text)["@graph"]
    package = _package(graph)
    assert "ai_typeOfModel" not in package
    assert "companion-file" not in text and _COMMENT not in text
    assert "hasMetadata" not in text
    assert any(e.get("name") == "demo/hf/config.json" for e in graph)  # shipped


@pytest.mark.parametrize("surface", ["cli-file", "library-project"])
def test_the_same_input_gives_the_same_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, surface: str
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    first = _write(surface, tmp_path / "one").read_bytes()
    second = _write(surface, tmp_path / "two").read_bytes()
    assert first == second
    assert b"2023-11-14T22:13:20Z" in first  # the pinned time: not vacuous


def test_the_model_s_own_metadata_annotation_holds_the_properties(
    tmp_path: Path,
) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    text = generate_model_sbom(folder / "model.safetensors")
    [statement] = [
        json.loads(e["statement"])
        for e in json.loads(text)["@graph"]
        if e.get("type") == "Annotation" and "artifact-metadata" in e["statement"]
    ]
    assert statement["metadata"] == {
        "format": "pt",
        "loader_model_type": "gpt2",
        "tokenizer_class": "GPT2Tokenizer",
        "tokenizer_max_length": "1024",
        "tokenizer_vocabulary_size": "14",
    }
    assert statement["valueTypes"] == {
        "tokenizer_max_length": "integer",
        "tokenizer_vocabulary_size": "integer",
    }


def test_enrich_reads_no_file_beside_the_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Its fragment holds no file and no fact of the model: a file beside
    it is not opened, so nothing is said of one that would not parse."""
    folder = make_hf_model_folder(tmp_path / "hf")
    (folder / "config.json").write_bytes(b"{")

    def refuse(*_: Any, **__: Any) -> Any:
        raise AssertionError("a file beside the model was read")

    monkeypatch.setattr(_model_sidecars, "read_sidecar", refuse)
    fragment = enrich_model(
        folder / "model.safetensors", enrich=False, pitloom_config=PitloomConfig()
    )
    assert "software_File" not in fragment and _COMMENT not in fragment
    assert "hasMetadata" not in fragment
    assert "json-malformed" not in capsys.readouterr().err


def test_each_run_in_one_process_says_its_warnings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A second library run is no repeat: its SBOM holds the outcomes, so
    its stderr says them."""
    folder = make_hf_model_folder(tmp_path / "hf")
    (folder / "config.json").write_bytes(b"{")
    deep = b"[" * (MODEL_CONFIG_MAX_CONTAINERS + 1)
    (folder / "generation_config.json").write_bytes(deep)
    said = []
    for _ in range(2):
        text = generate_model_sbom(folder / "model.safetensors")
        assert "Outcome: failed | Reason: source-malformed" in text
        assert "Outcome: refused | Reason: over-reader-model-limit" in text
        said.append(capsys.readouterr().err)
    assert said[0] == said[1]
    assert (
        said[0].count("[json-malformed]")
        == said[0].count("[over-cap/reader-model-limit]")
        == 1
    )


def test_in_a_src_layout_the_claim_names_the_folder_on_disk(tmp_path: Path) -> None:
    """``Container`` is where the file was read (the physical path); the
    file element is named as the build ships it (the distribution path)."""
    project = tmp_path / "proj"
    make_hf_model_folder(project / "src" / "demo" / "hf")
    (project / "src" / "demo" / "__init__.py").write_bytes(b"")
    (project / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "demo"\nversion = "1.0"\n'
        b'[tool.hatch.build.targets.wheel]\npackages = ["src/demo"]\n'
    )
    out = tmp_path / "out.spdx3.json"
    generate_project_sbom(project, output_path=out, offline=True)
    graph = json.loads(out.read_bytes())["@graph"]
    assert _fields(graph)[_COUNT]["container"] == "src/demo/hf"
    [contains] = [e for e in graph if e.get("comment") == _COMMENT]
    names = sorted(e["name"] for e in graph if e.get("spdxId") in contains["to"])
    assert names == sorted(f"demo/hf/{name}" for name in HF_FOLDER_SIDECARS)


@pytest.fixture(name="local_git")
def _local_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow ``file:`` URLs, and isolate ``git`` from the user's config."""
    monkeypatch.setattr(git_url, "ALLOWED_SCHEMES", frozenset({"file"}))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)


def _repository(root: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """The URL of *root* made a Git repository, clones of it kept in a
    folder of the test's own."""
    git(root, "init", "-q")
    git(root, "checkout", "-q", "-b", "main")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "one")
    scratch = root.with_name("scratch")
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    return f"file://{root}"


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
@pytest.mark.skipif(sys.platform == "win32", reason="file:// URLs of POSIX paths")
@pytest.mark.usefixtures("local_git")
def test_in_a_git_url_s_clone_the_files_are_the_repository_s(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same files read in a fetched checkout: the kind says where they
    were read (``repository``, named by their path in it, the address the
    container), and no temporary name of the clone is written."""
    url = _repository(make_hf_model_folder(tmp_path / "gitrepo"), monkeypatch)
    text = generate_git_sbom(url, sbom_kind="model")
    graph = json.loads(text)["@graph"]
    assert _package(graph)["ai_typeOfModel"] == ["gpt2", "GPT2LMHeadModel"]
    count = _fields(graph)[_COUNT]
    assert (count["kind"], count["source"]) == ("repository", "tokenizer.json")
    assert count["container"].startswith(url)
    assert "companion-file" not in text and "pitloom-git-" not in text
    [contains] = [e for e in graph if e.get("comment") == _COMMENT]
    assert len(contains["to"]) == len(HF_FOLDER_SIDECARS)
    [metadata] = [e for e in graph if e.get("comment") == _METADATA_COMMENT]
    assert len(metadata["to"]) == 2 and set(metadata["to"]) < set(contains["to"])


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
@pytest.mark.skipif(sys.platform == "win32", reason="file:// URLs of POSIX paths")
@pytest.mark.usefixtures("local_git")
def test_a_model_of_a_clone_whose_reader_is_not_run_takes_the_facts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The gate is of the model's reader; the JSON files beside it are read
    as in any clone."""
    folder = make_hf_model_folder(tmp_path / "gitrepo")
    (folder / "model.safetensors").unlink()
    shutil.copyfile(fixture_path(AiModelFormat.ONNX), folder / "model.onnx")
    out = tmp_path / "out.spdx3.json"
    url = _repository(folder, monkeypatch)
    generate_git_sbom(url, sbom_kind="model", output_path=out)
    text = out.read_text(encoding="utf-8")
    assert "Outcome: refused | Reason: reader-not-run" in text
    assert "[reader-unsafe/remote]" in capsys.readouterr().err
    graph = json.loads(text)["@graph"]
    assert _package(graph)["ai_typeOfModel"] == ["gpt2", "GPT2LMHeadModel"]
    assert _fields(graph)[_COUNT]["kind"] == "repository"
    [contains] = [e for e in graph if e.get("comment") == _COMMENT]
    assert len(contains["to"]) == len(HF_FOLDER_SIDECARS)
    assert_spdx3_valid(out)
