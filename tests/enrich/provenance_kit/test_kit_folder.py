# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which model of a folder a run of the Model Provenance Kit is of: the kit
is given the folder and loads the weight file it knows by name, so its
report is recorded of that one file, of the only weight file where no name
tells, and of none where several are there and the one loaded cannot be
told. The kit is a fake (:mod:`tests._fake_kit`); the folders are real.

See also: :mod:`tests.enrich.provenance_kit.test_runner` (the runs).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import (
    MATCH_FIELD,
    ProvenanceKitEnricher,
    _kit_folder,
)
from pitloom.enrich.provenance_kit._kit_folder import LOADED_NAMES, kit_folder
from pitloom.enrich.provenance_kit._runner import KitRunner
from tests._fake_kit import kit_record, write_fake_kit
from tests._provenance_kit import make_hf_folder, scanned_model

pytestmark = pytest.mark.platform  # processes, paths, file names

_SEVERAL = (
    "its directory holds several weight files, and which of them the kit "
    "loads cannot be told from their names"
)


def _folder(tmp_path: Path, *names: str) -> Path:
    """A model folder holding ``config.json`` and each of *names* (and not
    ``model.safetensors`` unless it is one of them)."""
    folder = make_hf_folder(tmp_path / "ft")
    weights = folder / "model.safetensors"
    for name in names:
        if name != weights.name:
            shutil.copyfile(weights, folder / name)
    if weights.name not in names:
        weights.unlink()
    return folder


def _model(name: str) -> AiModelMetadata:
    fmt = AiModelFormat.SAFETENSORS
    if name.endswith((".bin", ".pt")):
        fmt = AiModelFormat.PYTORCH
    if name.endswith(".onnx"):
        fmt = AiModelFormat.ONNX
    return scanned_model(fmt=fmt, file_name=name)


def _why(tmp_path: Path, held: tuple[str, ...], name: str) -> str | None:
    folder, why = kit_folder(_model(name), _folder(tmp_path, *held))
    assert (folder is None) == (why is not None)
    assert folder is None or os.path.isabs(folder)
    return why


def test_the_names_the_kit_loads_are_those_of_its_loader() -> None:
    """Kit 1.2.0, ``services/model_loader.py``."""
    assert LOADED_NAMES == ("model.safetensors", "pytorch_model.bin")


@pytest.mark.parametrize(
    ("held", "name", "why"),
    [
        (("model.safetensors",), "model.safetensors", None),
        (("pytorch_model.bin",), "pytorch_model.bin", None),
        (("weights.safetensors",), "weights.safetensors", None),
        (
            ("model.safetensors", "other-unrelated.safetensors", "model.onnx"),
            "model.safetensors",
            None,
        ),
        (
            ("model.safetensors", "other-unrelated.safetensors"),
            "other-unrelated.safetensors",
            "the kit is given the directory and loads model.safetensors of it, "
            "not this file",
        ),
        (
            ("pytorch_model.bin", "training_args.bin"),
            "training_args.bin",
            "the kit is given the directory and loads pytorch_model.bin of it, "
            "not this file",
        ),
        (("a.safetensors", "b.safetensors"), "a.safetensors", _SEVERAL),
        (("a.safetensors", "b.pt"), "a.safetensors", _SEVERAL),
        (("model.safetensors", "pytorch_model.bin"), "model.safetensors", _SEVERAL),
        (("model.safetensors", "pytorch_model.bin"), "pytorch_model.bin", _SEVERAL),
        (
            ("model.safetensors", "model.safetensors.index.json", "s.safetensors"),
            "model.safetensors",
            _SEVERAL,
        ),
        (
            ("model.safetensors.index.json", "shard-1.safetensors"),
            "shard-1.safetensors",
            None,
        ),
        (
            ("pytorch_model.bin.index.json", "p-1.bin", "p-2.bin"),
            "p-1.bin",
            _SEVERAL,
        ),
        (("a.safetensors", "notes.txt", "model.onnx"), "a.safetensors", None),
        (("a.safetensors", "training_args.BIN"), "a.safetensors", _SEVERAL),
        (("a.safetensors", "b.PTH"), "a.safetensors", _SEVERAL),
    ],
    ids=[
        "one-file",
        "one-bin",
        "one-file-of-another-name",
        "primary-with-others",
        "beside-the-loaded-file",
        "beside-the-loaded-bin",
        "two-unrelated-files",
        "two-formats",
        "both-names-first",
        "both-names-second",
        "name-and-index",
        "index-one-shard",
        "index-two-shards",
        "other-formats-do-not-count",
        "any-bin-counts",
        "suffix-in-any-case",
    ],
)
def test_a_run_is_of_the_file_the_kit_loads_or_of_none(
    tmp_path: Path, held: tuple[str, ...], name: str, why: str | None
) -> None:
    assert _why(tmp_path, held, name) == why


def test_only_one_of_the_two_names_tells_when_only_one_is_there(
    tmp_path: Path,
) -> None:
    """``A and B`` of the rule, each failing alone: one name and no index
    tells; one name with an index does not; no name does not."""
    one = ("model.safetensors", "x.safetensors")
    assert _why(tmp_path / "a", one, "model.safetensors") is None
    indexed = (*one, "pytorch_model.bin.index.json")
    assert _why(tmp_path / "b", indexed, "model.safetensors") == _SEVERAL
    none = ("x.safetensors", "y.safetensors")
    assert _why(tmp_path / "c", none, "x.safetensors") == _SEVERAL


def test_a_directory_that_cannot_be_listed_is_not_scanned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(_path: str) -> None:
        raise PermissionError(13, "Permission denied")

    folder = _folder(tmp_path, "a.safetensors")
    # The module's own name: os.scandir is every thread's.
    monkeypatch.setattr(_kit_folder, "scandir", refuse)
    assert kit_folder(_model("a.safetensors"), folder) == (
        None,
        "its directory cannot be listed, so the file the kit loads cannot be told",
    )


def _enriched(
    tmp_path: Path, kit_dir: Path, held: tuple[str, ...]
) -> dict[str, AiModelMetadata]:
    """Each weight file of a folder holding *held*, enriched with one
    runner of a fake kit that confirms ``gpt2``."""
    folder = _folder(tmp_path, *held)
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir)), offline=False
    )
    enricher = ProvenanceKitEnricher(runner)
    models = {name: _model(name) for name in held}
    for model in models.values():
        enricher.enrich(model, model_dir=folder)
    return models


def _not_scanned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "provenance-scan-no-effect"
    ]


def test_one_file_is_scanned_and_claimed(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    models = _enriched(tmp_path, kit_dir, ("model.safetensors",))
    assert len(kit_record(kit_dir)) == 1 and not _not_scanned(caplog)
    assert MATCH_FIELD in models["model.safetensors"].provenance


def test_a_folder_scan_is_claimed_of_the_loaded_file_only(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The primary with another weight file and another serialisation
    beside it: one run, its claims on ``model.safetensors`` alone, each
    naming that file as its source; each other file is said not scanned,
    and gets no claim and no outcome."""
    held = ("model.safetensors", "other-unrelated.safetensors", "model.onnx")
    models = _enriched(tmp_path, kit_dir, held)
    assert len(kit_record(kit_dir)) == 1
    claimed = {name for name, model in models.items() if model.provenance}
    assert claimed == {"model.safetensors"}
    entry = models["model.safetensors"].provenance[MATCH_FIELD]
    assert isinstance(entry, ClaimEntry)
    assert {c.source.label for c in entry.claims if c.source} == {"model.safetensors"}
    assert all(
        c.source and c.source.kind == cm.KIND_ARTIFACT_CONTENT for c in entry.claims
    )
    for name in held[1:]:
        assert not models[name].source_outcome and not models[name].weight_matches
    assert _not_scanned(caplog) == [
        "FILE=ft/other-unrelated.safetensors: not scanned with provenancekit: "
        "the kit is given the directory and loads model.safetensors of it, not "
        "this file",
        "FILE=ft/model.onnx: not scanned with provenancekit: the kit reads "
        "safetensors and PyTorch weights only, not onnx",
    ]


def test_two_unrelated_files_are_not_scanned_and_get_no_claim(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No name tells which the kit loads: no run, no claim, no outcome, and
    one coded ``WARNING:`` per file saying why."""
    held = ("a.safetensors", "b.safetensors")
    models = _enriched(tmp_path, kit_dir, held)
    assert kit_record(kit_dir) == []
    for model in models.values():
        assert not model.provenance and not model.source_outcome
    assert _not_scanned(caplog) == [
        f"FILE=ft/{name}: not scanned with provenancekit: {_SEVERAL}" for name in held
    ]
    assert all(r.levelname == "WARNING" for r in caplog.records)
