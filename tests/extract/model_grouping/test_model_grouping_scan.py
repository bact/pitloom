# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model in several serialisations, on real files: a project scan, a
model file named on its own, a folder target and the ID registry's walk give
one entry per model, its unread serialisations recorded on it (format, how
recognised, why grouped, measured digests and size), one ``INFO:`` per model
and no ``reader-missing`` line for those files.

See also: test_model_grouping.py (the rule) and
test_model_grouping_surfaces.py (the SBOM of every surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import logging
import random
from dataclasses import replace
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.lfs_pointer import LfsPointer
from pitloom.core.model_companion import (
    GROUPED_BY,
    SERIALISATION_ROLE,
    CompanionFile,
    Serialisation,
)
from pitloom.extract import _model_directory_walk, _model_named
from pitloom.extract._hf_sidecar import open_regular
from pitloom.extract.model_target import (
    model_files_in,
    read_model_file,
    resolve_sbom_target,
)
from pitloom.extract.scanner import discover_ai_models
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.id_registry import AI_PACKAGE_TYPE, FILE_TYPE
from pitloom.messages import code_of
from tests.extract.model_grouping._grouping_fixtures import (
    CODE,
    codes,
    hf_folder,
    project_files,
    put_read,
    put_unread,
    scan,
)
from tests.registry_helpers import make_registry

pytestmark = pytest.mark.platform

_F = AiModelFormat


def _companions(meta: AiModelMetadata) -> list[tuple[str, str, str | None]]:
    return [
        (
            f.name,
            f.role,
            None if f.serialisation is None else f.serialisation.model_format,
        )
        for f in meta.companion_files
    ]


def _one(models: list[AiModelMetadata]) -> AiModelMetadata:
    assert len(models) == 1, [m.format_info.file_name for m in models]
    return models[0]


def _info(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == CODE
    ]


def test_an_unread_file_beside_a_read_model_is_a_file_of_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = hf_folder(tmp_path / "hf", _F.FLAX)
    with caplog.at_level(logging.INFO):
        meta = _one(scan(folder))
    assert meta.format_info.file_name == "model.safetensors"
    assert meta.type_of_model is not None  # its facts: the read file's sidecars
    data = (folder / "flax_model.msgpack").read_bytes()
    assert meta.companion_files == [
        CompanionFile(
            "flax_model.msgpack",
            SERIALISATION_ROLE,
            hashlib.sha256(data).hexdigest(),
            hashlib.sha512(data).hexdigest(),
            len(data),
            Serialisation("flax", "declared", "file name and first byte"),
        )
    ]
    serialisation = meta.companion_files[0].serialisation
    assert serialisation is not None and serialisation.grouped_by == GROUPED_BY
    assert "reader-missing" not in codes(caplog.records)
    assert _info(caplog) == [
        "FILE=model.safetensors: 1 other serialisation(s) of this model beside it, "
        "not read (flax); listed as files of its package"
    ]


def test_several_unread_files_each_say_their_format_and_how_it_was_known(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # three unread formats (TensorFlow Lite, read since choice U4, was one)
    folder = hf_folder(tmp_path / "hf", _F.FLAX, _F.OPENVINO, _F.RUST_OT)
    with caplog.at_level(logging.INFO):
        meta = read_model_file(folder / "model.safetensors")
    found = {f.name: f for f in meta.companion_files}
    assert [f.name for f in meta.companion_files] == sorted(found)
    assert {
        n: (f.serialisation and f.serialisation.evidence) for n, f in found.items()
    } == {
        "flax_model.msgpack": "declared",
        "openvino_model.bin": "measured_read",
        "openvino_model.xml": "measured_read",
        "rust_model.ot": "declared",
    }
    weights = found["openvino_model.bin"]
    assert weights.serialisation is not None
    assert weights.serialisation.part_of == "openvino_model.xml"
    for name, file in found.items():
        data = (folder / name).read_bytes()
        assert (file.sha256, file.size) == (hashlib.sha256(data).hexdigest(), len(data))
    assert codes(caplog.records).count(CODE) == 1
    assert "reader-missing" not in codes(caplog.records)
    assert "3 other serialisation(s)" in _info(caplog)[0]


def test_a_project_hashes_a_listed_file_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = hf_folder(tmp_path / "hf", _F.OPENVINO)
    opened: list[str] = []
    original = open_regular

    def spy(path: Path) -> object:
        opened.append(path.name)
        return original(path)

    monkeypatch.setattr(_model_directory_walk, "open_regular", spy)
    meta = _one(scan(folder))
    assert not opened  # the project's own digests, both of them
    data = (folder / "openvino_model.bin").read_bytes()
    [weights] = [f for f in meta.companion_files if f.name == "openvino_model.bin"]
    assert weights.sha512 == hashlib.sha512(data).hexdigest()
    read_model_file(folder / "model.safetensors")  # a file named: no list
    assert sorted(opened) == ["openvino_model.bin", "openvino_model.xml"]


@pytest.mark.parametrize("pointer", [False, True], ids=["one-digest", "lfs-pointer"])
def test_a_project_digest_that_is_not_the_contents_is_not_reused(
    tmp_path: Path, pointer: bool
) -> None:
    folder = hf_folder(tmp_path / "hf", _F.FLAX)
    files = project_files(folder)
    stated = "a" * 64
    files = [
        replace(
            f,
            digest_sha256=stated,
            digest_sha512="b" * 128 if pointer else None,
            lfs_pointer=LfsPointer(stated, 9) if pointer else None,
        )
        if f.distribution_path == "flax_model.msgpack"
        else f
        for f in files
    ]
    [listed] = _one(scan(folder, files)).companion_files
    data = (folder / "flax_model.msgpack").read_bytes()
    assert listed.sha256 == hashlib.sha256(data).hexdigest() != stated


def test_two_read_files_stay_two_models_and_only_the_primary_lists_the_unread(
    tmp_path: Path,
) -> None:
    folder = hf_folder(tmp_path / "hf")
    put_read(_F.ONNX, folder, "a-model.onnx")  # first by path, second by format
    alone = {str(m.format_info.file_name): m for m in scan(folder)}
    put_unread(_F.FLAX, folder)
    grouped = {str(m.format_info.file_name): m for m in scan(folder)}
    assert sorted(grouped) == ["a-model.onnx", "model.safetensors"]
    assert _companions(grouped["model.safetensors"]) == [
        ("flax_model.msgpack", SERIALISATION_ROLE, "flax")
    ]
    assert grouped["a-model.onnx"] == alone["a-model.onnx"]  # unchanged


def test_unread_files_alone_with_a_config_are_one_model_under_the_first_by_format(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # unread formats only (U4: TensorFlow Lite no longer one)
    folder = hf_folder(tmp_path / "hf", _F.OPENVINO, _F.RUST_OT, _F.FLAX, weights=False)
    with caplog.at_level(logging.INFO):
        meta = _one(scan(folder))
    assert meta.format_info.model_format is _F.FLAX
    assert meta.type_of_model is not None  # the folder's config, as in step 1
    assert [n for n, _, _ in _companions(meta)] == [
        "openvino_model.bin",
        "openvino_model.xml",
        "rust_model.ot",
    ]
    assert codes(caplog.records).count("reader-missing") == 1  # the model's own
    assert codes(caplog.records).count(CODE) == 1


@pytest.mark.parametrize(
    ("config", "unread"),
    [
        # unread formats (U4: TensorFlow Lite no longer one)
        (False, (_F.OPENVINO, _F.RUST_OT, _F.FLAX)),
        (True, (_F.OPENVINO,)),
    ],
    ids=["no-config", "lone-unread"],
)
def test_without_a_config_or_with_one_unread_file_nothing_is_grouped(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    config: bool,
    unread: tuple[AiModelFormat, ...],
) -> None:
    folder = hf_folder(tmp_path / "hf", *unread, weights=False, config=config)
    with caplog.at_level(logging.INFO):
        models = scan(folder)
    assert sorted(m.format_info.model_format for m in models) == sorted(unread)
    # nothing grouped: no serialisation listed (an OpenVINO IR's own .bin is
    # its weights file, not another serialisation)
    assert all(f.role != SERIALISATION_ROLE for m in models for f in m.companion_files)
    assert codes(caplog.records).count("reader-missing") == len(unread)
    assert CODE not in codes(caplog.records)


@pytest.mark.parametrize(
    "config",
    [
        b"{}",
        b'{"theme": "dark", "apiUrl": "x"}',
        b'{"model_type": 7}',
        b'{"architectures": "BertModel"}',
        b"[1, 2]",
        b'{"model_type": "bert"',
        b"\xff\xfe",
    ],
    ids=["empty", "app", "type-not-text", "arch-not-list", "array", "cut", "bytes"],
)
def test_a_read_model_and_an_unread_file_without_a_model_config_are_two_models(
    tmp_path: Path, config: bytes
) -> None:
    """Only a Hugging Face model config groups (ruling 2026-11-29 after
    review): a JSON object with a string ``model_type`` or a list
    ``architectures``; an app's ``config.json``, or one that does not
    parse, is no evidence."""
    folder = hf_folder(tmp_path / "hf", _F.FLAX, config=False)
    assert len(scan(folder)) == 2
    (folder / "config.json").write_bytes(config)
    assert len(scan(folder)) == 2
    for found in (b'{"model_type": "bert"}', b'{"architectures": []}'):
        (folder / "config.json").write_bytes(found)  # the one thing that groups
        assert len(scan(folder)) == 1


def test_files_in_different_directories_are_never_grouped(tmp_path: Path) -> None:
    hf_folder(tmp_path / "a", _F.FLAX)
    hf_folder(tmp_path / "b", _F.FLAX, weights=False)  # the same name, alone
    hf_folder(tmp_path / "a" / "sub", _F.RUST_OT, weights=False)  # unread (U4)
    rels = (
        "a/flax_model.msgpack",
        "a/model.safetensors",
        "a/sub/rust_model.ot",
        "b/flax_model.msgpack",
    )
    # a file named on its own has its name as its distribution path: two
    # files share one, told apart by their stable paths
    candidates = [local_model_candidate(tmp_path / rel, shown=rel) for rel in rels]
    models = {
        str(m.format_info.physical_path): m for m in discover_ai_models(candidates)
    }
    assert sorted(models) == sorted(rels[1:])
    assert _companions(models["a/model.safetensors"]) == [
        ("flax_model.msgpack", SERIALISATION_ROLE, "flax")
    ]
    assert not models["b/flax_model.msgpack"].companion_files


def test_a_gguf_beside_an_unread_file_does_not_take_it(tmp_path: Path) -> None:
    folder = hf_folder(tmp_path / "hf", _F.FLAX, weights=False)
    put_read(_F.GGUF, folder)
    assert sorted(str(m.format_info.model_format) for m in scan(folder)) == [
        "flax",
        "gguf",
    ]


def test_an_unread_file_named_on_its_own_is_its_own_model_as_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # an unread format (U4: TensorFlow Lite no longer one)
    folder = hf_folder(tmp_path / "hf", _F.RUST_OT, _F.FLAX)
    shown = "hf/rust_model.ot"
    with caplog.at_level(logging.INFO):
        meta = read_model_file(folder / "rust_model.ot", shown=shown)
    assert meta.format_info.model_format is _F.RUST_OT
    assert not meta.companion_files
    assert codes(caplog.records)[-2:] == ["reader-missing", CODE]
    assert _info(caplog) == [
        "FILE=hf/rust_model.ot: another serialisation of this model, "
        "hf/model.safetensors, is its directory's model; listed as its own model, "
        "as named"
    ]


def test_a_read_file_that_is_not_the_primary_named_on_its_own_lists_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = hf_folder(tmp_path / "hf", _F.FLAX)
    onnx = put_read(_F.ONNX, folder, "a-model.onnx")
    with caplog.at_level(logging.INFO):
        meta = read_model_file(onnx)
    assert not meta.companion_files
    assert CODE not in codes(caplog.records)


def test_a_named_file_beside_too_many_files_is_not_grouped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Over the cap nothing is grouped: a model file Pitloom reads is then
    listed exactly as before the tier, with no new line (ruling 2026-11-29
    after review); a file of a format it does not read says the cap once,
    naming the folder as the user named it."""
    folder = hf_folder(tmp_path / "hf", _F.FLAX, _F.RUST_OT)  # unread (U4)
    monkeypatch.setattr(_model_named, "MAX_SIBLINGS", 1)
    with caplog.at_level(logging.INFO):
        meta = read_model_file(
            folder / "model.safetensors", shown="hf/model.safetensors"
        )
    assert not meta.companion_files
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    monkeypatch.setattr(_model_named, "MAX_SIBLINGS", 0)
    caplog.clear()
    with caplog.at_level(logging.INFO):
        for _ in range(2):
            read_model_file(folder / "rust_model.ot", shown="hf/rust_model.ot")
    [over] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert codes([over]) == ["over-cap"] and "DIR=hf:" in over.getMessage()
    monkeypatch.setattr(_model_named, "MAX_SIBLINGS", 2)  # at the cap: grouped
    assert len(read_model_file(folder / "model.safetensors").companion_files) == 2


def test_the_primary_named_on_its_own_lists_what_a_scan_lists(tmp_path: Path) -> None:
    folder = hf_folder(tmp_path / "hf", _F.OPENVINO, _F.FLAX)
    scanned = _one(scan(folder))
    named = read_model_file(folder / "model.safetensors")
    assert named.companion_files == scanned.companion_files


def test_a_folder_holding_one_model_in_several_serialisations_is_one_target(
    tmp_path: Path,
) -> None:
    folder = hf_folder(tmp_path / "hf", _F.FLAX, _F.RUST_OT)  # unread (U4)
    assert [m.path.name for m in model_files_in(folder)] == ["model.safetensors"]
    target = resolve_sbom_target(folder, subject="hf")
    assert target.model is not None and target.model.path.name == "model.safetensors"
    (folder / "model.safetensors").unlink()
    assert [m.path.name for m in model_files_in(folder)] == ["flax_model.msgpack"]


def test_a_folder_with_two_read_files_is_refused_as_before(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = hf_folder(tmp_path / "hf")
    put_read(_F.ONNX, folder, "a-model.onnx")
    said: list[list[str]] = []
    for unread in ((), (_F.FLAX, _F.RUST_OT)):  # unread (U4: not TF Lite)
        for fmt in unread:
            put_unread(fmt, folder)
        caplog.clear()
        with caplog.at_level(logging.INFO), pytest.raises(ValueError) as caught:
            resolve_sbom_target(folder, subject="hf")
        assert code_of(caught.value) == "model-ambiguous"
        assert "2" in str(caught.value)
        said.append([r.getMessage() for r in caplog.records])
    assert said[0] == said[1]
    assert said[0] == [
        "FILE=a-model.onnx: one of several AI model files",
        "FILE=model.safetensors: one of several AI model files",
    ]


def test_the_entries_do_not_depend_on_the_order_of_the_files(tmp_path: Path) -> None:
    # unread formats (U4: TensorFlow Lite no longer one)
    folder = hf_folder(tmp_path / "hf", _F.FLAX, _F.RUST_OT, _F.OPENVINO)
    put_read(_F.ONNX, folder, "a-model.onnx")
    names = sorted(p.name for p in folder.iterdir())
    seen = []
    for seed in range(4):
        order = names[:]
        random.Random(seed).shuffle(order)
        models = discover_ai_models(local_model_candidate(folder / n) for n in order)
        seen.append([(m.format_info.file_name, _companions(m)) for m in models])
    assert len(set(map(repr, seen))) == 1
    assert seen[0][1][0] == "model.safetensors" and len(seen[0][1][1]) == 4


def test_the_registry_walk_gives_a_listed_file_no_model_entry(tmp_path: Path) -> None:
    folder = hf_folder(tmp_path / "hf", _F.FLAX)
    registry = make_registry(project_root=tmp_path)
    registry.generate([folder], tmp_path)
    assert registry.get(AI_PACKAGE_TYPE, "hf/model.safetensors") is not None
    assert registry.get(AI_PACKAGE_TYPE, "hf/flax_model.msgpack") is None
    assert registry.get(FILE_TYPE, "hf/flax_model.msgpack") is not None
    (folder / "config.json").unlink()  # not one model: its own entry
    registry = make_registry(project_root=tmp_path)
    registry.generate([folder], tmp_path)
    assert registry.get(AI_PACKAGE_TYPE, "hf/flax_model.msgpack") is not None
