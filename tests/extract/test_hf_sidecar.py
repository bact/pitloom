# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Hugging Face config files beside a local model file
(:mod:`pitloom.extract._hf_sidecar`): what they fill, what they never
override, what a bad one says, which directory counts, and each surface's
SBOM. The Hub route and the local route agree on the same dicts.

See also: tests/fixtures/aimodels/hf-folder/ (the sidecars),
tests/extract/remote/test_huggingface_fields.py (the Hub route's mapping).
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.extract import _hf_sidecar
from pitloom.extract.ai_model.hf_config import CONFIG_FILES
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scanner import discover_ai_models
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.files import Cap
from tests._loom_child import run_loom
from tests._model_fixtures import fixture_path, make_hf_folder, write_model_project
from tests._spdx3_validate import assert_spdx3_valid
from tests._symlink import CAN_SYMLINK
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels" / "hf-folder"
_LOGGER = "pitloom.extract._hf_sidecar"
_NO_FIFO = sys.platform == "win32" or not hasattr(os, "mkfifo")
#: What the fixture's sidecars state, as the model's fields.
_HYPER = {
    "vocab_size": 50257,
    "torch_dtype": "float32",
    "generation.temperature": 0.8,
    "generation.top_p": 0.95,
    "generation.max_new_tokens": 32,
}
#: The tokenizer facts of ``tokenizer_config.json`` (not ``extra_data``).
_TOKENIZER = [("class", "GPT2Tokenizer"), ("model_max_length", 1024)]


def _read(folder: Path, name: str = "model.safetensors") -> AiModelMetadata:
    return read_model_file(folder / name, shown=f"hf/{name}")


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)]


def _sidecar_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == _LOGGER]


def _facts(meta: AiModelMetadata) -> list[tuple[str, str | int]]:
    return [] if meta.tokenizer is None else meta.tokenizer.facts()


def _no_sidecar_fields(meta: AiModelMetadata) -> None:
    assert meta.format_info.model_format == AiModelFormat.SAFETENSORS
    assert meta.parameter_count  # the model file itself was still read
    assert (meta.type_of_model, meta.architecture) == (None, None)
    assert meta.hyperparameters == {}
    assert meta.extra_data == {}


def test_a_folder_fills_the_fields_as_declared(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        meta = _read(make_hf_folder(tmp_path / "hf"))
    assert _sidecar_records(caplog) == []
    assert (meta.type_of_model, meta.architecture) == ("gpt2", "GPT2LMHeadModel")
    assert meta.hyperparameters == _HYPER
    assert meta.extra_data == {}
    assert meta.tokenizer is not None
    assert [f for f in meta.tokenizer.facts() if f in _TOKENIZER] == _TOKENIZER
    folder = "Source: Hugging Face model folder"
    assert meta.provenance["type_of_model"] == (
        f"{folder} | File: config.json | Field: model_type | Evidence: declared"
    )
    assert meta.provenance["hyperparameters.vocab_size"] == (
        f"{folder} | File: config.json | Field: vocab_size | Evidence: declared"
    )
    assert meta.provenance["hyperparameters.generation.top_p"] == (
        f"{folder} | File: generation_config.json | Field: top_p | Evidence: declared"
    )


def _hub_and_local(
    tmp_path: Path, files: dict[str, Any]
) -> tuple[AiModelMetadata, AiModelMetadata]:
    """The Hub route (its downloads mocked) and the local route, each given
    the config dicts *files* (by file name)."""
    pytest.importorskip("huggingface_hub")
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.remote import read_huggingface

    # pylint: disable-next=import-outside-toplevel
    from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

    folder = make_hf_folder(tmp_path / "hf")
    (folder / "tokenizer.json").unlink()  # the Hub route fetches none
    for name in CONFIG_FILES:
        (folder / name).unlink()
        if name in files:
            (folder / name).write_bytes(json.dumps(files[name]).encode())
    with _patch_hf_calls(
        config=files.get("config.json"),
        generation_config=files.get("generation_config.json"),
        tokenizer_config=files.get("tokenizer_config.json"),
    ):
        hub = read_huggingface("owner/model")
    return hub, _read(folder)


_ODD = {
    "config.json": {
        "model_type": 5,
        "architectures": ["", "B"],
        "vocab_size": [1, 2],
        "hidden_size": True,
        "head_dim": None,
        "torch_dtype": "",
    },
    "generation_config.json": {"temperature": {"a": 1}, "top_k": 0},
    "tokenizer_config.json": {"tokenizer_class": "", "model_max_length": 1e30},
}


@pytest.mark.parametrize(
    "files",
    [
        {name: json.loads((_FIXTURE / name).read_bytes()) for name in CONFIG_FILES},
        _ODD,
        {"config.json": {"architectures": [], "model_type": "t5"}},
        {
            "config.json": {"model_type": "t5"},
            "tokenizer_config.json": {"model_max_length": 512.9},
        },
    ],
    ids=["fixture", "odd-types", "config-only", "fractional-length"],
)
def test_the_hub_and_a_local_folder_map_the_same_dicts_alike(
    tmp_path: Path, files: dict[str, Any]
) -> None:
    """Drift guard: one mapping, so the same dicts give the same fields."""
    hub, local = _hub_and_local(tmp_path, files)
    assert local.type_of_model == hub.type_of_model
    assert local.architecture == hub.architecture
    assert local.hyperparameters == hub.hyperparameters
    assert _facts(local) == _facts(hub)
    assert local.type_of_model or local.hyperparameters  # compares real values


def test_odd_types_are_left_out_silently(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A wrong type is ignored (DEBUG only): the file parsed, so it is no
    read failure; a boolean and an empty string are scalars as stated."""
    hub, local = _hub_and_local(tmp_path, _ODD)
    assert local.hyperparameters == {
        "hidden_size": True,
        "torch_dtype": "",
        "generation.top_k": 0,
    }
    assert (local.type_of_model, local.architecture, local.extra_data) == (
        None,
        None,
        {},
    )
    assert hub.type_of_model is None
    assert [r for r in _sidecar_records(caplog) if r.levelno > logging.DEBUG] == []


def test_a_gguf_takes_nothing_from_the_folder(tmp_path: Path) -> None:
    """GGUF describes itself; the folder's config and tokenizer files
    describe the checkpoint it was converted from, so none of them is
    read for it (no type, no torch_dtype, no tokenizer fact or file)."""
    folder = make_hf_folder(tmp_path / "hf")
    shutil.copyfile(fixture_path(AiModelFormat.GGUF), folder / "m.gguf")
    meta = _read(folder, "m.gguf")
    assert (meta.architecture, meta.type_of_model) == ("bert", None)  # its own
    assert not set(_HYPER) & set(meta.hyperparameters)
    assert meta.tokenizer is None or (
        meta.tokenizer.tokenizer_class,
        meta.tokenizer.files,
    ) == (None, ())
    assert not [v for v in meta.provenance.values() if "model folder" in v]
    assert _read(folder).type_of_model == "gpt2"  # not vacuous: the folder fills


def test_a_stated_value_even_empty_is_kept(tmp_path: Path) -> None:
    """Absent (``None``, a missing key) is filled; empty-but-present stays,
    with the reader's provenance."""
    folder = make_hf_folder(tmp_path / "hf")
    meta = AiModelMetadata(
        architecture="",
        hyperparameters={"vocab_size": 0},
        extra_data={"hf.tokenizer_class": ""},
        provenance={"architecture": "Source: m | Field: a"},
    )
    _hf_sidecar.fill_from_sidecars(meta, folder / "model.safetensors", "m")
    assert meta.architecture == ""
    assert meta.provenance["architecture"] == "Source: m | Field: a"
    assert meta.hyperparameters["vocab_size"] == 0
    assert meta.hyperparameters["torch_dtype"] == "float32"  # absent: filled
    assert meta.extra_data == {"hf.tokenizer_class": ""}  # as the model stated it
    assert meta.tokenizer is not None
    assert meta.tokenizer.model_max_length == 1024
    assert meta.type_of_model == "gpt2"


def test_no_sidecar_sets_nothing_and_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    for name in CONFIG_FILES:
        (folder / name).unlink()
    if CAN_SYMLINK:  # a dangling link is no file: absent
        (folder / "config.json").symlink_to("gone.json")
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        meta = _read(folder)
    _no_sidecar_fields(meta)
    assert _sidecar_records(caplog) == []


def _write_bad(folder: Path, kind: str) -> None:
    path = folder / "config.json"
    path.unlink()
    if kind == "directory":
        path.mkdir()
    elif kind == "fifo":
        os.mkfifo(path)
    else:
        path.write_bytes(
            {
                "not-json": b'{"model_type": ',
                "not-object": b'["gpt2"]',
                "not-utf8": b'{"model_type": "\xff"}',
                "empty": b"",
                "oversize": b'{"model_type": "gpt2"}',
            }[kind]
        )


@pytest.mark.parametrize(
    ("kind", "code", "words"),
    [
        ("not-json", "json-malformed", "not valid JSON for the model config"),
        ("not-object", "json-malformed", "not a JSON object for the model config"),
        ("not-utf8", "json-malformed", "not valid JSON for the model config"),
        ("empty", "json-malformed", "not valid JSON for the model config"),
        ("oversize", "over-cap", "larger than the 8-byte x cap; not read"),
        ("directory", "file-unreadable", "could not read for the model config"),
        pytest.param(
            "fifo",
            "file-unreadable",
            "could not read for the model config",
            marks=pytest.mark.skipif(_NO_FIFO, reason="needs os.mkfifo"),
        ),
    ],
)
def test_a_bad_config_warns_once_and_the_models_are_still_read(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
    code: str,
    words: str,
) -> None:
    """Two model files beside one bad ``config.json``: one coded warning
    naming it; the other sidecars still fill their fields."""
    folder = make_hf_folder(tmp_path / "hf")
    if kind == "oversize":  # only config.json is over the 8-byte cap
        for name in (
            "generation_config.json",
            "tokenizer_config.json",
            "tokenizer.json",
        ):
            (folder / name).write_bytes(b"{}")
        monkeypatch.setattr(_hf_sidecar, "MODEL_CONFIG_CAP", Cap(8, "byte", "x"))
    shutil.copyfile(folder / "model.safetensors", folder / "other.safetensors")
    _write_bad(folder, kind)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        models = [_read(folder), _read(folder, "other.safetensors")]
    assert _codes(caplog) == [code]
    [record] = _sidecar_records(caplog)
    assert record.getMessage().startswith("FILE=hf/config.json: ")
    assert words in record.getMessage()
    for meta in models:
        assert meta.parameter_count
        assert (meta.type_of_model, meta.architecture) == (None, None)
        assert "vocab_size" not in meta.hyperparameters
        assert meta.hyperparameters == {
            k: v
            for k, v in _HYPER.items()
            if k.startswith("generation.") and kind != "oversize"
        }


def test_a_bom_is_allowed(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    raw = (folder / "config.json").read_bytes()
    (folder / "config.json").write_bytes(b"\xef\xbb\xbf" + raw)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        meta = _read(folder)
    assert meta.type_of_model == "gpt2"
    assert _codes(caplog) == []


def test_only_the_model_files_own_directory_counts(tmp_path: Path) -> None:
    """A config in the parent or in a subdirectory describes another model."""
    parent = make_hf_folder(tmp_path / "hf")
    child = parent / "onnx"
    child.mkdir()
    shutil.copyfile(parent / "model.safetensors", child / "model.safetensors")
    (parent / "model.safetensors").unlink()
    make_hf_folder(child / "sub")
    _no_sidecar_fields(read_model_file(child / "model.safetensors"))


def test_a_scan_reads_each_sidecar_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Three model files of one folder in one scan: each sidecar is opened
    (read, parsed and hashed) once, and the folder listed once; a second
    scan reads them again (nothing outlives a scan). Each model gets the
    fields."""
    folder = make_hf_folder(tmp_path / "hf")
    names = ["model.safetensors", "model-2.safetensors", "model-3.safetensors"]
    for name in names[1:]:
        shutil.copyfile(folder / "model.safetensors", folder / name)
    opened: list[str] = []
    listed: list[Path] = []
    # pylint: disable-next=protected-access
    real_open, real_listing = _hf_sidecar.open_regular, _hf_sidecar._listing

    def spy_open(path: Path) -> Any:
        opened.append(path.name)
        return real_open(path)

    def spy_listing(where: Path) -> frozenset[str]:
        listed.append(where)
        return real_listing(where)

    monkeypatch.setattr(_hf_sidecar, "open_regular", spy_open)
    monkeypatch.setattr(_hf_sidecar, "_listing", spy_listing)
    for scan in (1, 2):
        models = discover_ai_models(local_model_candidate(folder / n) for n in names)
        assert [m.type_of_model for m in models] == ["gpt2"] * 3
        assert all(m.tokenizer and len(m.tokenizer.files) == 2 for m in models)
        sidecars = sorted({*CONFIG_FILES, "tokenizer.json"})
        assert sorted(opened) == sorted(sidecars * scan)
        assert len(listed) == scan


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs symbolic links")
def test_a_link_is_followed_but_not_out_of_a_clone(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A Hugging Face cache links ``snapshots/`` into ``blobs/``: followed.
    In a Git URL's clone a link out of it is not read, and said."""
    folder = make_hf_folder(tmp_path / "clone" / "hf")
    shutil.move(folder / "config.json", tmp_path / "blob.json")
    (folder / "config.json").symlink_to(tmp_path / "blob.json")
    assert _read(folder).type_of_model == "gpt2"
    with reading_remote_clone(str(tmp_path / "clone")):
        with caplog.at_level(logging.WARNING, logger="pitloom"):
            meta = _read(folder)
    assert meta.type_of_model is None
    assert _codes(caplog) == ["file-unreadable/outside-repository"]


def test_no_absolute_path_reaches_the_provenance(tmp_path: Path) -> None:
    """The ``File:`` is the config's own name, whatever the model is
    named by, so the SBOM does not depend on where the folder is."""
    folder = make_hf_folder(tmp_path / "hf")
    meta = read_model_file(folder / "model.safetensors")  # named absolute
    shown = _read(folder)  # named relative
    assert meta.provenance == shown.provenance
    assert "File: config.json" in meta.provenance["type_of_model"]  # not vacuous
    assert not [v for v in meta.provenance.values() if str(tmp_path) in v]


def _ai_package(sbom: dict[str, Any]) -> dict[str, Any]:
    packages: list[dict[str, Any]] = [
        e for e in sbom["@graph"] if e.get("type") == "ai_AIPackage"
    ]
    [package] = packages
    return package


def _surface_sbom(surface: str, tmp_path: Path) -> Path:
    """The SBOM *surface* writes for a model beside the fixture's sidecars."""
    out = tmp_path / "out.spdx3.json"
    if surface in ("cli-model", "library-model"):
        model = make_hf_folder(tmp_path / "hf") / "model.safetensors"
        if surface == "cli-model":
            done = run_loom(["model", str(model), "-o", str(out)], tmp_path)
            assert done.returncode == 0, done.stderr
        else:
            generate_model_sbom(model, output_path=out)
        return out
    project = write_model_project(tmp_path / "proj", [])
    make_hf_folder(project / "demo")
    if surface == "library-project":
        generate_project_sbom(project, output_path=out, offline=True)
        return out
    build_data: dict[str, Any] = {}
    hook = make_hook(str(project), {})
    hook.initialize("standard", build_data)
    staged = staged_sbom(build_data)
    assert staged is not None
    shutil.copyfile(staged, out)
    hook.finalize("standard", build_data, "")
    return out


@pytest.mark.parametrize(
    "surface", ["cli-model", "library-model", "library-project", "hook"]
)
def test_every_surface_writes_the_sidecar_fields(tmp_path: Path, surface: str) -> None:
    out = _surface_sbom(surface, tmp_path)
    text = out.read_text(encoding="utf-8")
    package = _ai_package(json.loads(text))
    assert package["ai_typeOfModel"] == ["gpt2", "GPT2LMHeadModel"]
    entries = {e["key"]: e["value"] for e in package["ai_hyperparameter"]}
    assert (entries["vocab_size"], entries["generation.top_p"]) == ("50257", "0.95")
    assert "File: config.json | Field: model_type | Evidence: declared" in text
    assert str(tmp_path) not in text
    assert_spdx3_valid(out)
