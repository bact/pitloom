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
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.id_registry import FILE_TYPE, IdRegistry, RegistryEntry
from tests._model_fixtures import (
    DIRECTORY_FORMATS,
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
    (folder / "flax_model.msgpack").write_bytes(b"flax weights")
    return folder / "model.safetensors"


def _directory(fmt: AiModelFormat) -> Callable[[Path], Path]:
    return lambda folder: copy_directory_fixture(fmt, folder)


def _openvino_pair(folder: Path) -> Path:
    for suffix in (".xml", ".bin"):
        (source,) = (_FIXTURES / "openvino").glob(f"*{suffix}")
        shutil.copyfile(source, folder / f"pair{suffix}")
    return folder / "pair.xml"


_MODELS: dict[str, Callable[[Path], Path]] = {
    "openvino": _openvino_pair,
    "hugging-face": _hf_folder,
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


def test_a_folder_typed_in_another_letter_case_is_the_one_on_disk(
    tmp_path: Path,
) -> None:
    project = write_model_project(tmp_path / "proj", [])
    model = _hf_folder(project / "demo")
    typed = project / "DEMO" / model.name
    if not typed.exists():
        pytest.skip("a case-sensitive file system")
    _registry(project)

    found = _files(generate_model_sbom(typed, id_registry=project / _REGISTRY))

    assert found.items() <= _project_ids(project).items()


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
