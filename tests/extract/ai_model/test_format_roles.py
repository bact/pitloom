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
    COREML_UNREADABLE,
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

#: TensorFlow Lite and Core ML ``.mlmodel``, each given a reader (choice U4).
_READ_SINCE = frozenset({_F.TFLITE, _F.COREML})

#: The Core ML formats, one format family for ruling 5 (choice B22).
_CORE_ML = frozenset({_F.COREML, _F.COREML_PACKAGE, _F.COREML_COMPILED})

#: One row per ruling: the expression its call site used before the split,
#: then each format a choice moved. A format given a reader leaves the row
#: of each ruling it changes, here and in that ruling's set, and no other.
_RULINGS: dict[str, Callable[[AiModelFormat], object]] = {
    # scanner._read_confirmed: fmt in SIDECAR_ONLY_FORMATS; TensorFlow Lite
    # and Core ML read (U4)
    "is_unread": lambda f: f in _UNREAD_AT_B0 - _READ_SINCE,
    # _model_scan_plan._files: _is_read(fmt); TensorFlow Lite still a file of
    # its model directory (B2's sibling), Core ML of its .mlpackage or
    # .mlmodelc (B2)
    "inner_file_is_own_model": lambda f: f not in _UNREAD_AT_B0,
    # _model_scan_plan._settle_containers and _model_named.named_plan: _is_read;
    # TensorFlow Lite (B2's sibling) and Core ML (B2) still let a container
    # stand
    "demotes_container": lambda f: f not in _UNREAD_AT_B0,
    # _model_grouping.anchors: not in SIDECAR_ONLY_FORMATS; TensorFlow Lite
    # and Core ML may be the primary (U4)
    "may_anchor": lambda f: f not in _UNREAD_AT_B0 - _READ_SINCE,
    # _model_grouping.group_serialisations: in SIDECAR_ONLY_FORMATS;
    # TensorFlow Lite and Core ML each its own package, a variant (B4)
    "attached_as_serialisation": lambda f: f in _UNREAD_AT_B0 - _READ_SINCE,
    # _model_named.named_plan: read = fmt not in SIDECAR_ONLY_FORMATS;
    # TensorFlow Lite and Core ML probe as a read format (U4)
    "probes_beside_quietly": lambda f: f not in _UNREAD_AT_B0 - _READ_SINCE,
    # _ai_batches.RECOGNISED_ONLY_FORMATS; TensorFlow Lite and Core ML built
    # with the read models (B7); the Core ML directories stay late
    "built_late": lambda f: f in (_UNREAD_AT_B0 - _READ_SINCE) | _DIRECTORY_AT_B0,
    # scanner._read_confirmed's failure: new with the first reader (B3): a
    # recognised format keeps its format-only entry, read or not (TensorFlow
    # Lite and Core ML included)
    "keeps_format_only_entry": lambda f: f in _UNREAD_AT_B0,
    # _model_grouping.group_serialisations in a single-model run: new with
    # the first reader (B11): a recognised format is listed under the
    # folder's model there, read or not, as before it had a reader
    # (TensorFlow Lite and Core ML included)
    "listed_in_single_model": lambda f: f in _UNREAD_AT_B0,
    # _model_scan_plan._attach_directories: the format itself (Counter of
    # model_format; the primary never compared); the Core ML formats one
    # family since the .mlmodel is read, so a bundle beside it keeps its own
    # package (B22, narrowing B19)
    "format_family": lambda f: "Core ML" if f in _CORE_ML else str(f),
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
    predicate: Callable[[AiModelFormat], object] = getattr(format_roles, name)
    assert {f: predicate(f) for f in AiModelFormat} == {
        f: _RULINGS[name](f) for f in AiModelFormat
    }


#: The formats given a reader since the split that a wheel, a download and
#: a Git URL's clone read with no ``--trust-model-files``: each one a
#: decision that its reader cannot crash, hang or exhaust memory on a
#: hostile file. TensorFlow Lite and Core ML ``.mlmodel`` (choice U4): the
#: reader of each is Pitloom's own, standard library only, memory-mapped
#: and bounded by a work budget and its limits (``max_tflite_*``,
#: ``max_coreml_*``), and hands the file to no native library
#: (``docs/ai-model-scan-limits.md``, "Formats gated in wheels": not gated).
_READ_UNGATED: frozenset[AiModelFormat] = frozenset({_F.TFLITE, _F.COREML})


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

#: Each predicate's set, in which the probe test moves a read format.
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

#: The name each read format's (readable) fixture is put under; and the
#: name of one put in a model directory: a TensorFlow Lite file as a
#: ``.zip`` (a read suffix: its content decides), a Core ML file under its
#: own suffix (no read suffix names it, so the name gate keeps it a file of
#: the directory whatever the set says: B2 holds twice).
_NAME = {_F.TFLITE: "model.tflite", _F.COREML: "model.mlmodel"}
_INNER = {_F.TFLITE: "w.zip", _F.COREML: "m.mlmodel"}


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


def _put(fmt: AiModelFormat, folder: Path, name: str | None = None) -> Path:
    """The (readable) fixture of *fmt* in *folder*, named *name*."""
    return put_read(fmt, folder, name or _NAME[fmt])


def _unread(
    fmt: AiModelFormat, folder: Path, caplog: pytest.LogCaptureFixture
) -> object:
    """A lone file of *fmt* named: whether it says ``reader-missing``."""
    path = _put(fmt, folder)
    caplog.clear()
    read_model_file(path)
    return "reader-missing" in codes(caplog.records)


def _fallback(fmt: AiModelFormat, folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A lone file of *fmt* that does not parse (TensorFlow Lite's 32-byte
    placeholder, a truncated Core ML file) named: whether it keeps the
    format-only entry (its ``format`` provenance), not a bare stub."""
    folder.mkdir(parents=True)
    if fmt is _F.TFLITE:
        path = folder / "tiny.tflite"
        shutil.copyfile(TFLITE_UNREADABLE, path)
    else:
        path = folder / "tiny.mlmodel"
        path.write_bytes(COREML_UNREADABLE)
    return "format" in read_model_file(path).provenance


def _inner(fmt: AiModelFormat, folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A file of *fmt* in a Core ML package: whether the scan reads it as
    its own model."""
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    _put(fmt, bundle, _INNER[fmt])
    directory = local_directory_candidate(
        bundle, "b", _F.COREML_PACKAGE, distribution_path="b"
    )
    inner = _candidate(bundle / _INNER[fmt], f"b/{_INNER[fmt]}")
    plan = plan_scan([inner], directories=[directory], single_model=False)
    return [c.distribution_path for c in plan.files]


def _named_plan(path: Path, fmt: AiModelFormat) -> ScanPlan:
    return _model_named.named_plan(path, local_model_candidate(path), fmt)


def _demote(fmt: AiModelFormat, folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A file of *fmt* directly in a SavedModel with a Hugging Face config:
    whether a scan, and the file named on its own, leave the SavedModel a
    model directory, and whether the named file has it as a container that
    is none."""
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, folder)
    shutil.copyfile(folder.parent / "config.json", saved / "config.json")
    path = _put(fmt, saved, _INNER[fmt])
    directory = local_directory_candidate(
        saved, "s", _F.TF_SAVEDMODEL, distribution_path="s"
    )
    plan = plan_scan(
        [_candidate(path, f"s/{path.name}")],
        directories=[directory],
        single_model=False,
    )
    named = _named_plan(path, fmt)
    return (
        [m.distribution_path for m in plan.models],
        [m.distribution_path for m in named.models],
        [d.directory.distribution_path for d in named.demoted],
    )


def _models(folder: Path) -> list[tuple[str, list[str]]]:
    """Each model a project scan of *folder* lists: its format and the
    names of its other serialisations."""
    return sorted(
        (str(m.format_info.model_format), sorted(f.name for f in m.companion_files))
        for m in scan(folder)
    )


def _beside(
    fmt: AiModelFormat, folder: Path, directory_format: AiModelFormat
) -> object:
    """A file of *fmt* and a model directory of *directory_format* beside a
    Hugging Face config, no other model: what the scan lists under the
    file."""
    hf_folder(folder, weights=False)
    path = _put(fmt, folder)
    bundle = copy_directory_fixture(directory_format, folder)
    directory = local_directory_candidate(
        bundle, "h/b", directory_format, distribution_path="h/b"
    )
    plan = plan_scan(
        [_candidate(path, f"h/{path.name}")],
        directories=[directory],
        single_model=False,
    )
    return {k: [d.distribution_path for d in v] for k, v in plan.directories.items()}


#: A model directory of another format family than each read format's.
_OTHER_FAMILY = {_F.TFLITE: _F.COREML_PACKAGE, _F.COREML: _F.TF_SAVEDMODEL}


def _anchor(fmt: AiModelFormat, folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A file of *fmt* and a model directory of another format family beside
    a Hugging Face config: whether the directory is listed under the file."""
    return _beside(fmt, folder, _OTHER_FAMILY[fmt])


def _family(fmt: AiModelFormat, folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A ``.mlmodel`` and a Core ML package beside a Hugging Face config:
    whether the package is listed under the file (*fmt* Core ML; another
    format has no family to probe)."""
    if fmt is not _F.COREML:
        return None
    return _beside(fmt, folder, _F.COREML_PACKAGE)


def _attach(fmt: AiModelFormat, folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A file of *fmt* beside ``model.safetensors`` and its config: whether
    it is listed under the other model."""
    hf_folder(folder)
    _put(fmt, folder)
    return _models(folder)


def _single(fmt: AiModelFormat, folder: Path, _: pytest.LogCaptureFixture) -> object:
    """A file of *fmt* beside ``model.safetensors`` and its config, the
    safetensors named (one model): the files its model lists."""
    hf_folder(folder)
    _put(fmt, folder)
    meta = read_model_file(folder / "model.safetensors")
    return sorted(f.name for f in meta.companion_files)


def _probe(
    fmt: AiModelFormat, folder: Path, caplog: pytest.LogCaptureFixture
) -> object:
    """A file of *fmt* named beside more files than the cap: whether the
    cap is said."""
    hf_folder(folder, _F.FLAX)
    path = _put(fmt, folder)
    caplog.clear()
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(_model_named, "MAX_SIBLINGS", 0)
        read_model_file(path)
    return codes(r for r in caplog.records if r.levelno >= logging.WARNING)


def _late(
    fmt: AiModelFormat, _folder: Path, _caplog: pytest.LogCaptureFixture
) -> object:
    """A model of *fmt* and an ONNX one: the batch each is built in."""
    built: list[list[str]] = []

    def add(
        models: list[AiModelMetadata],
        _hits: list[str | None],
        _enrichment: list[list[EnrichmentResult]] | None,
    ) -> list[str]:
        built.append([str(m.format_info.model_format) for m in models])
        return [str(i) for i in range(len(models))]

    models = [
        AiModelMetadata(format_info=AiModelFormatInfo(model_format=f))
        for f in (fmt, _F.ONNX)
    ]
    batches = ModelBatches(models, [None, None], None, add)
    batches.add_read()
    batches.add_recognised()
    return built


_Probe = Callable[[AiModelFormat, Path, pytest.LogCaptureFixture], object]
_PROBES: dict[str, _Probe] = {
    "is_unread": _unread,
    "inner_file_is_own_model": _inner,
    "demotes_container": _demote,
    "may_anchor": _anchor,
    "attached_as_serialisation": _attach,
    "probes_beside_quietly": _probe,
    "built_late": _late,
    "keeps_format_only_entry": _fallback,
    "listed_in_single_model": _single,
    "format_family": _family,
}


def _observe(
    fmt: AiModelFormat, root: Path, caplog: pytest.LogCaptureFixture
) -> dict[str, object]:
    fresh = _dirs(root)
    make_hf_folder(root)  # its config.json, for a SavedModel's probe
    with caplog.at_level(logging.INFO):
        return {
            name: probe(fmt, next(fresh), caplog) for name, probe in _PROBES.items()
        }


#: The sets that still hold a read format (B2 or its sibling, B3, B11).
_HOLDING = frozenset(
    {
        "inner_file_is_own_model",
        "demotes_container",
        "keeps_format_only_entry",
        "listed_in_single_model",
    }
)

#: The rulings whose set a Core ML file never reaches: a ``.mlmodel`` under
#: a model directory is a file of it by its name alone (the name gate,
#: ``_model_scan_plan._files``), before its format is asked (choice B2);
#: and one directly in a container leaves it standing by its name alone
#: (the same gate, ``_model_scan_plan.file_demotes``, for a scan and for
#: the file named on its own alike).
_NOT_REACHED = {
    _F.TFLITE: frozenset(),
    _F.COREML: frozenset({"inner_file_is_own_model", "demotes_container"}),
}


@pytest.mark.platform
@pytest.mark.parametrize("fmt", [_F.COREML, _F.TFLITE], ids=str)
@pytest.mark.parametrize("name", sorted(_SETS))
def test_moving_a_read_format_in_one_ruling_changes_that_ruling_only(
    name: str,
    fmt: AiModelFormat,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """*fmt* taken out of a set that holds it, or put into one that does not
    (it left five with its reader): that ruling's probe changes, no other;
    none where the name gate decides first."""
    before = _observe(fmt, tmp_path / "before", caplog)
    held = getattr(format_roles, _SETS[name])
    assert (fmt in held) is (name in _HOLDING)
    monkeypatch.setattr(format_roles, _SETS[name], held ^ {fmt})
    after = _observe(fmt, tmp_path / "after", caplog)
    changed = [probe for probe in _PROBES if after[probe] != before[probe]]
    assert changed == ([] if name in _NOT_REACHED[fmt] else [name])


@pytest.mark.platform
def test_taking_core_ml_out_of_its_family_changes_that_ruling_only(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The ``.mlmodel`` out of the Core ML family: a package beside it is
    listed under it again (choice B19 before B22), and no other probe
    changes."""
    before = _observe(_F.COREML, tmp_path / "before", caplog)
    families = dict(format_roles.FORMAT_FAMILIES)
    assert families.pop(_F.COREML) == "Core ML"
    monkeypatch.setattr(format_roles, "FORMAT_FAMILIES", families)
    after = _observe(_F.COREML, tmp_path / "after", caplog)
    assert before["format_family"] == {}
    assert [probe for probe in _PROBES if after[probe] != before[probe]] == [
        "format_family"
    ]


# -- The two sites that decide a container ask one question ------------------


@pytest.mark.platform
@pytest.mark.parametrize(
    ("fmt", "name", "demoted"),
    [
        pytest.param(_F.SAFETENSORS, "model.safetensors", ["."], id="read"),
        pytest.param(_F.SAFETENSORS, "weights.dat", [], id="read-odd-name"),
        pytest.param(_F.TFLITE, "tiny.tflite", [], id="non-demoting"),
        pytest.param(_F.TFLITE, "w.zip", [], id="non-demoting-read-name"),
        pytest.param(_F.COREML, "m.mlmodel", [], id="core-ml"),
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
    _put(_F.TFLITE, saved, "w.zip")
    directory = local_directory_candidate(
        saved, "s", _F.TF_SAVEDMODEL, distribution_path="s"
    )
    plan = plan_scan(
        [_candidate(saved / "w.zip", "s/w.zip")],
        directories=[directory],
        single_model=False,
    )
    assert [(d.primary, d.self_describing) for d in plan.demoted] == [(None, False)]
