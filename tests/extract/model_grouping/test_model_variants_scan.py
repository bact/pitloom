# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read serialisations of one model, on real files: a project scan and a
wheel scan give one entry per read file, as before, and record the same
primary on each variant, only with the evidence that groups an unread file:
a Hugging Face model ``config.json`` in their directory, formats met once
there, and names alike.

See also: test_model_variants.py (the rule) and
tests/assemble/test_ai_variants.py (the SBOM of every surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.extract._model_variants import VARIANT_FIELD
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from tests._wheel_models import write_model_wheel
from tests.extract.model_grouping._grouping_fixtures import (
    hf_folder,
    project_files,
    put_read,
    put_unread,
    scan,
)

pytestmark = pytest.mark.platform

_F = AiModelFormat


def _folder(dest: Path, *reads: tuple[AiModelFormat, str], config: bool = True) -> Path:
    """A Hugging Face folder in *dest* with ``model.safetensors`` and each
    read format of *reads* under its name."""
    folder = hf_folder(dest, config=config)
    for fmt, name in reads:
        put_read(fmt, folder, name)
    return folder


def _wheel_scan(folder: Path, tmp_path: Path) -> list[AiModelMetadata]:
    members = {f"demo/{p.name}": p.read_bytes() for p in sorted(folder.iterdir())}
    return scan_wheel_for_ai_models(
        write_model_wheel(tmp_path / "dist", members),
        scan_usage=False,
        usage_hint=lambda: False,
        max_bytes=10**9,
    )


def _primaries(models: list[AiModelMetadata]) -> list[tuple[str, str]]:
    """Each entry as (its distribution path, its primary's; ``-`` for
    none), the claim present exactly where a primary is."""
    found = []
    for meta in models:
        primary = meta.variant_of
        assert (VARIANT_FIELD in meta.provenance) is (primary is not None)
        own = meta.format_info.file_path_relative or ""
        found.append((own, "-" if primary is None else primary[0]))
    return found


_PAIR = ((_F.ONNX, "model.onnx"),)


def test_a_project_and_its_wheel_record_one_set(tmp_path: Path) -> None:
    folder = _folder(tmp_path / "hf", (_F.ONNX, "model.onnx"), (_F.PYTORCH, "model.pt"))
    project = scan(folder)
    wheel = _wheel_scan(folder, tmp_path)
    for models, where in ((project, ""), (wheel, "demo/")):
        primary = f"{where}model.safetensors"
        assert _primaries(models) == [
            (f"{where}model.onnx", primary),
            (f"{where}model.pt", primary),  # a wheel's gated .pt: a stub entry
            (primary, "-"),
        ]
    assert wheel[1].format_info.model_format == _F.PYTORCH


def test_reordered_project_files_record_the_same(tmp_path: Path) -> None:
    folder = _folder(tmp_path / "hf", *_PAIR, (_F.PYTORCH, "model.pt"))
    files = project_files(folder)
    assert _primaries(scan(folder, files)) == _primaries(scan(folder, files[::-1]))


@pytest.mark.parametrize(
    ("config", "reads"),
    [
        pytest.param(False, _PAIR, id="no-config-formats-differ"),
        pytest.param(
            True,
            ((_F.SAFETENSORS, "other.safetensors"),),
            id="model-config-same-format",
        ),
        pytest.param(
            True, ((_F.PYTORCH, "optimizer.pt"),), id="trainer-state-beside-model"
        ),
        pytest.param(True, ((_F.GGUF, "model.gguf"),), id="gguf-beside-model"),
    ],
)
def test_no_set_without_the_evidence(
    tmp_path: Path, config: bool, reads: tuple[tuple[AiModelFormat, str], ...]
) -> None:
    folder = _folder(tmp_path / "hf", *reads, config=config)
    for models in (scan(folder), _wheel_scan(folder, tmp_path)):
        assert len(models) == 2  # each read file still its own entry
        assert all(primary == "-" for _, primary in _primaries(models))


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(b'{"name": "app", "threshold": 0.5}', id="app-config"),
        pytest.param(b'{"model_type": ', id="does-not-parse"),
        pytest.param(b'["model_type"]', id="not-an-object"),
    ],
)
def test_a_config_that_is_no_model_config_is_no_evidence(
    tmp_path: Path, text: bytes
) -> None:
    folder = _folder(tmp_path / "hf", *_PAIR)
    (folder / "config.json").write_bytes(text)
    assert [meta.variant_of for meta in scan(folder)] == [None, None]


def test_the_set_is_per_folder_and_nested_folders_are_apart(tmp_path: Path) -> None:
    root = tmp_path / "hf"
    files = project_files(_folder(root / "a", *_PAIR), "a/")  # before inner/
    files += project_files(_folder(root / "a" / "inner", *_PAIR), "a/inner/")
    put_read(_F.ONNX, root / "b", "model.onnx")
    files += project_files(root / "b", "b/")
    assert _primaries(scan(root, files)) == [
        ("a/inner/model.onnx", "a/inner/model.safetensors"),
        ("a/inner/model.safetensors", "-"),
        ("a/model.onnx", "a/model.safetensors"),
        ("a/model.safetensors", "-"),
        ("b/model.onnx", "-"),
    ]


def test_an_unread_file_is_grouped_and_a_read_one_is_a_variant(
    tmp_path: Path,
) -> None:
    folder = _folder(tmp_path / "hf", *_PAIR)
    put_unread(_F.FLAX, folder)
    models = scan(folder)
    assert _primaries(models) == [
        ("model.onnx", "model.safetensors"),
        ("model.safetensors", "-"),
    ]

    def serialisations(meta: AiModelMetadata) -> list[str]:
        return [f.name for f in meta.member_files if f.name != "config.json"]

    assert serialisations(models[1]) == ["flax_model.msgpack"]
    assert not serialisations(models[0])
