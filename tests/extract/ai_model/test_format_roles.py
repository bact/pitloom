# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each ruling about a format with no reader asks its own set
(:mod:`pitloom.extract.ai_model.format_roles`): every predicate answers, for
every format, what its row here says, and each is the one its call site
consults, so a format leaves one ruling and no other.

See also: tests/extract/ai_model/test_unread_formats.py (the recognisers).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import ast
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
from pitloom.extract._model_grouping import ScanPlan, key_of
from pitloom.extract._model_scan_plan import plan_scan
from pitloom.extract.ai_model import format_roles
from pitloom.extract.ai_model.directory_formats import DIRECTORY_FORMATS
from pitloom.extract.ai_model.unread_formats import RECOGNISED_FORMATS
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scan_candidates import ModelCandidate
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.extract.scanner_wheel import WHEEL_GATED_FORMATS
from tests._model_fixtures import copy_directory_fixture, marked
from tests.extract.model_grouping._grouping_fixtures import (
    codes,
    hf_folder,
    make_hf_folder,
    put_read,
    scan,
)

_F = AiModelFormat

#: The file formats with no reader that every ruling's row starts from.
_UNREAD_AT_B0 = frozenset({_F.COREML, _F.FLAX, _F.OPENVINO, _F.RUST_OT, _F.TFLITE})
#: The file formats given a reader since the split, each leaving the rows
#: (and sets) of the rulings its reader changes: TensorFlow Lite and Core
#: ML each leave every ruling but the two about a file inside a model
#: directory.
_READ_SINCE = frozenset({_F.COREML, _F.TFLITE})
#: The file formats with no reader today.
_UNREAD = _UNREAD_AT_B0 - _READ_SINCE
#: The directory formats.
_DIRECTORY_AT_B0 = frozenset(
    {_F.COREML_COMPILED, _F.COREML_PACKAGE, _F.ORBAX, _F.TF_SAVEDMODEL}
)

#: One row per ruling: what it answers for each format.
#: A format given a reader leaves the row of each ruling it changes, here
#: and in that ruling's set, and in no other row.
_RULINGS: dict[str, Callable[[AiModelFormat], bool]] = {
    # scanner._read_confirmed: fmt in RECOGNISED_FORMATS
    "is_unread": lambda f: f in _UNREAD,
    # _model_scan_plan._files: _is_read(fmt)
    "inner_file_is_own_model": lambda f: f not in _UNREAD_AT_B0,
    # _model_scan_plan._settle_containers and _model_named.named_plan: _is_read
    "demotes_container": lambda f: f not in _UNREAD_AT_B0,
    # _model_grouping.anchors: not in RECOGNISED_FORMATS
    "may_anchor": lambda f: f not in _UNREAD,
    # _model_grouping.group_serialisations: in RECOGNISED_FORMATS
    "attached_as_serialisation": lambda f: f in _UNREAD,
    # _model_named.named_plan: read = fmt not in RECOGNISED_FORMATS
    "probes_beside_quietly": lambda f: f not in _UNREAD,
    # _ai_batches.RECOGNISED_ONLY_FORMATS
    "built_late": lambda f: f in _UNREAD | _DIRECTORY_AT_B0,
}


def test_every_predicate_has_a_ruling_row() -> None:
    predicates = {n for n in format_roles.__all__ if n.islower()}
    assert predicates == set(_RULINGS)


def test_the_recognised_formats_are_those_of_the_split() -> None:
    """The sets are literals, derived from neither: a format newly
    recognised fails here until each ruling's row and set say what it is.
    Core ML left the recogniser when it was read: its ``.mlmodel`` suffix
    admits it, and it has no magic for another name."""
    assert RECOGNISED_FORMATS == _UNREAD_AT_B0 - {_F.COREML}
    assert DIRECTORY_FORMATS == _DIRECTORY_AT_B0


@pytest.mark.platform
def test_each_set_is_written_out_from_the_formats_alone() -> None:
    """Each of the seven sets is ``frozenset({AiModelFormat.X, ...})``,
    naming nothing else: no recognition set, no other ruling's set."""
    source = Path(format_roles.__file__).read_text(encoding="utf-8")
    written: dict[str, ast.expr] = {
        node.target.id: node.value
        for node in ast.parse(source).body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.value is not None
    }
    assert set(written) == set(_SETS.values()) | {"SELF_DESCRIBING_FORMATS"}
    for name, value in written.items():
        used = {n.id for n in ast.walk(value) if isinstance(n, ast.Name)}
        assert used == {"frozenset", "AiModelFormat"}, name
        assert not any(isinstance(n, ast.BinOp) for n in ast.walk(value)), name


@pytest.mark.parametrize("name", sorted(_RULINGS))
def test_each_ruling_answers_every_format_as_at_the_split(name: str) -> None:
    predicate: Callable[[AiModelFormat], bool] = getattr(format_roles, name)
    assert {f: predicate(f) for f in AiModelFormat} == {
        f: _RULINGS[name](f) for f in AiModelFormat
    }


#: The formats given a reader since the split that a wheel, a download and
#: a Git URL's clone read with no ``--trust-model-files``: each one a
#: decision that its reader cannot crash, hang or exhaust memory on a
#: hostile file. TensorFlow Lite and Core ML: each reader is Pitloom's own
#: bounded walk.
_READ_UNGATED: frozenset[AiModelFormat] = frozenset({_F.COREML, _F.TFLITE})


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

#: Each predicate's set, which the probe test moves TensorFlow Lite into or
#: out of.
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
    return put_read(_F.TFLITE, folder, name)


def _unread(folder: Path, caplog: pytest.LogCaptureFixture) -> object:
    """A lone ``.tflite`` named: whether it says ``no-reader``."""
    path = put_read(_F.TFLITE, folder)
    caplog.clear()
    read_model_file(path)
    return "no-reader" in codes(caplog.records)


def _inner(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A TensorFlow Lite file (a ``.zip``, so its content decides) in a Core
    ML package: whether the scan reads it as its own model."""
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    _tflite_as(bundle, "w.zip")
    directory = local_directory_candidate(
        bundle, "b", marked(_F.COREML_PACKAGE), distribution_path="b"
    )
    plan = plan_scan([_candidate(bundle / "w.zip", "b/w.zip")], directories=[directory])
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
        saved, "s", marked(_F.TF_SAVEDMODEL), distribution_path="s"
    )
    plan = plan_scan([_candidate(saved / "w.zip", "s/w.zip")], directories=[directory])
    named = _named_plan(saved / "w.zip", _F.TFLITE)
    return (
        [m.distribution_path for m in plan.models],
        [d.directory.distribution_path for d in named.demoted],
    )


def _models(folder: Path) -> list[tuple[str, list[str]]]:
    """Each model a project scan of *folder* lists: its format and the
    names of its other serialisations."""
    return sorted(
        (str(m.format_info.model_format), sorted(f.name for f in m.member_files))
        for m in scan(folder)
    )


def _anchor(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` and a Core ML package beside a Hugging Face config,
    no read model: whether the package is listed under the ``.tflite``."""
    hf_folder(folder, weights=False)
    put_read(_F.TFLITE, folder)
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    directory = local_directory_candidate(
        bundle, "h/b", marked(_F.COREML_PACKAGE), distribution_path="h/b"
    )
    tflite = _candidate(folder / "tiny.tflite", "h/tiny.tflite")
    plan = plan_scan([tflite], directories=[directory])
    return {k: [d.distribution_path for d in v] for k, v in plan.directories.items()}


def _attach(folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` beside ``model.safetensors`` and its config: whether
    it is listed under the read model."""
    hf_folder(folder)
    put_read(_F.TFLITE, folder)
    return _models(folder)


def _probe(folder: Path, caplog: pytest.LogCaptureFixture) -> object:
    """A ``.tflite`` named beside more files than the cap: whether the cap
    is said."""
    hf_folder(folder, _F.FLAX)
    put_read(_F.TFLITE, folder)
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
    batches.add_unread()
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
def test_moving_tflite_across_one_ruling_changes_that_ruling_only(
    name: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TensorFlow Lite put back into a set it has left, or taken out of
    one it is in: the one probe that set's ruling decides changes."""
    before = _observe(tmp_path / "before", caplog)
    held: frozenset[AiModelFormat] = getattr(format_roles, _SETS[name])
    monkeypatch.setattr(format_roles, _SETS[name], held ^ {_F.TFLITE})
    after = _observe(tmp_path / "after", caplog)
    assert [probe for probe in _PROBES if after[probe] != before[probe]] == [name]


# -- The two sites that decide a container ask one question ------------------


@pytest.mark.platform
@pytest.mark.parametrize(
    ("fmt", "name", "demoted"),
    [
        pytest.param(_F.SAFETENSORS, "model.safetensors", ["."], id="read"),
        pytest.param(_F.SAFETENSORS, "weights.dat", ["."], id="read-odd-name"),
        pytest.param(_F.TFLITE, "tiny.tflite", [], id="tflite"),
        pytest.param(_F.TFLITE, "w.zip", [], id="tflite-read-name"),
        pytest.param(_F.COREML, "model.mlmodel", [], id="coreml"),
    ],
)
@pytest.mark.parametrize("beside", [False, True], ids=["alone", "read-beside"])
def test_a_named_file_builds_only_a_container_the_plan_demotes(
    fmt: AiModelFormat,
    name: str,
    demoted: list[str],
    beside: bool,
    tmp_path: Path,
) -> None:
    """A file named in a SavedModel beside a Hugging Face config: its plan
    never leaves the folder a model directory (the file is the model), and
    the folder is a container that is none only where a file demotes one:
    the named file by its format, whatever its name, or a read file beside
    it (``model.onnx``)."""
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path)
    hf_folder(saved, _F.FLAX, weights=False)
    if fmt is _F.TFLITE:
        path = _tflite_as(saved, name)
    else:
        path = put_read(fmt, saved, name)
    if beside:
        put_read(_F.ONNX, saved, "model.onnx")
    plan = _named_plan(path, fmt)
    assert not plan.models
    wanted = ["."] if beside else demoted
    assert [d.directory.distribution_path for d in plan.demoted] == wanted


@pytest.mark.platform
def test_only_the_file_a_user_named_demotes_a_container_under_any_name(
    tmp_path: Path,
) -> None:
    """Safetensors bytes named ``weights.dat`` directly in a SavedModel: a
    scan does not sniff a file so named, so the SavedModel stays a model
    directory; named by the user (the plan is told so, by its key, never
    by its format being known), the file is the model."""
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path)
    put_read(_F.SAFETENSORS, saved, "weights.dat")
    directory = local_directory_candidate(
        saved, "s", marked(_F.TF_SAVEDMODEL), distribution_path="s"
    )
    odd = _candidate(saved / "weights.dat", "s/weights.dat")
    known = {key_of(odd): _F.SAFETENSORS}
    for told in ({}, known):
        plan = plan_scan([odd], told, directories=[directory])
        assert [m.distribution_path for m in plan.models] == ["s"]
        assert not plan.demoted
    plan = plan_scan([odd], known, directories=[directory], named=key_of(odd))
    assert not plan.models
    assert [d.directory.distribution_path for d in plan.demoted] == ["s"]


# -- A line names a self-describing format only where one is -----------------


@pytest.mark.platform
def test_an_unread_demoting_format_is_not_called_self_describing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A format that demotes a container but may not anchor (no format
    today: TensorFlow Lite, made so here) is not said to be GGUF."""
    held = format_roles.NON_DEMOTING_FORMATS
    monkeypatch.setattr(format_roles, "NON_DEMOTING_FORMATS", held - {_F.TFLITE})
    anchors = format_roles.NON_ANCHOR_FORMATS
    monkeypatch.setattr(format_roles, "NON_ANCHOR_FORMATS", anchors | {_F.TFLITE})
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path)
    make_hf_folder(saved)
    (saved / "model.safetensors").unlink()
    _tflite_as(saved, "w.zip")
    directory = local_directory_candidate(
        saved, "s", marked(_F.TF_SAVEDMODEL), distribution_path="s"
    )
    plan = plan_scan([_candidate(saved / "w.zip", "s/w.zip")], directories=[directory])
    assert [(d.primary, d.self_describing) for d in plan.demoted] == [(None, False)]
