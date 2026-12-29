# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A run of a folder holding several weights the Model Provenance Kit
loads (``model.safetensors`` and ``pytorch_model.bin``) is kept only when
the kit's own record of what it loaded, in the run's cache directory,
shows the file the run is of: the record read on a fake cache directory,
and the runs of a fake kit that writes one. No real kit runs.

See also: :mod:`tests.enrich.provenance_kit.test_kit_folder` (the file a
run is of).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
import logging
import os
from pathlib import Path

import pytest

from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import (
    MATCH_FIELD,
    ProvenanceKitEnricher,
    _kit_loaded,
    _runner,
)
from pitloom.enrich.provenance_kit._kit_folder import (
    KIT_ORDER,
    LOAD_SOURCES,
    LOADED_NAMES,
    expected_load,
    json_within,
)
from pitloom.enrich.provenance_kit._kit_loaded import (
    CACHE_ENTRY_CAP,
    CACHE_ENTRY_MAX_BYTES,
    NO_RECORD,
    OTHER,
    STREAMED,
    UNKNOWN,
    UNSUPPORTED,
    entry_name,
    unattributed,
)
from pitloom.enrich.provenance_kit._runner import KitRunner
from pitloom.messages.files import Cap, over_cap_of
from tests._fake_kit import kit_record, write_fake_kit
from tests._provenance_kit import make_hf_folder
from tests._provenance_kit import scanned_model as _model

pytestmark = pytest.mark.platform  # paths, processes

_FOLDER = os.path.join(os.sep, "models", "ft")
_SHOWN = "ft/model.safetensors"
_ST = "safetensors"
_BIN = OTHER.format(loaded="the PyTorch weights (pytorch_model.bin or its index)")
_AUTO = OTHER.format(loaded="the weights transformers' AutoModel chose")
_SHARDS = OTHER.format(loaded="the shards of model.safetensors.index.json")


_NAME = entry_name(_FOLDER)


def _entry(cache: Path, name: str, data: object) -> None:
    cache.mkdir(exist_ok=True)
    (cache / name).write_bytes(json.dumps(data).encode())


def _loader(source: str, strategy: str = "full") -> dict[str, object]:
    return {"model_id": _FOLDER, "ws_loader": {"strategy": strategy, "source": source}}


def test_the_order_and_sources_are_kit_1_2_0_s() -> None:
    """``load_state_dict``: model.safetensors, then the safetensors
    index, then the PyTorch index before pytorch_model.bin."""
    assert sorted(KIT_ORDER) == sorted(LOADED_NAMES)
    assert KIT_ORDER[2:] == ("pytorch_model.bin.index.json", "pytorch_model.bin")
    assert [LOAD_SOURCES[name] for name in KIT_ORDER] == [
        "safetensors",
        "safetensors_sharded",
        "pytorch_bin_raw",
        "pytorch_bin_raw",
    ]


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["model.safetensors"], None),
        (["pytorch_model.bin", "model.safetensors"], "safetensors"),
        (["pytorch_model.bin", "model.safetensors.index.json"], "safetensors_sharded"),
        (["pytorch_model.bin", "pytorch_model.bin.index.json"], "pytorch_bin_raw"),
    ],
    ids=["one", "both", "index-and-bin", "bin-and-index"],
)
def test_a_check_is_asked_only_of_several(
    tmp_path: Path, names: list[str], expected: str | None
) -> None:
    for name in names:
        (tmp_path / name).write_bytes(b"x")
    assert expected_load(str(tmp_path)) == expected


def test_an_unlistable_folder_asks_no_check(tmp_path: Path) -> None:
    assert expected_load(str(tmp_path / "gone")) is None


@pytest.mark.parametrize(
    ("entries", "why"),
    [
        ({_NAME: _loader(_ST)}, None),
        ({_NAME: _loader("pytorch_bin_raw")}, _BIN),
        ({_NAME: _loader("automodel_causal")}, _AUTO),
        ({_NAME: _loader("automodel_auto")}, _AUTO),
        ({_NAME: _loader("safetensors_sharded")}, _SHARDS),
        ({_NAME: _loader("too_large_for_full_load", "streaming")}, STREAMED),
        ({_NAME: _loader(_ST, "failed")}, UNKNOWN),
        ({_NAME: _loader("\x1b[31mevil")}, UNKNOWN),
        ({}, NO_RECORD),
        ({_NAME: {"model_id": "/other", "ws_loader": {}}}, NO_RECORD),
        ({_NAME: {"model_id": _FOLDER, "ws_loader": None}}, NO_RECORD),
        ({_NAME: {"model_id": _FOLDER, "ws_loader": {"source": 1}}}, NO_RECORD),
        ({_NAME: {"model_id": 1}}, NO_RECORD),
        ({_NAME: [1]}, NO_RECORD),
        ({"a.json": _loader(_ST)}, NO_RECORD),
    ],
    ids=[
        "the-first",
        "fell-back-to-bin",
        "automodel-causal",
        "automodel-auto",
        "sharded",
        "streamed",
        "unknown-strategy",
        "unknown-source",
        "no-entry",
        "other-model",
        "no-loader",
        "source-no-string",
        "model-id-no-string",
        "no-object",
        "no-such-name",
    ],
)
def test_the_record_ties_a_run_to_its_file_or_says_why_not(
    tmp_path: Path, entries: dict[str, object], why: str | None
) -> None:
    cache = tmp_path / "cache"
    cache.mkdir()
    for name, data in entries.items():
        _entry(cache, name, data)
    assert unattributed(str(cache), _FOLDER, _ST, _SHOWN, supported=True) == why


def test_a_broken_entry_and_an_unlistable_cache_cannot_tell(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Not read, and no over-cap line: the entry is within the cap."""
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / _NAME).write_bytes(b"{not json")
    with caplog.at_level(logging.WARNING):
        assert unattributed(str(cache), _FOLDER, _ST, _SHOWN, supported=True) == (
            NO_RECORD
        )
    assert not caplog.records
    gone = str(tmp_path / "gone")
    assert unattributed(gone, _FOLDER, _ST, _SHOWN, supported=True) == NO_RECORD


def test_an_unsupported_kit_s_record_is_not_read(tmp_path: Path) -> None:
    _entry(tmp_path / "cache", _NAME, _loader(_ST))
    assert unattributed(
        str(tmp_path / "cache"), _FOLDER, _ST, _SHOWN, supported=False
    ) == (UNSUPPORTED)


def test_the_reads_are_bounded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """An entry over the cap is not read, said once per read through the
    shared over-cap line, and no entry but the folder's is opened."""
    cache = tmp_path / "cache"
    _entry(cache, _NAME, _loader(_ST))
    with caplog.at_level(logging.WARNING):
        assert unattributed(str(cache), _FOLDER, _ST, _SHOWN, supported=True) is None
    assert not caplog.records  # within the cap: nothing said
    entry = (cache / _NAME).stat().st_size
    small = dataclasses.replace(CACHE_ENTRY_CAP, limit=entry - 1)
    assert CACHE_ENTRY_CAP.limit == CACHE_ENTRY_MAX_BYTES > entry
    monkeypatch.setattr(_kit_loaded, "CACHE_ENTRY_CAP", small)
    with caplog.at_level(logging.WARNING):
        assert unattributed(str(cache), _FOLDER, _ST, _SHOWN, supported=True) == (
            NO_RECORD
        )
    over = [r for r in caplog.records if over_cap_of(r) is not None]
    assert [over_cap_of(r) for r in over] == [(small, "not read")]
    assert over[0].getMessage() == (
        f"RUN={_SHOWN}: larger than the {entry - 1}-byte provenance-kit-record "
        "cap; not read"
    )
    monkeypatch.setattr(_kit_loaded, "CACHE_ENTRY_CAP", Cap(entry, "byte", "x"))
    caplog.clear()
    with caplog.at_level(logging.WARNING):  # exactly at the cap: read
        assert unattributed(str(cache), _FOLDER, _ST, _SHOWN, supported=True) is None
    assert not caplog.records


def test_an_entry_of_another_name_is_not_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The base model's entry (a compare keeps one) and any other file is
    never read, so a large one costs nothing and is not said over the
    cap."""
    cache = tmp_path / "cache"
    _entry(cache, _NAME, _loader(_ST))
    _entry(cache, entry_name("distilbert/distilgpt2"), {"pad": "x" * 200})
    (cache / "huge.json").write_bytes(b" " * 200)
    monkeypatch.setattr(_kit_loaded, "CACHE_ENTRY_CAP", Cap(100, "byte", "x"))
    opened: list[str] = []
    real = json_within

    def spy(path: str, cap: int) -> object:
        opened.append(os.path.basename(path))
        return real(path, cap)

    monkeypatch.setattr(_kit_loaded, "json_within", spy)
    with caplog.at_level(logging.WARNING):
        assert unattributed(str(cache), _FOLDER, _ST, _SHOWN, supported=True) is None
    assert opened == [_NAME] and not caplog.records


def test_the_entry_is_named_as_kit_1_2_0_names_it() -> None:
    """``services/cache.py``: stripped, ``/`` and a backslash as ``__``."""
    assert entry_name(" /m/a\\b ") == "__m__a__b.json"


def _both(dest: Path) -> Path:
    folder = make_hf_folder(dest)
    (folder / "pytorch_model.bin").write_bytes(b"pt")
    return folder


@pytest.mark.parametrize(
    ("loader", "kept"),
    [
        ({"strategy": "full", "source": "safetensors"}, True),
        ({"strategy": "full", "source": "pytorch_bin_raw"}, False),
        ({"strategy": "streaming", "source": "too_large_for_full_load"}, False),
        (None, False),
    ],
    ids=["the-safetensors", "the-bin", "streamed", "no-record"],
)
def test_a_folder_with_both_files_is_scanned_and_kept_only_as_loaded(
    tmp_path: Path,
    kit_dir: Path,
    caplog: pytest.LogCaptureFixture,
    loader: object,
    kept: bool,
) -> None:
    """Both runs are checked; a scan not tied to the file gives no claim, no
    outcome, one coded line, and no compare (it would not be tied
    either), said not compared."""
    caplog.set_level(logging.INFO, logger="pitloom")
    kit = write_fake_kit(kit_dir, loader=loader)
    runner = KitRunner.create(ProvenanceScanOptions(command=kit), offline=False)
    model = _model("distilbert/distilgpt2")
    ProvenanceKitEnricher(runner).enrich(model, model_dir=_both(tmp_path / "ft"))
    runs = [r["argv"][0] for r in kit_record(kit_dir)]
    assert runs == (["scan", "compare"] if kept else ["scan"])
    assert (MATCH_FIELD in model.provenance) == kept and not model.source_outcome
    said = [m for m in caplog.messages if "not compared with declared base" in m]
    assert len(said) == (0 if kept else 1)
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "base-model-ambiguous"
        and "cannot tell that provenancekit loaded" in r.getMessage()
    ]
    assert len(lines) == (0 if kept else 1)
    assert all(m.startswith("FILE=ft/model.safetensors: ") for m in lines)
    assert [m.rsplit("(", 1)[-1] for m in lines] == [
        f"provenancekit {kind}); that run's findings not recorded"
        for kind in ([] if kept else ["scan"])
    ]


def test_a_folder_with_one_file_needs_no_record(tmp_path: Path, kit_dir: Path) -> None:
    """The rule as before: one of the names, no record read (the fake
    writes none)."""
    kit = write_fake_kit(kit_dir)
    runner = KitRunner.create(ProvenanceScanOptions(command=kit), offline=False)
    model = _model()
    ProvenanceKitEnricher(runner).enrich(
        model, model_dir=make_hf_folder(tmp_path / "ft")
    )
    assert model.provenance


@pytest.mark.parametrize("scenario", ["fail", "garbage"])
def test_a_failed_run_reads_no_record(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
) -> None:
    """A run that gave no report is its failure, whatever the kit's record
    says: the record is not read."""
    read: list[str] = []

    def spy(cache: str, *_args: object, **_kwargs: object) -> None:
        read.append(cache)

    monkeypatch.setattr(_runner, "unattributed", spy)
    kit = write_fake_kit(kit_dir, scenario)
    runner = KitRunner.create(ProvenanceScanOptions(command=kit), offline=False)
    results = runner.results_for(
        _model("distilbert/distilgpt2"), _both(tmp_path / "ft")
    )
    assert [r.kind for r in results] == ["scan", "compare"]
    assert all(r.failure is not None for r in results) and not read


def test_a_compare_not_tied_to_the_file_is_not_said_compared_offline(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The offline ``INFO:`` that the declared base model was compared
    follows a compare whose findings are kept, not one dropped as not tied
    to the file."""
    caplog.set_level(logging.INFO, logger="pitloom")
    told = iter([None, NO_RECORD])
    monkeypatch.setattr(_runner, "unattributed", lambda *_a, **_k: next(told))
    kit = write_fake_kit(kit_dir)
    runner = KitRunner.create(ProvenanceScanOptions(command=kit), offline=True)
    results = runner.results_for(
        _model("distilbert/distilgpt2"), _both(tmp_path / "ft")
    )
    assert [(r.kind, r.unattributed) for r in results] == [
        ("scan", None),
        ("compare", NO_RECORD),
    ]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert "provenance-scan-no-effect/offline" not in codes
