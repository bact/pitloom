# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each ruling of the recognised-not-read tier asks its own set
(:mod:`pitloom.extract.ai_model.format_roles`): every predicate answers, for
every format, what the one expression it replaced answered, but where a
choice of the decision log moved a format (each row says which), and each
is the one its call site consults, so a format moves in one ruling and no
other.

See also: tests/extract/ai_model/test_sidecar_only.py (the recognisers).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import logging
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from pitloom.assemble.spdx3._ai_batches import ModelBatches
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.enrich.base import EnrichmentResult
from pitloom.extract import _model_named
from pitloom.extract._model_directory_disk import local_directory_candidate
from pitloom.extract._model_grouping import ScanPlan
from pitloom.extract._model_scan_plan import plan_scan
from pitloom.extract.ai_model import format_roles
from pitloom.extract.ai_model.directory_formats import DIRECTORY_FORMATS
from pitloom.extract.ai_model.sidecar_only import SIDECAR_ONLY_FORMATS
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scan_candidates import ModelCandidate
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.extract.scanner_wheel import WHEEL_GATED_FORMATS
from tests._model_fixtures import (
    TFLITE_UNREADABLE,
    copy_directory_fixture,
    make_hf_folder,
)
from tests.extract.model_grouping._grouping_fixtures import (
    codes,
    hf_folder,
    put_read,
    scan,
)

_F = AiModelFormat

#: The formats recognised but not read when the rulings were split (B0).
_UNREAD_AT_B0 = frozenset({_F.COREML, _F.FLAX, _F.OPENVINO, _F.RUST_OT, _F.TFLITE})
#: The directory formats then.
_DIRECTORY_AT_B0 = frozenset(
    {_F.COREML_COMPILED, _F.COREML_PACKAGE, _F.ORBAX, _F.TF_SAVEDMODEL}
)

#: TensorFlow Lite, given a reader (choice U4).
_READ_SINCE = frozenset({_F.TFLITE})

#: One row per ruling: the expression its call site used before the split,
#: then each format a choice moved. A format given a reader leaves the row
#: of each ruling it changes, here and in that ruling's set, and no other.
_RULINGS: dict[str, Callable[[AiModelFormat], bool]] = {
    # scanner._read_confirmed: fmt in SIDECAR_ONLY_FORMATS; TensorFlow Lite
    # read (U4)
    "is_unread": lambda f: f in _UNREAD_AT_B0 - _READ_SINCE,
    # _model_scan_plan._files: _is_read(fmt); TensorFlow Lite still a file of
    # its model directory (B2's sibling)
    "inner_file_is_own_model": lambda f: f not in _UNREAD_AT_B0,
    # _model_scan_plan._settle_containers and _model_named.named_plan: _is_read;
    # TensorFlow Lite still lets its container stand (B2's sibling)
    "demotes_container": lambda f: f not in _UNREAD_AT_B0,
    # _model_grouping.anchors: not in SIDECAR_ONLY_FORMATS; TensorFlow Lite
    # may be the primary (U4)
    "may_anchor": lambda f: f not in _UNREAD_AT_B0 - _READ_SINCE,
    # _model_grouping.group_serialisations: in SIDECAR_ONLY_FORMATS;
    # TensorFlow Lite its own package, a variant (B4)
    "attached_as_serialisation": lambda f: f in _UNREAD_AT_B0 - _READ_SINCE,
    # _model_named.named_plan: read = fmt not in SIDECAR_ONLY_FORMATS;
    # TensorFlow Lite probes as a read format (U4)
    "probes_beside_quietly": lambda f: f not in _UNREAD_AT_B0 - _READ_SINCE,
    # _ai_batches.RECOGNISED_ONLY_FORMATS; TensorFlow Lite built with the read
    # models (B7)
    "built_late": lambda f: f in (_UNREAD_AT_B0 - _READ_SINCE) | _DIRECTORY_AT_B0,
    # scanner._read_confirmed's failure: new with the first reader (B3): a
    # recognised format keeps its format-only entry, read or not
    "keeps_format_only_entry": lambda f: f in _UNREAD_AT_B0,
    # _model_grouping.group_serialisations in a single-model run: new with
    # the first reader (B11): a recognised format is listed under the
    # folder's model there, read or not, as before it had a reader
    "listed_in_single_model": lambda f: f in _UNREAD_AT_B0,
}


def test_every_predicate_has_a_ruling_row() -> None:
    predicates = {n for n in format_roles.__all__ if n.islower()}
    assert predicates == set(_RULINGS)


def test_the_recognised_formats_are_those_of_the_split() -> None:
    """The sets are literals, derived from neither: a format newly
    recognised fails here until each ruling's row and set say what it is."""
    assert SIDECAR_ONLY_FORMATS == _UNREAD_AT_B0
    assert DIRECTORY_FORMATS == _DIRECTORY_AT_B0


@pytest.mark.parametrize("name", sorted(_RULINGS))
def test_each_ruling_answers_every_format_as_at_the_split(name: str) -> None:
    predicate: Callable[[AiModelFormat], bool] = getattr(format_roles, name)
    assert {f: predicate(f) for f in AiModelFormat} == {
        f: _RULINGS[name](f) for f in AiModelFormat
    }


#: The formats given a reader since the split that a wheel, a download and
#: a Git URL's clone read with no ``--trust-model-files``: each one a
#: decision that its reader cannot crash, hang or exhaust memory on a
#: hostile file. TensorFlow Lite (choice U4): its reader is Pitloom's own,
#: standard library only, memory-mapped and bounded by a work budget and
#: the ``max_tflite_*`` limits, and hands the file to no native library
#: (``docs/ai-model-scan-limits.md``, "Formats gated in wheels": not gated).
_READ_UNGATED: frozenset[AiModelFormat] = frozenset({_F.TFLITE})


def test_the_gate_is_decided_for_each_format_by_itself() -> None:
    """The gate is its own set. An unread format is listed before it is
    asked, so putting one there would change nothing, silently; a format
    that leaves the unread set is read wherever it is met, so it is gated
    or named in :data:`_READ_UNGATED`, never neither by oversight."""
    assert not format_roles.UNREAD_FORMATS & WHEEL_GATED_FORMATS
    assert not _READ_UNGATED & (format_roles.UNREAD_FORMATS | WHEEL_GATED_FORMATS)
    assert (
        _UNREAD_AT_B0 - format_roles.UNREAD_FORMATS
        <= WHEEL_GATED_FORMATS | _READ_UNGATED
    )


# -- Each ruling is the one its call site consults ---------------------------

#: Each predicate's set, in which the probe test moves TensorFlow Lite.
_SETS = {
    "is_unread": "UNREAD_FORMATS",
    "inner_file_is_own_model": "DIRECTORY_FILE_FORMATS",
    "demotes_container": "NON_DEMOTING_FORMATS",
    "may_anchor": "NON_ANCHOR_FORMATS",
    "attached_as_serialisation": "SERIALISATION_FORMATS",
    "probes_beside_quietly": "PROBED_ALOUD_FORMATS",
    "built_late": "LATE_BATCH_FORMATS",
    "keeps_format_only_entry": "FALLBACK_ENTRY_FORMATS",
    "listed_in_single_model": "SINGLE_MODEL_SERIALISATION_FORMATS",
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


def _tflite_as(folder: Path, name: str = "model.tflite") -> Path:
    """The (readable) TensorFlow Lite fixture in *folder*, named *name*."""
    return put_read(_F.TFLITE, folder, name)


def _unread(folder: Path, caplog: pytest.LogCaptureFixture) -> object:
    """A lone ``.tflite`` named: whether it says ``reader-missing``."""
    path = _tflite_as(folder)
    caplog.clear()
    read_model_file(path)
    return "reader-missing" in codes(caplog.records)


def _fallback(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A lone ``.tflite`` that does not parse (the 32-byte placeholder)
    named: whether it keeps the format-only entry (its ``format``
    provenance), not a bare stub."""
    folder.mkdir(parents=True)
    path = folder / "tiny.tflite"
    shutil.copyfile(TFLITE_UNREADABLE, path)
    return "format" in read_model_file(path).provenance


def _inner(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A TensorFlow Lite file (a ``.zip``, so its content decides) in a Core
    ML package: whether the scan reads it as its own model."""
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    _tflite_as(bundle, "w.zip")
    directory = local_directory_candidate(
        bundle, "b", _F.COREML_PACKAGE, distribution_path="b"
    )
    plan = plan_scan(
        [_candidate(bundle / "w.zip", "b/w.zip")],
        directories=[directory],
        single_model=False,
    )
    return [c.distribution_path for c in plan.files]


def _named_plan(path: Path, fmt: AiModelFormat) -> ScanPlan:
    return _model_named.named_plan(path, local_model_candidate(path), fmt)


def _demote(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A TensorFlow Lite file directly in a SavedModel: whether the
    SavedModel is still a model directory in a scan, and whether the file,
    named on its own beside a Hugging Face config, has it as a container
    that is none."""
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, folder)
    make_hf_folder(saved)
    _tflite_as(saved, "w.zip")
    directory = local_directory_candidate(
        saved, "s", _F.TF_SAVEDMODEL, distribution_path="s"
    )
    plan = plan_scan(
        [_candidate(saved / "w.zip", "s/w.zip")],
        directories=[directory],
        single_model=False,
    )
    named = _named_plan(saved / "w.zip", _F.TFLITE)
    return (
        [m.distribution_path for m in plan.models],
        [d.directory.distribution_path for d in named.demoted],
    )


def _models(folder: Path) -> list[tuple[str, list[str]]]:
    """Each model a project scan of *folder* lists: its format and the
    names of its other serialisations."""
    return sorted(
        (str(m.format_info.model_format), sorted(f.name for f in m.companion_files))
        for m in scan(folder)
    )


def _anchor(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` and a Core ML package beside a Hugging Face config,
    no other model: whether the package is listed under the ``.tflite``."""
    hf_folder(folder, weights=False)
    _tflite_as(folder)
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    directory = local_directory_candidate(
        bundle, "h/b", _F.COREML_PACKAGE, distribution_path="h/b"
    )
    tflite = _candidate(folder / "model.tflite", "h/model.tflite")
    plan = plan_scan([tflite], directories=[directory], single_model=False)
    return {k: [d.distribution_path for d in v] for k, v in plan.directories.items()}


def _attach(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` beside ``model.safetensors`` and its config: whether
    it is listed under the other model."""
    hf_folder(folder)
    _tflite_as(folder)
    return _models(folder)


def _single(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` beside ``model.safetensors`` and its config, the
    safetensors named (one model): the files its model lists."""
    hf_folder(folder)
    _tflite_as(folder)
    meta = read_model_file(folder / "model.safetensors")
    return sorted(f.name for f in meta.companion_files)


def _probe(folder: Path, caplog: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` named beside more files than the cap: whether the cap
    is said."""
    hf_folder(folder, _F.FLAX)
    _tflite_as(folder)
    caplog.clear()
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(_model_named, "MAX_SIBLINGS", 0)
        read_model_file(folder / "model.tflite")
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
    "keeps_format_only_entry": _fallback,
    "listed_in_single_model": _single,
}


def _observe(root: Path, caplog: pytest.LogCaptureFixture) -> dict[str, object]:
    fresh = _dirs(root)
    with caplog.at_level(logging.INFO):
        return {name: probe(next(fresh), caplog) for name, probe in _PROBES.items()}


@pytest.mark.platform
@pytest.mark.parametrize("name", sorted(_SETS))
def test_moving_tflite_in_one_ruling_changes_that_ruling_only(
    name: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TensorFlow Lite taken out of a set that holds it, or put into one
    that does not (it left five with its reader): that ruling's probe
    changes, no other."""
    before = _observe(tmp_path / "before", caplog)
    held = getattr(format_roles, _SETS[name])
    assert (_F.TFLITE in held) is (name in _HOLDING_TFLITE)
    monkeypatch.setattr(format_roles, _SETS[name], held ^ {_F.TFLITE})
    after = _observe(tmp_path / "after", caplog)
    assert [probe for probe in _PROBES if after[probe] != before[probe]] == [name]


#: The sets that still hold TensorFlow Lite with its reader (B2's sibling,
#: B3, B11).
_HOLDING_TFLITE = frozenset(
    {
        "inner_file_is_own_model",
        "demotes_container",
        "keeps_format_only_entry",
        "listed_in_single_model",
    }
)


# -- The two sites that decide a container ask one question ------------------


@pytest.mark.platform
@pytest.mark.parametrize(
    ("fmt", "name", "demoted"),
    [
        pytest.param(_F.SAFETENSORS, "model.safetensors", ["."], id="read"),
        pytest.param(_F.SAFETENSORS, "weights.dat", [], id="read-odd-name"),
        pytest.param(_F.TFLITE, "tiny.tflite", [], id="non-demoting"),
        pytest.param(_F.TFLITE, "w.zip", [], id="non-demoting-read-name"),
    ],
)
def test_a_named_file_builds_only_a_container_the_plan_demotes(
    fmt: AiModelFormat, name: str, demoted: list[str], tmp_path: Path
) -> None:
    """A file named in a SavedModel beside a Hugging Face config: its plan
    never leaves the folder a model directory (the file is the model), and
    the folder is a container that is none only for a file that demotes
    one, by its name and its format."""
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path)
    hf_folder(saved, _F.FLAX, weights=False)
    path = put_read(fmt, saved, name)
    plan = _named_plan(path, fmt)
    assert not plan.models
    assert [d.directory.distribution_path for d in plan.demoted] == demoted


# -- A line names a self-describing format only where one is -----------------


@pytest.mark.platform
def test_an_unread_demoting_format_is_not_called_self_describing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A format that demotes a container but may not anchor (no format
    today: TensorFlow Lite, which may anchor and does not demote, made so
    here in both sets) is not said to be GGUF."""
    held = format_roles.NON_DEMOTING_FORMATS
    monkeypatch.setattr(format_roles, "NON_DEMOTING_FORMATS", held - {_F.TFLITE})
    anchoring = format_roles.NON_ANCHOR_FORMATS
    assert _F.TFLITE in held and _F.TFLITE not in anchoring
    monkeypatch.setattr(format_roles, "NON_ANCHOR_FORMATS", anchoring | {_F.TFLITE})
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path)
    make_hf_folder(saved)
    (saved / "model.safetensors").unlink()
    _tflite_as(saved, "w.zip")
    directory = local_directory_candidate(
        saved, "s", _F.TF_SAVEDMODEL, distribution_path="s"
    )
    plan = plan_scan(
        [_candidate(saved / "w.zip", "s/w.zip")],
        directories=[directory],
        single_model=False,
    )
    assert [(d.primary, d.self_describing) for d in plan.demoted] == [(None, False)]
