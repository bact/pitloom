# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom enrich --project-dir`` of a model file from outside the project: a
fragment of the project's own model only where all its weights are the same,
else none that the project's SBOM takes.

See also: tests/assemble/test_model_in_project.py.
"""

from __future__ import annotations

import errno
import json
import os
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.assemble import (
    _model_in_project,
    _model_weight_files,
    enrich_model,
    generate_project_sbom,
)
from pitloom.assemble._model_weight_files import same_weights
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.file_hash import sha256_digest
from pitloom.extract.ai_model.onnx_external import external_data_files
from pitloom.id_registry import AI_PACKAGE_TYPE, IdRegistry, RegistryEntry
from pitloom.messages import CodedFileNotFoundError
from tests._model_fixtures import copy_directory_fixture, unread_files
from tests._symlink import CAN_SYMLINK
from tests.assemble._same_name_models import (
    CARD,
    copy_package,
    model_ids,
    subject_of,
    twin_project,
    write_safetensors,
)

pytestmark = pytest.mark.platform  # files written, read and compared


def _run(monkeypatch: pytest.MonkeyPatch, *argv: object) -> int:
    monkeypatch.setattr("sys.argv", ["loom", *map(str, argv)])
    return main()


def _registry_of(sbom: Path, project: Path) -> dict[str, Any]:
    """The option for a registry of the ids of *sbom*, which is made again with
    it: it holds the base model by its name."""
    options: dict[str, Any] = {"id_registry": project / "ids.json"}
    held = IdRegistry("https://example.org/ids", path=options["id_registry"])
    held.import_sbom(sbom)
    graph = json.loads(sbom.read_text(encoding="utf-8"))["@graph"]
    (base,) = {e["spdxId"] for e in graph if e.get("name", "").endswith("basey")}
    held.elements[AI_PACKAGE_TYPE, "basey"] = RegistryEntry(base, None)
    held.save()
    text = generate_project_sbom(project, enrich=True, **options)
    sbom.write_text(text, encoding="utf-8")
    return options


def _packages(sbom: Path) -> list[str]:
    graph = json.loads(sbom.read_text(encoding="utf-8"))["@graph"]
    return sorted(e["name"] for e in graph if e["type"] == "ai_AIPackage")


@pytest.mark.parametrize("surface", ["cli", "library"])
@pytest.mark.parametrize("registry", [False, True], ids=["plain", "registry"])
@pytest.mark.parametrize("base", ["basey", "org/basey"], ids=["no-owner", "owner"])
def test_a_model_named_as_a_base_model_is_not_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    base: str,
    registry: bool,
    surface: str,
) -> None:
    """Its fragment names no model of the project's SBOM: the merge fails."""
    project = twin_project(tmp_path / "p", "a")
    card = f"---\nbase_model: {base}\n---\n"
    (project / "demo" / "a" / "README.md").write_bytes(card.encode())
    other = tmp_path / "o" / "basey.safetensors"
    write_safetensors(other, "other")
    (other.parent / "README.md").write_bytes(CARD.format("OTHER").encode())
    folder = tmp_path / "sboms"
    folder.mkdir()
    sbom, fragment = folder / "base.json", folder / "fragment.json"
    sbom.write_text(generate_project_sbom(project, enrich=True), encoding="utf-8")
    options = _registry_of(sbom, project) if registry else {}
    assert _packages(sbom) == sorted([base, "m"])
    if surface == "library":
        text = enrich_model(other, project_target=project, **options)
        fragment.write_text(text, encoding="utf-8")
    else:
        argv = ["enrich", other, "--project-dir", project, "-o", fragment]
        for path in options.values():
            argv += ["--id-registry", path]
        assert _run(monkeypatch, *argv) == 0
    assert subject_of(other, project, **options).endswith("#AIPackage-basey-0")
    capfd.readouterr()
    merged = tmp_path / "merged.json"
    assert _run(monkeypatch, "merge", folder, "-o", merged) == 1
    assert "[reference-not-found" in capfd.readouterr().err
    assert not merged.exists()


@pytest.mark.parametrize("held", ["file", "changed-file", "directory", "name"])
def test_a_registry_says_which_file_it_is_by_its_bytes_only(
    tmp_path: Path, held: str
) -> None:
    """A directory has none, and its path, as the name of a file outside the
    registry's root, can be that of a base model."""
    project = twin_project(tmp_path / "p", "a")
    if held == "directory":
        model = copy_directory_fixture(AiModelFormat.TF_SAVEDMODEL, tmp_path)
    else:
        model = tmp_path / "n.safetensors"
        write_safetensors(model, "other")
    root = project if held == "name" else tmp_path
    registry = IdRegistry("https://example.org/ids", path=root / "ids.json")
    by_bytes = held in ("file", "changed-file")
    sha256 = sha256_digest(model).hex() if by_bytes else None
    key = model.stem if held == "name" else model.name
    spdx_id = registry.register(AI_PACKAGE_TYPE, key, sha256=sha256)
    registry.save()
    (tmp_path / "README.md").write_bytes(CARD.format("OTHER").encode())
    if held == "changed-file":
        write_safetensors(model, "retrained")
    subject = subject_of(model, project, id_registry=registry.path)
    assert (subject == spdx_id) is (held == "file")
    assert subject.endswith("-0") is (held != "file")


def _openvino(folder: Path, mark: bytes) -> tuple[Path, Path]:
    files = unread_files(AiModelFormat.OPENVINO)
    (xml,) = (path for name, path in files.items() if name.endswith(".xml"))
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(xml, folder / xml.name)
    weights = folder / f"{xml.stem}.bin"
    weights.write_bytes(mark)
    return folder / xml.name, weights


def _onnx(folder: Path, mark: bytes) -> tuple[Path, Path]:
    onnx = pytest.importorskip("onnx")
    tensor = onnx.TensorProto(name="w", data_type=1, dims=[1])
    tensor.data_location = onnx.TensorProto.EXTERNAL
    tensor.external_data.add(key="location", value="data/w.bin")
    graph = onnx.helper.make_graph([], "g", [], [], [tensor])
    (folder / "data").mkdir(parents=True, exist_ok=True)
    model, weights = folder / "m.onnx", folder / "data" / "w.bin"
    model.write_bytes(onnx.helper.make_model(graph).SerializeToString())
    weights.write_bytes(mark)
    return model, weights


def _shards(
    folder: Path, mark: bytes, name: str = "m-{:05d}-of-00002"
) -> tuple[Path, Path]:
    model = folder / f"{name.format(1)}.safetensors"
    write_safetensors(model, "first")
    other = folder / f"{name.format(2)}.safetensors"
    write_safetensors(other, mark.decode())
    return model, other


def _short_shards(folder: Path, mark: bytes) -> tuple[Path, Path]:
    return _shards(folder, mark, "m-{}-of-2")


@pytest.mark.parametrize("write", [_openvino, _onnx, _shards, _short_shards])
def test_a_copy_is_the_model_only_with_all_its_weights(
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    write: Callable[[Path, bytes], tuple[Path, Path]],
) -> None:
    project = twin_project(tmp_path / "p", "z")
    folder = project / "demo" / "a"
    model, ours = write(folder, b"ours")
    (folder / "README.md").write_bytes(CARD.format("a").encode())
    want = model_ids(project)[f"demo/a/{model.name}"]
    away = tmp_path / "o"
    copy, weights = write(away, b"ours")
    (away / "README.md").write_bytes(CARD.format("OTHER").encode())
    assert copy.read_bytes() == model.read_bytes()
    for path in (ours, weights):  # as an unpacked archive's
        os.utime(path, (1, 1))
    capfd.readouterr()
    assert subject_of(copy, project) == want
    assert f"same bytes, FILE=demo/a/{model.name}" in capfd.readouterr().err
    weights.write_bytes(weights.read_bytes().replace(b"ours", b"them"))
    os.utime(weights, (1, 1))  # another file of the size and time of the last
    with pytest.raises(CodedFileNotFoundError, match=f"demo/a/{model.name}"):
        enrich_model(copy, project_target=project)
    if write is not _openvino:  # an ``.xml`` alone is no model
        weights.unlink()
        with pytest.raises(CodedFileNotFoundError, match=f"demo/a/{model.name}"):
            enrich_model(copy, project_target=project)


@pytest.mark.parametrize("package", [True, False], ids=["damaged", "no-onnx"])
def test_a_copy_of_an_onnx_model_that_is_not_parsed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, package: bool
) -> None:
    """What files it has its weights in is not known."""
    project = twin_project(tmp_path / "p", "z")
    model, _ = _onnx(project / "demo" / "a", b"ours")
    if package:
        model.write_bytes(b"\x08\x07\xff\xff\xffgarbage" * 9)
    else:
        monkeypatch.setitem(sys.modules, "onnx", None)
    copy = tmp_path / "o" / model.name
    copy.parent.mkdir()
    shutil.copyfile(model, copy)
    with pytest.raises(CodedFileNotFoundError, match="demo/a/m.onnx"):
        enrich_model(copy, project_target=project)
    enrich_model(model, project_target=project)  # the project's own is one


def test_a_shard_under_a_name_that_is_none_shows_nothing(tmp_path: Path) -> None:
    shard, _ = _shards(tmp_path, b"w")
    renamed = tmp_path / "n.safetensors"
    shutil.copyfile(shard, renamed)
    assert same_weights(shard, shard, AiModelFormat.SAFETENSORS)
    assert not same_weights(renamed, shard, AiModelFormat.SAFETENSORS)
    assert not same_weights(shard, renamed, AiModelFormat.SAFETENSORS)


def test_a_weights_file_that_cannot_be_read_shows_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    models = [_openvino(tmp_path / folder, b"w")[0] for folder in "ab"]
    assert same_weights(models[0], models[1], AiModelFormat.OPENVINO)

    def refuse(path: Path) -> bytes:
        raise OSError(errno.EIO, os.strerror(errno.EIO), str(path))

    monkeypatch.setattr(_model_weight_files, "sha256_digest", refuse)
    assert not same_weights(models[0], models[1], AiModelFormat.OPENVINO)


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs the right to make a symlink")
def test_a_link_without_the_weights_beside_it_is_not_the_model(tmp_path: Path) -> None:
    project = twin_project(tmp_path / "p", "z")
    model, _ = _shards(project / "demo" / "a", b"ours")
    link = tmp_path / "o" / model.name
    link.parent.mkdir()
    link.symlink_to(model)
    with pytest.raises(CodedFileNotFoundError, match=f"demo/a/{model.name}"):
        enrich_model(link, project_target=project)


def test_of_two_models_of_the_same_bytes_the_one_with_its_weights(
    tmp_path: Path,
) -> None:
    project = twin_project(tmp_path / "p", "z")
    for folder in "ab":
        model, _ = _openvino(project / "demo" / folder, folder.encode())
        card = model.parent / "README.md"
        card.write_bytes(CARD.format(folder).encode())
    copy, _ = _openvino(tmp_path / "o", b"b")
    (copy.parent / "README.md").write_bytes(CARD.format("OTHER").encode())
    ids = model_ids(project)
    assert subject_of(copy, project) == ids[f"demo/b/{copy.name}"]
    _openvino(project / "demo" / "a", b"b")
    with pytest.raises(CodedFileNotFoundError, match=f"demo/a/{copy.name}, demo/b"):
        enrich_model(copy, project_target=project)


def test_a_file_of_a_model_directory_is_not_that_model(tmp_path: Path) -> None:
    """Its weights are in other files of the directory."""
    project = twin_project(tmp_path / "p", "z")
    package = copy_package(project / "demo" / "pk")
    (spec,) = package.rglob("*.mlmodel")
    copy = tmp_path / "o" / spec.name
    copy.parent.mkdir()
    shutil.copyfile(spec, copy)
    with pytest.raises(CodedFileNotFoundError, match=package.name):
        enrich_model(copy, project_target=project)


@pytest.mark.parametrize(
    "location",
    ["", "../w.bin", "/w.bin", "C:w.bin", "..\\w.bin", "w\0.bin", "gone.bin"],
    ids=["none", "above", "root", "drive", "above-windows", "nul", "missing"],
)
def test_weights_that_are_no_file_in_the_folder_show_nothing(
    tmp_path: Path, location: str
) -> None:
    onnx = pytest.importorskip("onnx")
    tensor = onnx.TensorProto(name="w", data_type=1, dims=[1])
    tensor.data_location = onnx.TensorProto.EXTERNAL
    if location:
        tensor.external_data.add(key="location", value=location)
    graph = onnx.helper.make_graph([], "g", [], [], [tensor])
    data = onnx.helper.make_model(graph).SerializeToString()
    (tmp_path / "w.bin").write_bytes(b"w")
    models = [tmp_path / folder / "m.onnx" for folder in "ab"]
    for model in models:
        model.parent.mkdir()
        model.write_bytes(data)
        if os.name == "posix" and location.startswith(("C:", "..\\")):
            (model.parent / location).write_bytes(b"w")  # a plain name here
    assert not same_weights(models[0], models[1], AiModelFormat.ONNX)


def test_external_data_is_found_wherever_a_tensor_is(tmp_path: Path) -> None:
    onnx = pytest.importorskip("onnx")
    make = onnx.helper

    def tensor(name: str) -> Any:
        made = onnx.TensorProto(name=name, data_type=1, dims=[1])
        made.data_location = onnx.TensorProto.EXTERNAL
        made.external_data.add(key="location", value=name)
        return made

    def sparse(name: str) -> Any:
        made = onnx.SparseTensorProto(dims=[1])
        made.values.CopyFrom(tensor(f"{name}-values"))
        made.indices.CopyFrom(tensor(f"{name}-indices"))
        return made

    def graph(name: str, *nodes: Any) -> Any:
        return make.make_graph(list(nodes), "g", [], [], [tensor(name)])

    node = make.make_node("Op", [], [])
    node.attribute.add(name="t", type=4).t.CopyFrom(tensor("t"))
    node.attribute.add(name="ts", type=9).tensors.append(tensor("ts"))
    node.attribute.add(name="s", type=11).sparse_tensor.CopyFrom(sparse("s"))
    node.attribute.add(name="ss", type=12).sparse_tensors.append(sparse("ss"))
    node.attribute.add(name="g", type=5).g.CopyFrom(graph("g"))
    node.attribute.add(name="gs", type=10).graphs.append(graph("gs"))
    model = make.make_model(graph("top", node))
    model.graph.sparse_initializer.append(sparse("top-s"))
    function = model.functions.add(name="f")
    function.node.add().attribute.add(name="t", type=4).t.CopyFrom(tensor("f"))
    function.attribute_proto.add(name="t", type=4).t.CopyFrom(tensor("default"))
    info = model.training_info.add()
    info.initialization.CopyFrom(graph("init"))
    info.algorithm.CopyFrom(graph("algorithm"))
    names = ["t", "ts", "g", "gs", "top", "f", "default", "init", "algorithm"]
    names += [
        f"{s}-{part}" for s in ("s", "ss", "top-s") for part in ("indices", "values")
    ]
    model.graph.initializer.add(name="inside", data_type=1, dims=[1])
    path = tmp_path / "m.onnx"
    path.write_bytes(model.SerializeToString())
    assert external_data_files(path) == sorted(names)


@pytest.mark.parametrize("folder_id", [None, (1, 1)], ids=["no-id", "one-folder"])
def test_a_file_in_another_folder_or_letter_case_is_another(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, folder_id: tuple[int, int] | None
) -> None:
    """Where the file system gives folders no identity, and where it tells
    ``m`` from ``M`` in one folder."""
    project = twin_project(tmp_path / "p", "a")
    name = "m.safetensors" if folder_id is None else "M.safetensors"
    other = tmp_path / "o" / name
    write_safetensors(other, "other")
    (other.parent / "README.md").write_bytes(CARD.format("OTHER").encode())
    asked: list[Any] = []

    def file_id(path: Any) -> tuple[int, int] | None:
        asked.append(path)
        return folder_id

    monkeypatch.setattr(_model_in_project, "file_id", file_id)
    if folder_id is None:
        with pytest.raises(CodedFileNotFoundError):
            enrich_model(other, project_target=project)
    else:
        assert subject_of(other, project).endswith("#AIPackage-M-0")
    assert asked
