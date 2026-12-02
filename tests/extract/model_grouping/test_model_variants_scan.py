# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read serialisations of one model, on real files: a project scan and a
wheel scan give one entry per read file, as before, and record the same set
(primary and variants) on each, only with the evidence that groups an unread
file: a Hugging Face model ``config.json`` in their directory, and formats
met once there.

See also: test_model_variants.py (the rule) and
tests/assemble/test_ai_variants.py (the SBOM of every surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.model_variant import VariantFile, VariantSet
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from tests._wheel_models import write_model_wheel
from tests.extract.model_grouping._grouping_fixtures import (
    hf_folder,
    project_files,
    put_read,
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


def _sets(models: list[AiModelMetadata]) -> list[tuple[str, str, tuple[str, ...]]]:
    """Each entry's set as (its own name, the primary's, the variants'), by
    distribution path; ``-`` for an entry with none."""
    found: list[tuple[str, str, tuple[str, ...]]] = []
    for meta in models:
        name = Path(meta.format_info.file_path_relative or "").name
        record = meta.variant_set
        if record is None:
            found.append((name, "-", ()))
            continue
        variants = tuple(Path(v.distribution_path).name for v in record.variants)
        found.append((name, Path(record.primary.distribution_path).name, variants))
    return found


_PAIR = ((_F.ONNX, "model.onnx"),)


def test_a_project_and_its_wheel_record_one_set(tmp_path: Path) -> None:
    folder = _folder(tmp_path / "hf", (_F.ONNX, "model.onnx"), (_F.PYTORCH, "model.pt"))
    variants = ("model.onnx", "model.pt")
    expected = [
        ("model.onnx", "model.safetensors", variants),
        ("model.pt", "model.safetensors", variants),
        ("model.safetensors", "model.safetensors", variants),
    ]
    project = scan(folder)
    wheel = _wheel_scan(folder, tmp_path)
    assert _sets(project) == expected
    assert _sets(wheel) == expected  # the gated .pt is a stub, still an entry
    assert wheel[1].format_info.model_format == _F.PYTORCH
    for models, where in ((project, ""), (wheel, "demo/")):
        record = models[2].variant_set
        assert isinstance(record, VariantSet)
        assert record.primary == VariantFile(
            f"{where}model.safetensors", f"{where}model.safetensors", "safetensors"
        )
        assert [v.model_format for v in record.variants] == ["onnx", "pytorch"]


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
    ],
)
def test_no_set_without_the_evidence(
    tmp_path: Path, config: bool, reads: tuple[tuple[AiModelFormat, str], ...]
) -> None:
    folder = _folder(tmp_path / "hf", *reads, config=config)
    for models in (scan(folder), _wheel_scan(folder, tmp_path)):
        assert len(models) == 2  # each read file still its own entry
        assert all(meta.variant_set is None for meta in models)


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
    assert [meta.variant_set for meta in scan(folder)] == [None, None]


def test_the_set_is_per_folder(tmp_path: Path) -> None:
    root = tmp_path / "hf"
    _folder(root / "a", *_PAIR)
    put_read(_F.ONNX, root / "b", "model.onnx")
    files = [*project_files(root / "a", "a/"), *project_files(root / "b", "b/")]
    models = scan(root, files)
    assert [
        (Path(m.format_info.file_path_relative or "").parent.name, s[1])
        for m, s in zip(models, _sets(models), strict=True)
    ] == [("a", "model.safetensors"), ("a", "model.safetensors"), ("b", "-")]
