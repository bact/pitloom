# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``compare`` of the Model Provenance Kit runs only with a base model
already in the local Hugging Face cache, and with the Hub offline: the
cache check (:mod:`pitloom.enrich.provenance_kit._kit_cache`) on a fake
cache layout, and the runs it lets start. The kit is a fake
(:mod:`tests._fake_kit`); nothing is downloaded.

See also: :mod:`tests.enrich.provenance_kit.test_runner` (the runs) and
:mod:`tests.enrich.provenance_kit.test_enricher_outcomes` (the outcome a
compare not run leaves).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import _kit_cache
from pitloom.enrich.provenance_kit._kit_cache import (
    WEIGHT_NAMES,
    hub_cache_dir,
    not_cached,
)
from pitloom.enrich.provenance_kit._runner import NOT_RUN_NOT_CACHED, KitRunner
from tests._fake_kit import KIT_TOKEN, kit_record, write_fake_kit
from tests._provenance_kit import make_hf_folder
from tests._provenance_kit import scanned_model as _model
from tests._symlink import CAN_SYMLINK

from .conftest import cache_base

pytestmark = pytest.mark.platform  # paths, processes, an environment

_BASE = "distilbert/distilgpt2"
_HOME = os.path.join(os.sep, "h")


def _runner_of(kit: Path, *, offline: bool = False) -> KitRunner:
    return KitRunner.create(ProvenanceScanOptions(command=kit), offline=offline)


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            {"HF_HUB_CACHE": _HOME, "HUGGINGFACE_HUB_CACHE": "b", "HF_HOME": "c"},
            (_HOME,),
        ),
        ({"HUGGINGFACE_HUB_CACHE": _HOME, "HF_HOME": "c"}, (_HOME,)),
        ({"HF_HOME": _HOME, "XDG_CACHE_HOME": "x"}, (_HOME, "hub")),
        ({"XDG_CACHE_HOME": _HOME}, (_HOME, "huggingface", "hub")),
        ({"HF_HOME": ""}, ("", "hub")),
    ],
    ids=["hub-cache", "old-name", "hf-home", "xdg", "blank-home"],
)
def test_the_cache_is_the_one_huggingface_hub_reads(
    given: dict[str, str], expected: tuple[str, ...]
) -> None:
    assert hub_cache_dir(given) == os.path.join(*expected)


def test_the_default_cache_is_under_the_home_directory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HOME", _HOME)
    monkeypatch.setenv("USERPROFILE", _HOME)
    assert hub_cache_dir({}) == os.path.join(_HOME, ".cache", "huggingface", "hub")


@pytest.mark.parametrize("weights", WEIGHT_NAMES)
def test_a_snapshot_of_main_with_weights_is_cached(
    tmp_path: Path, weights: str
) -> None:
    cache_base(tmp_path, _BASE, weights)
    assert not not_cached(_BASE, {"HF_HUB_CACHE": str(tmp_path)})


@pytest.mark.parametrize(
    ("layout", "absent"),
    [
        ("none", True),
        ("other-weights", True),
        ("no-snapshot", True),
        ("ref-not-a-commit", False),
        ("ref-a-directory", False),
    ],
    ids=["none", "other-weights", "no-snapshot", "bad-ref", "ref-dir"],
)
def test_what_is_known_absent_and_what_cannot_be_told(
    tmp_path: Path, layout: str, absent: bool
) -> None:
    """Absent only when the cache shows it; a ref that is no commit cannot
    tell (the compare runs offline, and the kit decides)."""
    if layout == "other-weights":
        cache_base(tmp_path, _BASE, "weights.gguf")
    elif layout == "no-snapshot":
        cache_base(tmp_path, _BASE, ref="f" * 40)
    elif layout == "ref-not-a-commit":
        cache_base(tmp_path, _BASE, ref="main\n")
    elif layout == "ref-a-directory":
        (tmp_path / "models--distilbert--distilgpt2" / "refs" / "main").mkdir(
            parents=True
        )
    assert not_cached(_BASE, {"HF_HUB_CACHE": str(tmp_path)}) == absent


def test_an_unreadable_ref_cannot_tell(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache_base(tmp_path, _BASE)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise PermissionError("refused")

    monkeypatch.setattr(Path, "open", refuse)
    assert not not_cached(_BASE, {"HF_HUB_CACHE": str(tmp_path)})


def test_a_relative_cache_is_empty_for_the_kit(tmp_path: Path) -> None:
    """The kit runs in an empty directory of its own: a relative cache
    names nothing there, whatever Pitloom's working directory holds."""
    assert not_cached(_BASE, {"HF_HUB_CACHE": "rel"})
    assert not_cached(_BASE, {"HF_HOME": ""})
    assert _kit_cache.hub_cache_dir({"HF_HUB_CACHE": str(tmp_path)}) == str(tmp_path)


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
def test_a_dangling_link_to_a_blob_is_not_cached(tmp_path: Path) -> None:
    snapshot = cache_base(tmp_path, _BASE, "config.json")
    (snapshot / "model.safetensors").symlink_to(tmp_path / "blobs" / "gone")
    assert not_cached(_BASE, {"HF_HUB_CACHE": str(tmp_path)})


@pytest.mark.parametrize("offline", [False, True], ids=["online", "offline"])
def test_a_base_not_cached_is_not_compared_and_said_once_per_model(
    tmp_path: Path,
    kit_dir: Path,
    hub_cache: Path,
    caplog: pytest.LogCaptureFixture,
    offline: bool,
) -> None:
    """Offline or not: no compare, and no line says one ran offline."""
    caplog.set_level(logging.INFO, logger="pitloom")
    runner = _runner_of(write_fake_kit(kit_dir), offline=offline)
    results = runner.results_for(_model(_BASE), make_hf_folder(tmp_path / "ft"))
    assert [r["argv"][0] for r in kit_record(kit_dir)] == ["scan"]
    assert [(r.kind, r.base, r.not_run) for r in results] == [
        ("scan", None, None),
        ("compare", _BASE, NOT_RUN_NOT_CACHED.format(base=_BASE)),
    ]
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "provenance-scan-no-effect"
    ]
    assert lines == [
        f"FILE=ft/model.safetensors: not compared with declared base model {_BASE} "
        "by provenancekit: not in the local Hugging Face cache, and a compare "
        f"does not download it; download it first (hf download {_BASE}) to "
        "compare with it"
    ]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert "provenance-scan-no-effect/offline" not in codes
    assert not hub_cache.exists()  # nothing made, nothing fetched


def test_a_cached_base_is_compared_with_the_hub_offline(
    tmp_path: Path,
    kit_dir: Path,
    hub_cache: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The compare's environment is an offline one (no token either), the
    scan's is not; the cache's location is passed on as set."""
    monkeypatch.setenv("HF_TOKEN", KIT_TOKEN)
    cache_base(hub_cache, _BASE)
    runner = _runner_of(write_fake_kit(kit_dir))
    results = runner.results_for(_model(_BASE), make_hf_folder(tmp_path / "ft"))
    scan, compare = kit_record(kit_dir)
    assert compare["argv"][0] == "compare" and compare["argv"][6:] == [_BASE]
    assert all(r.not_run is None and r.failure is None for r in results)
    switches = (
        "HF_HUB_OFFLINE",
        "TRANSFORMERS_OFFLINE",
        "HF_HUB_DISABLE_IMPLICIT_TOKEN",
    )
    assert [compare["env"].get(name) for name in switches] == ["1", "1", "1"]
    assert "HF_TOKEN" not in compare["env"]
    assert compare["env"]["HF_HUB_CACHE"] == str(hub_cache)
    assert "HF_HUB_OFFLINE" not in scan["env"] and scan["env"]["HF_TOKEN"] == KIT_TOKEN
    assert not [m for m in caplog.messages if "not compared" in m]


def test_a_scan_of_no_weight_signals_looks_at_no_cache(
    tmp_path: Path,
    kit_dir: Path,
    hub_cache: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No compare would run: no line says the base is not cached."""
    del hub_cache
    runner = _runner_of(write_fake_kit(kit_dir, "noweights"))
    results = runner.results_for(_model(_BASE), make_hf_folder(tmp_path / "ft"))
    assert [r.kind for r in results] == ["scan"]
    assert not [m for m in caplog.messages if "Hugging Face cache" in m]
