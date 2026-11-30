# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each ruling of the recognised-not-read tier asks its own set
(:mod:`pitloom.extract.ai_model.format_roles`): every predicate answers, for
every format, what the one expression it replaced answered, and each is the
one its call site consults, so a format leaves one ruling and no other.

See also: tests/extract/ai_model/test_sidecar_only.py (the recognisers).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from pitloom.assemble.spdx3._ai_batches import ModelBatches
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.enrich.base import EnrichmentResult
from pitloom.extract import _model_named
from pitloom.extract._model_directory_disk import local_directory_candidate
from pitloom.extract._model_scan_plan import plan_scan
from pitloom.extract.ai_model import format_roles
from pitloom.extract.ai_model.directory_formats import DIRECTORY_FORMATS
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scan_candidates import ModelCandidate
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.extract.scanner_wheel import WHEEL_GATED_FORMATS
from tests._model_fixtures import copy_directory_fixture
from tests.extract.model_grouping._grouping_fixtures import (
    codes,
    hf_folder,
    put_unread,
    scan,
)

_F = AiModelFormat

#: The formats recognised but not read when the rulings were split (B0).
_UNREAD_AT_B0 = frozenset({_F.COREML, _F.FLAX, _F.OPENVINO, _F.RUST_OT, _F.TFLITE})
#: The directory formats then.
_DIRECTORY_AT_B0 = frozenset(
    {_F.COREML_COMPILED, _F.COREML_PACKAGE, _F.ORBAX, _F.TF_SAVEDMODEL}
)

#: One row per ruling: the expression its call site used before the split.
#: A format given a reader leaves the row of each ruling it changes, here
#: and in that ruling's set, and in no other row.
_RULINGS: dict[str, Callable[[AiModelFormat], bool]] = {
    # scanner._read_confirmed: fmt in SIDECAR_ONLY_FORMATS
    "is_unread": lambda f: f in _UNREAD_AT_B0,
    # _model_scan_plan._files: _is_read(fmt)
    "inner_file_is_own_model": lambda f: f not in _UNREAD_AT_B0,
    # _model_scan_plan._settle_containers and _model_named.named_plan: _is_read
    "demotes_container": lambda f: f not in _UNREAD_AT_B0,
    # _model_grouping.anchors: not in SIDECAR_ONLY_FORMATS
    "may_anchor": lambda f: f not in _UNREAD_AT_B0,
    # _model_grouping.group_serialisations: in SIDECAR_ONLY_FORMATS
    "attached_as_serialisation": lambda f: f in _UNREAD_AT_B0,
    # _model_named.named_plan: read = fmt not in SIDECAR_ONLY_FORMATS
    "probes_beside_quietly": lambda f: f not in _UNREAD_AT_B0,
    # _ai_batches.RECOGNISED_ONLY_FORMATS
    "built_late": lambda f: f in _UNREAD_AT_B0 | _DIRECTORY_AT_B0,
}


def test_every_predicate_has_a_ruling_row() -> None:
    predicates = {n for n in format_roles.__all__ if n.islower()}
    assert predicates == set(_RULINGS)


def test_the_directory_formats_are_those_of_the_split() -> None:
    assert DIRECTORY_FORMATS == _DIRECTORY_AT_B0


@pytest.mark.parametrize("name", sorted(_RULINGS))
def test_each_ruling_answers_every_format_as_at_the_split(name: str) -> None:
    predicate: Callable[[AiModelFormat], bool] = getattr(format_roles, name)
    assert {f: predicate(f) for f in AiModelFormat} == {
        f: _RULINGS[name](f) for f in AiModelFormat
    }


def test_no_unread_format_is_gated() -> None:
    """The gate is its own set: an unread format is listed before it is
    asked, so putting one there would change nothing, silently."""
    assert not format_roles.UNREAD_FORMATS & WHEEL_GATED_FORMATS


# -- Each ruling is the one its call site consults ---------------------------

#: Each predicate's set, which the probe test takes TensorFlow Lite out of.
_SETS = {
    "is_unread": "UNREAD_FORMATS",
    "inner_file_is_own_model": "DIRECTORY_FILE_FORMATS",
    "demotes_container": "NON_DEMOTING_FORMATS",
    "may_anchor": "NON_ANCHOR_FORMATS",
    "attached_as_serialisation": "SERIALISATION_FORMATS",
    "probes_beside_quietly": "PROBED_ALOUD_FORMATS",
    "built_late": "LATE_BATCH_FORMATS",
}


def _dirs(root: Path) -> Iterator[Path]:
    """A new directory under *root* at each call (a line said once per
    input is said again for the next)."""
    n = 0
    while True:
        n += 1
        yield root / str(n)


def _candidate(path: Path, distribution_path: str) -> ModelCandidate:
    return dataclasses.replace(
        local_model_candidate(path, shown=distribution_path),
        distribution_path=distribution_path,
    )


def _tflite_as(folder: Path, name: str) -> Path:
    """The TensorFlow Lite fixture in *folder*, named *name*."""
    return put_unread(_F.TFLITE, folder).rename(folder / name)


def _unread(folder: Path, caplog: pytest.LogCaptureFixture) -> object:
    """A lone ``.tflite`` named: whether it says ``reader-missing``."""
    path = put_unread(_F.TFLITE, folder)
    caplog.clear()
    read_model_file(path)
    return "reader-missing" in codes(caplog.records)


def _inner(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A TensorFlow Lite file (a ``.zip``, so its content decides) in a Core
    ML package: whether the scan reads it as its own model."""
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    _tflite_as(bundle, "w.zip")
    directory = local_directory_candidate(
        bundle, "b", _F.COREML_PACKAGE, distribution_path="b"
    )
    plan = plan_scan([_candidate(bundle / "w.zip", "b/w.zip")], directories=[directory])
    return [c.distribution_path for c in plan.files]


def _demote(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A TensorFlow Lite file directly in a SavedModel: whether the
    SavedModel is still a model directory."""
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, folder)
    _tflite_as(saved, "w.zip")
    directory = local_directory_candidate(
        saved, "s", _F.TF_SAVEDMODEL, distribution_path="s"
    )
    plan = plan_scan([_candidate(saved / "w.zip", "s/w.zip")], directories=[directory])
    return [m.distribution_path for m in plan.models]


def _models(folder: Path) -> list[tuple[str, list[str]]]:
    """Each model a project scan of *folder* lists: its format and the
    names of its other serialisations."""
    return sorted(
        (str(m.format_info.model_format), sorted(f.name for f in m.companion_files))
        for m in scan(folder)
    )


def _anchor(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` and a Core ML package beside a Hugging Face config,
    no read model: whether the package is listed under the ``.tflite``."""
    hf_folder(folder, _F.TFLITE, weights=False)
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    directory = local_directory_candidate(
        bundle, "h/b", _F.COREML_PACKAGE, distribution_path="h/b"
    )
    tflite = _candidate(folder / "tiny.tflite", "h/tiny.tflite")
    plan = plan_scan([tflite], directories=[directory])
    return {k: [d.distribution_path for d in v] for k, v in plan.directories.items()}


def _attach(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` beside ``model.safetensors`` and its config: whether
    it is listed under the read model."""
    hf_folder(folder, _F.TFLITE)
    return _models(folder)


def _probe(folder: Path, caplog: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` named beside more files than the cap: whether the cap
    is said."""
    hf_folder(folder, _F.TFLITE, _F.FLAX)
    caplog.clear()
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(_model_named, "MAX_SIBLINGS", 0)
        read_model_file(folder / "tiny.tflite")
    return codes(r for r in caplog.records if r.levelno >= logging.WARNING)


def _late(_folder: Path, _caplog: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` model and an ONNX one: the batch each is built in."""
    built: list[list[str]] = []

    def add(
        models: list[AiModelMetadata],
        _hits: list[str | None],
        _enrichment: list[list[EnrichmentResult]] | None,
    ) -> list[str]:
        built.append([str(m.format_info.model_format) for m in models])
        return [str(i) for i in range(len(models))]

    models = [
        AiModelMetadata(format_info=AiModelFormatInfo(model_format=fmt))
        for fmt in (_F.TFLITE, _F.ONNX)
    ]
    batches = ModelBatches(models, [None, None], None, add)
    batches.add_read()
    batches.add_recognised()
    return built


_PROBES: dict[str, Callable[[Path, pytest.LogCaptureFixture], object]] = {
    "is_unread": _unread,
    "inner_file_is_own_model": _inner,
    "demotes_container": _demote,
    "may_anchor": _anchor,
    "attached_as_serialisation": _attach,
    "probes_beside_quietly": _probe,
    "built_late": _late,
}


def _observe(root: Path, caplog: pytest.LogCaptureFixture) -> dict[str, object]:
    fresh = _dirs(root)
    with caplog.at_level(logging.INFO):
        return {name: probe(next(fresh), caplog) for name, probe in _PROBES.items()}


@pytest.mark.platform
@pytest.mark.parametrize("name", sorted(_SETS))
def test_taking_tflite_out_of_one_ruling_changes_that_ruling_only(
    name: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = _observe(tmp_path / "before", caplog)
    held = getattr(format_roles, _SETS[name])
    assert _F.TFLITE in held
    monkeypatch.setattr(format_roles, _SETS[name], held - {_F.TFLITE})
    after = _observe(tmp_path / "after", caplog)
    assert [probe for probe in _PROBES if after[probe] != before[probe]] == [name]
