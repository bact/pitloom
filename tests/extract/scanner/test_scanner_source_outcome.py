# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which format-only entries record a source outcome: a gated format
(``reader-not-run``) and a file over the cap the run record's setting
``model_extract_size`` sets (``over-model-extract-size``); a cap of a
reader's own, the scan budget and a failed read record none (left to the
model readers' step).

See also: tests/assemble/test_model_source_outcome.py (the SBOM),
tests/extract/scanner/test_scanner_wheel_gate_formats.py (the gate).
"""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import SourceOutcome, SourceRef
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.extract import scanner
from pitloom.extract._model_named import read_model_file
from pitloom.extract.ai_model import read_ai_model
from pitloom.extract.ai_model.limits import ModelOverCap, ScanBudgetExceeded
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.messages.files import Cap
from tests._wheel_models import safetensors_bytes, write_model_wheel

pytestmark = pytest.mark.platform  # wheels and model files on disk

_GGUF = Path(__file__).parents[2] / "fixtures" / "aimodels" / "gguf"


def _refused(label: str, reason: str) -> list[SourceOutcome]:
    source = SourceRef(label=label, kind="artifact-content")
    return [SourceOutcome(source=source, outcome="refused", reason=reason)]


def _scan(wheel: Path, *, trust: bool, max_bytes: int = 1 << 20) -> AiModelMetadata:
    models = scan_wheel_for_ai_models(
        wheel,
        scan_usage=False,
        usage_hint=lambda: False,
        max_bytes=max_bytes,
        trust=trust,
    )
    assert len(models) == 1
    return models[0]


def _gguf_wheel(folder: Path) -> Path:
    data = (_GGUF / "stories260K.gguf").read_bytes()
    return write_model_wheel(folder, {"demo/sub/stories260K.gguf": data})


def test_a_gated_model_records_its_reader_not_run(tmp_path: Path) -> None:
    """The source is the file's base name, as a reader's claims name it."""
    model = _scan(_gguf_wheel(tmp_path), trust=False)
    assert model.source_outcome == _refused("stories260K.gguf", "reader-not-run")
    assert model.format_info.file_path_relative == "demo/sub/stories260K.gguf"


def test_a_model_over_the_extract_cap_records_the_setting(tmp_path: Path) -> None:
    model = _scan(_gguf_wheel(tmp_path), trust=True, max_bytes=1)
    reason = "over-model-extract-size"
    assert model.source_outcome == _refused("stories260K.gguf", reason)


def test_a_model_read_records_none(tmp_path: Path) -> None:
    wheel = write_model_wheel(tmp_path, {"demo/m.safetensors": safetensors_bytes()})
    assert _scan(wheel, trust=False).source_outcome == []


@pytest.mark.parametrize(
    "error",
    [
        ModelOverCap(Cap(10, "byte", "Safetensors-header")),
        ScanBudgetExceeded(),
        ValueError("broken"),
    ],
    ids=["reader-cap", "budget", "failed"],
)
def test_another_stub_records_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """A cap no setting of the run record sets (a reader's own), the budget
    and a failed read leave the format-only entry without an outcome: no
    reason of theirs is written yet."""
    reader = mock.create_autospec(read_ai_model, side_effect=error)
    monkeypatch.setattr(scanner, "read_ai_model", reader)
    wheel = write_model_wheel(tmp_path, {"demo/m.safetensors": safetensors_bytes()})
    model = _scan(wheel, trust=True)
    reader.assert_called_once()
    assert model.source_outcome == []


def test_the_model_route_records_it_in_a_clone_only(tmp_path: Path) -> None:
    """``loom model`` on a Git URL's file (a remote clone, its readers
    gated) records the outcome; the same file read locally does not."""
    path = tmp_path / "stories260K.gguf"
    path.write_bytes((_GGUF / "stories260K.gguf").read_bytes())
    with reading_remote_clone():
        gated = read_model_file(path)
    assert gated.source_outcome == _refused("stories260K.gguf", "reader-not-run")
    assert read_model_file(path).source_outcome == []
