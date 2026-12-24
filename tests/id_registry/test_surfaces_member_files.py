# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: with one ID registry, ``loom model`` and a project give
each member file of a model (its directory's files, the files beside it) the
one id the registry holds, and ``loom model`` numbers the others as it does
without a registry.

See also: test_surfaces_path_keys_models.py (the model's own package) and
:mod:`pitloom.assemble._model_local` (the lookup).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.assemble import (
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.assemble._model_local import model_registry_hits
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.model_member import COMPANION_ROLE, MemberFile
from pitloom.id_registry import FILE_TYPE, IdRegistry, RegistryEntry
from tests._model_fixtures import (
    DIRECTORY_FORMATS,
    UNREAD_FIXTURES,
    copy_directory_fixture,
    make_hf_model_folder,
    write_model_project,
)
from tests._symlink import CAN_SYMLINK
from tests._wheel_models import write_model_wheel

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("fixed_epoch")]

_REGISTRY = "reg.json"
_FIXTURES = Path(__file__).parents[1] / "fixtures" / "aimodels"


def _files(sbom: str) -> dict[str, str]:
    """Each ``software_File``'s name -> its id, no id twice."""
    graph = json.loads(sbom)["@graph"]
    ids = [e["spdxId"] for e in graph if "spdxId" in e]
    assert len(ids) == len(set(ids))
    return {e["name"]: e["spdxId"] for e in graph if e["type"] == "software_File"}


def _hf_folder(folder: Path) -> Path:
    """A read model, its Hugging Face files and another serialisation."""
    make_hf_model_folder(folder)
    shutil.copyfile(
        _FIXTURES / UNREAD_FIXTURES[AiModelFormat.FLAX], folder / "flax_model.msgpack"
    )
    return folder / "model.safetensors"


def _directory(fmt: AiModelFormat) -> Callable[[Path], Path]:
    return lambda folder: copy_directory_fixture(fmt, folder)


def _openvino_pair(folder: Path) -> Path:
    for suffix in (".xml", ".bin"):
        (source,) = (_FIXTURES / "openvino").glob(f"*{suffix}")
        shutil.copyfile(source, folder / f"pair{suffix}")
    return folder / "pair.xml"


def _package_and_files_beside(folder: Path) -> Path:
    _hf_folder(folder).unlink()
    return copy_directory_fixture(AiModelFormat.COREML_PACKAGE, folder)


_MODELS: dict[str, Callable[[Path], Path]] = {
    "openvino": _openvino_pair,
    "hugging-face": _hf_folder,
    "directory-and-files-beside": _package_and_files_beside,
    **{str(fmt): _directory(fmt) for fmt in DIRECTORY_FORMATS},
}


def _project_ids(project: Path) -> dict[str, str]:
    """The project's file ids by their name below ``demo/``."""
    sbom = generate_project_sbom(
        project, id_registry=project / _REGISTRY, offline=True, update_id_registry=False
    )
    return {k.removeprefix("demo/"): v for k, v in _files(sbom).items()}


def _registry(project: Path) -> IdRegistry:
    registry = IdRegistry.new("other", project_root=project)
    registry.generate([project / "demo"], project)
    registry.save(project / _REGISTRY)
    return registry


@pytest.mark.parametrize("kind", list(_MODELS))
def test_a_member_file_has_one_id_on_both_routes(kind: str, tmp_path: Path) -> None:
    project = write_model_project(tmp_path / "proj", [])
    model = _MODELS[kind](project / "demo")
    minted = _files(generate_model_sbom(model))
    held = {entry.spdx_id for entry in _registry(project).elements.values()}

    found = _files(generate_model_sbom(model, id_registry=project / _REGISTRY))

    assert found and found.keys() == minted.keys()
    assert not found.items() & minted.items()  # the registry's, not the series'
    assert set(found.values()) <= held
    assert found.items() <= _project_ids(project).items()


def test_a_file_not_held_is_numbered_as_without_a_registry(tmp_path: Path) -> None:
    """One file changed since the registry recorded it: a new id on both
    routes, and in ``loom model`` the one it has without a registry."""
    project = write_model_project(tmp_path / "proj", [])
    model = _hf_folder(project / "demo")
    registry = _registry(project)
    changed = project / "demo" / "tokenizer.json"
    changed.write_bytes(changed.read_bytes() + b"\n")
    minted = _files(generate_model_sbom(model))
    assert not minted["tokenizer.json"].endswith("-1")  # another comes first

    found = _files(generate_model_sbom(model, id_registry=project / _REGISTRY))

    assert dict(found.items() & minted.items()) == {
        "tokenizer.json": minted["tokenizer.json"]
    }
    entry = registry.get(FILE_TYPE, "demo/tokenizer.json")
    assert entry is not None
    assert _project_ids(project)["tokenizer.json"] != entry.spdx_id


@pytest.mark.parametrize("known", [True, False], ids=["same", "other"])
@pytest.mark.parametrize(
    ("kind", "key"),
    [
        ("hugging-face", "demo/config.json"),
        ("openvino", "demo/pair.bin"),
        (str(AiModelFormat.TF_SAVEDMODEL), "variables.data-00000-of-00001"),
    ],
    ids=["beside", "pair", "in-directory"],
)
def test_a_git_lfs_pointer_is_gated_by_its_oid(
    tmp_path: Path, kind: str, key: str, known: bool
) -> None:
    project = write_model_project(tmp_path / "proj", [])
    model = _MODELS[kind](project / "demo")
    (key,) = (
        k
        for (t, k) in _registry(project).elements
        if t == FILE_TYPE and k.endswith(key)
    )
    entry = IdRegistry.load(project / _REGISTRY).get(FILE_TYPE, key)
    assert entry is not None
    content = (project / key).read_bytes() + (b"" if known else b"more")
    (project / key).write_bytes(
        b"version https://git-lfs.github.com/spec/v1\n"
        b"oid sha256:%s\nsize %d\n"
        % (hashlib.sha256(content).hexdigest().encode(), len(content))
    )
    name = key.removeprefix("demo/")

    found = _files(generate_model_sbom(model, id_registry=project / _REGISTRY))

    assert (found[name] == entry.spdx_id) is known
    assert (_project_ids(project)[name] == entry.spdx_id) is known


@pytest.mark.parametrize("kind", ["hugging-face", str(AiModelFormat.COREML_PACKAGE)])
def test_a_path_typed_in_another_letter_case_is_the_one_on_disk(
    tmp_path: Path, kind: str
) -> None:
    project = write_model_project(tmp_path / "proj", [])
    model = _MODELS[kind](project / "demo")
    typed = project / "DEMO" / model.name.upper()
    if not typed.exists():
        pytest.skip("a case-sensitive file system")
    entries = _registry(project).elements.values()

    found = _files(generate_model_sbom(typed, id_registry=project / _REGISTRY))

    assert found
    assert set(found.values()) <= {entry.spdx_id for entry in entries}


@pytest.mark.parametrize("renamed", ["folder", "directory"])
def test_a_member_file_is_keyed_by_the_spelling_on_disk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, renamed: str
) -> None:
    """As the test above on any file system: the listing gives another
    spelling than the path given."""
    (tmp_path / "folder").mkdir()
    kind = "hugging-face" if renamed == "folder" else str(AiModelFormat.COREML_PACKAGE)
    model = _MODELS[kind](tmp_path / "folder")
    given = "folder" if renamed == "folder" else model.name
    registry = IdRegistry.new("other", project_root=tmp_path)
    registry.generate([tmp_path / "folder"], tmp_path)
    for type_name, key in list(registry.elements):
        registry.elements[(type_name, key.replace(given, "On-Disk"))] = (
            registry.elements.pop((type_name, key))
        )
    registry.save(tmp_path / _REGISTRY)
    monkeypatch.setattr(
        "pitloom.id_registry.keys._on_disk",
        lambda _ancestor, parts: tuple(
            "On-Disk" if part == given else part for part in parts
        ),
    )

    found = _files(generate_model_sbom(model, id_registry=tmp_path / _REGISTRY))

    held = {entry.spdx_id for entry in registry.elements.values()}
    assert found and set(found.values()) <= held


def test_an_id_held_for_two_files_goes_to_the_same_one_on_both_routes(
    tmp_path: Path,
) -> None:
    project = write_model_project(tmp_path / "proj", [])
    model = _hf_folder(project / "demo")
    registry = _registry(project)
    keys = [(FILE_TYPE, f"demo/{name}.json") for name in ("config", "tokenizer")]
    held = registry.elements[keys[1]].spdx_id
    first = registry.elements[keys[0]]
    registry.elements[keys[0]] = RegistryEntry(held, first.sha256)
    registry.save(project / _REGISTRY)

    found = _files(generate_model_sbom(model, id_registry=project / _REGISTRY))
    of_project = _project_ids(project)

    assert found["config.json"] == of_project["config.json"] == held


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs symbolic links")
def test_a_link_into_the_registry_root_is_not_its_target(tmp_path: Path) -> None:
    """The root inside the model directory: a link beside it, outside the
    root, leaves the id to the file it points to."""
    model = copy_directory_fixture(AiModelFormat.COREML_PACKAGE, tmp_path)
    root = model / "z"
    root.mkdir()
    (root / "real.txt").write_bytes(b"real")
    os.symlink("z/real.txt", model / "a.txt")
    registry = IdRegistry.new("other", project_root=root)
    registry.generate([root], root)
    registry.save(tmp_path / _REGISTRY)

    found = _files(generate_model_sbom(model, id_registry=tmp_path / _REGISTRY))

    entry = registry.get(FILE_TYPE, "real.txt")
    assert entry is not None
    assert found[f"{model.name}/z/real.txt"] == entry.spdx_id
    assert found[f"{model.name}/a.txt"] != entry.spdx_id


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs symbolic links")
@pytest.mark.parametrize("target", ["gone", "../shared"], ids=["dangling", "folder"])
def test_a_file_with_no_digest_is_not_looked_up(tmp_path: Path, target: str) -> None:
    """Its path alone does not say it is what the registry holds there."""
    project = write_model_project(tmp_path / "proj", [])
    model = copy_directory_fixture(AiModelFormat.COREML_PACKAGE, project / "demo")
    (project / "demo" / "shared").mkdir()
    link = model / "link"
    link.write_bytes(b"a file")
    registry = _registry(project)
    link.unlink()
    os.symlink(target, link, target_is_directory=target != "gone")

    found = _files(generate_model_sbom(model, id_registry=project / _REGISTRY))

    entry = registry.get(FILE_TYPE, f"demo/{model.name}/link")
    assert entry is not None
    assert found[f"{model.name}/link"] != entry.spdx_id


def test_an_id_held_for_a_file_and_a_card_dataset_is_the_files(
    tmp_path: Path,
) -> None:
    """A registry with one id of this document under two keys: the file takes
    it, and the dataset, never looked up, mints another."""
    model = _hf_folder(tmp_path)
    (tmp_path / "README.md").write_bytes(b"---\ndatasets:\n- squad\n---\n# x\n")
    graph = json.loads(generate_model_sbom(model, enrich=True))["@graph"]
    (dataset,) = (e["spdxId"] for e in graph if e["type"] == "dataset_DatasetPackage")
    registry = IdRegistry.new("other", project_root=tmp_path)
    config = hashlib.sha256((tmp_path / "config.json").read_bytes()).hexdigest()
    registry.elements[("dataset_DatasetPackage", "squad")] = RegistryEntry(
        dataset, None
    )
    registry.elements[(FILE_TYPE, "config.json")] = RegistryEntry(dataset, config)
    registry.save(tmp_path / _REGISTRY)

    found = generate_model_sbom(model, enrich=True, id_registry=tmp_path / _REGISTRY)

    assert _files(found)["config.json"] == dataset


def test_files_outside_the_registry_root_are_not_looked_up(tmp_path: Path) -> None:
    """Nothing tells two files of one name apart there."""
    model = _hf_folder(tmp_path / "models")
    config = (tmp_path / "models" / "config.json").read_bytes()
    root = tmp_path / "root"
    root.mkdir()
    registry = IdRegistry.new("other", project_root=root)
    registry.elements[(FILE_TYPE, "config.json")] = RegistryEntry(
        "urn:held", hashlib.sha256(config).hexdigest()
    )
    registry.save(root / _REGISTRY)

    found = generate_model_sbom(model, id_registry=root / _REGISTRY)

    assert _files(found) == _files(generate_model_sbom(model))


def test_a_registry_root_inside_the_models_folder_holds_its_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The model directory is the registry's root, and the argument ``.``."""
    model = copy_directory_fixture(AiModelFormat.COREML_PACKAGE, tmp_path)
    registry = IdRegistry.new("other", project_root=model)
    registry.generate([model], model)
    registry.save(tmp_path / _REGISTRY)
    monkeypatch.chdir(model)

    found = _files(generate_model_sbom(".", id_registry=tmp_path / _REGISTRY))

    assert found == {
        f"{model.name}/{key}": entry.spdx_id
        for (type_name, key), entry in registry.elements.items()
        if type_name == FILE_TYPE
    }


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs symbolic links")
def test_a_link_out_of_the_models_folder_is_not_looked_up(tmp_path: Path) -> None:
    project = write_model_project(tmp_path / "proj", [])
    model = _hf_folder(project / "demo")
    registry = _registry(project)
    config = project / "demo" / "config.json"
    shutil.move(config, project / "config.json")
    os.symlink(project / "config.json", config)

    found = _files(generate_model_sbom(model, id_registry=project / _REGISTRY))

    entry = registry.get(FILE_TYPE, "demo/config.json")
    assert entry is not None
    assert found["config.json"] != entry.spdx_id


def test_files_of_a_wheel_are_found_through_the_layout_alias(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A wheel keyed the files by their installed path; the ``INFO:`` that
    counts such hits counts the model and its files once."""
    folder = tmp_path / "src" / "demo"
    model = _hf_folder(folder)
    members = {f"demo/{p.name}": p.read_bytes() for p in sorted(folder.iterdir())}
    wheel = write_model_wheel(tmp_path / "dist", {"demo/__init__.py": b"", **members})
    registry = IdRegistry.new("other", project_root=tmp_path)
    registry.save(tmp_path / _REGISTRY)
    of_wheel = _files(generate_wheel_sbom(wheel, id_registry=tmp_path / _REGISTRY))

    with caplog.at_level(logging.INFO):
        found = _files(generate_model_sbom(model, id_registry=tmp_path / _REGISTRY))

    assert found == {name: of_wheel[f"demo/{name}"] for name in found}
    (said,) = [r.getMessage() for r in caplog.records if "layout alias" in r.message]
    assert f" {len(found) + 1} element(s)" in said


@pytest.mark.parametrize("kind", ["hugging-face", str(AiModelFormat.COREML_PACKAGE)])
def test_an_imported_model_sbom_keeps_its_file_ids(
    kind: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = _MODELS[kind](tmp_path)
    monkeypatch.chdir(tmp_path)
    first = _files(generate_model_sbom(model, output_path=tmp_path / "first.json"))
    registry = IdRegistry.new("other", project_root=tmp_path)
    registry.import_sbom(tmp_path / "first.json")
    registry.save(tmp_path / _REGISTRY)

    assert first == _files(generate_model_sbom(model, id_registry=tmp_path / _REGISTRY))


def test_a_model_directory_that_is_a_clones_root_looks_no_file_up(
    tmp_path: Path,
) -> None:
    """Its folder is out of the clone: no file beside it is of the model."""
    (tmp_path / "clone").mkdir()
    (tmp_path / "config.json").write_bytes(b"{}")
    member = MemberFile(
        "config.json", COMPANION_ROLE, hashlib.sha256(b"{}").hexdigest()
    )
    model = AiModelMetadata(name="m", member_files=[member])
    registry = IdRegistry.new("other", project_root=tmp_path)
    registry.generate([tmp_path], tmp_path)

    def found() -> set[str]:
        path = tmp_path / "clone"
        return set(model_registry_hits(registry, model, path, lambda: None).members)

    assert found() == {"config.json"}
    with reading_remote_clone(str(tmp_path / "clone")):
        assert found() == set()
