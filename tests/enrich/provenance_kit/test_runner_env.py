# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a run of the Model Provenance Kit is given beside its arguments:
an environment that is an allow-list (the token only for a Hub Pitloom
itself would ask, the kit's database as an absolute path), and no standard
input. The kit is a fake (:mod:`tests._fake_kit`).

See also: :mod:`tests.enrich.provenance_kit.test_runner` (the runs).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path

import pytest

from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit._kit_env import kit_environment
from pitloom.enrich.provenance_kit._runner import KitRunner
from tests._fake_kit import KIT_TOKEN, kit_record, write_fake_kit
from tests._provenance_kit import make_hf_folder
from tests._provenance_kit import scanned_model as _model

pytestmark = pytest.mark.platform  # processes, paths, an environment

_BASE = "distilbert/distilgpt2"
_OFFLINE_CODE = "provenance-scan-no-effect/offline"


def _runner_of(kit: Path, *, offline: bool = False) -> KitRunner:
    return KitRunner.create(ProvenanceScanOptions(command=kit), offline=offline)


def test_the_environment_is_an_allow_list(
    tmp_path: Path, kit_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    for name, value in {
        "PITLOOM_CANARY": "x",
        "PYTHONPATH": str(tmp_path),
        "PROVENANCEKIT_TRUST_REMOTE_CODE": "true",
        "PROVENANCEKIT_SCAN_TOP_K": "9",
        "PROVENANCEKIT_DB_ROOT": str(tmp_path / "db"),
        "HF_HOME": str(tmp_path / "hf"),
        "HF_TOKEN": KIT_TOKEN,
        "HTTPS_PROXY": "http://proxy.invalid:3128",
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("HF_ENDPOINT", raising=False)
    _runner_of(write_fake_kit(kit_dir)).results_for(_model(), folder)
    (run,) = kit_record(kit_dir)
    env = run["env"]
    for absent in ("PITLOOM_CANARY", "PYTHONPATH", "PROVENANCEKIT_SCAN_TOP_K"):
        assert absent not in env
    assert env["PROVENANCEKIT_TRUST_REMOTE_CODE"] == "false"
    assert env["PROVENANCEKIT_DB_ROOT"] == str(tmp_path / "db")
    assert run["stdin"] == ""
    assert env["HF_HOME"] == str(tmp_path / "hf")
    assert env["HF_TOKEN"] == KIT_TOKEN  # the default Hub: as the Hub route
    assert env["HTTPS_PROXY"] == "http://proxy.invalid:3128"
    assert "HF_HUB_OFFLINE" not in env and env["NO_COLOR"] == "1"
    assert Path(env["TMPDIR"]).name == "tmp"


@pytest.mark.parametrize(
    ("endpoint", "offline", "passed"),
    [
        ("https://hub.example.invalid", False, True),
        ("http://hub.example.invalid", False, False),
        ("https://user:s3cret@hub.example.invalid", False, False),
        ("", False, False),
        (None, True, False),
    ],
    ids=["another-hub", "plain-http", "userinfo", "empty", "offline"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_token_goes_to_a_hub_pitloom_itself_would_ask(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    endpoint: str | None,
    offline: bool,
    passed: bool,
) -> None:
    """As Pitloom's own Hub route: the token to an accepted HF_ENDPOINT (an
    https URL, no credentials), never to one it refuses (then not passed
    on, and the kit offline), never offline."""
    folder = make_hf_folder(tmp_path / "ft")
    monkeypatch.setenv("HF_TOKEN", KIT_TOKEN)
    if endpoint is None:
        monkeypatch.delenv("HF_ENDPOINT", raising=False)
    else:
        monkeypatch.setenv("HF_ENDPOINT", endpoint)
    _runner_of(write_fake_kit(kit_dir), offline=offline).results_for(_model(), folder)
    (run,) = kit_record(kit_dir)
    env = run["env"]
    assert ("HF_TOKEN" in env) == passed
    assert env.get("HF_ENDPOINT") == (endpoint if passed else None)
    kit_offline = ("1", "1", "1")
    assert (
        env.get("HF_HUB_OFFLINE"),
        env.get("TRANSFORMERS_OFFLINE"),
        env.get("HF_HUB_DISABLE_IMPLICIT_TOKEN"),
    ) == ((None, None, None) if passed else kit_offline)


@pytest.mark.parametrize("offline", [False, True], ids=["online", "offline"])
@pytest.mark.parametrize(
    "endpoint",
    ["http://hub.example.invalid", "https://user:s3cret@hub.example.invalid", " "],
    ids=["plain-http", "userinfo", "blank"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_refused_endpoint_compares_with_no_hub_id(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    endpoint: str,
    offline: bool,
) -> None:
    """Said once per runner (url-unsafe/hf-endpoint; a blank one is no URL
    to show, and offline Pitloom asks no Hub), and once per model through
    the not-compared line, offline too (a cached base model is not
    compared); the scan still runs, offline."""
    monkeypatch.setenv("HF_ENDPOINT", endpoint)
    runner = _runner_of(write_fake_kit(kit_dir), offline=offline)
    for name in ("ft", "ft2"):
        runner.results_for(_model(_BASE), make_hf_folder(tmp_path / name))
    assert [r["argv"][0] for r in kit_record(kit_dir)] == ["scan", "scan"]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    said_url = endpoint.strip() and not offline
    assert codes.count("url-unsafe/hf-endpoint") == (1 if said_url else 0)
    assert _OFFLINE_CODE not in codes
    said = [m for m in caplog.messages if "not compared with declared base" in m]
    assert len(said) == 2
    assert all("HF_ENDPOINT is not used (" in m and _BASE in m for m in said)
    assert all("s3cret" not in m for m in caplog.messages)


def test_offline_compares_a_cached_base_and_says_so_once(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Offline, a compare with a cached base model runs (owner ruling
    2026-12-21: it makes no network call), with the Hub offline and no
    token, said by one coded ``INFO:``; online it is not said."""
    caplog.set_level(logging.INFO, logger="pitloom")
    monkeypatch.setenv("HF_TOKEN", KIT_TOKEN)
    monkeypatch.delenv("HF_ENDPOINT", raising=False)
    runner = _runner_of(write_fake_kit(kit_dir), offline=True)
    results = runner.results_for(_model(_BASE), make_hf_folder(tmp_path / "ft"))
    runs = kit_record(kit_dir)
    assert [r["argv"][0] for r in runs] == ["scan", "compare"]
    assert runs[1]["argv"][6:] == [_BASE]
    assert [(r.kind, r.failure, r.not_run) for r in results] == [
        ("scan", None, None),
        ("compare", None, None),
    ]
    for run in runs:
        assert run["env"]["HF_HUB_OFFLINE"] == "1" and "HF_TOKEN" not in run["env"]
    said = [
        (r.levelname, r.getMessage())
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == _OFFLINE_CODE
    ]
    assert said == [
        (
            "INFO",
            "FILE=ft/model.safetensors: offline mode is on, and a compare from "
            "the local Hugging Face cache makes no network request; compared "
            f"with declared base model {_BASE} by provenancekit",
        )
    ]
    assert not [m for m in caplog.messages if "not compared" in m]
    said_at = [i for i, r in enumerate(caplog.records) if r.getMessage() == said[0][1]]
    started = [i for i, m in enumerate(caplog.messages) if " compare --json " in m]
    assert len(started) == 1 and said_at[0] > started[0]  # after the run
    caplog.clear()
    online = _runner_of(write_fake_kit(tmp_path / "kit2"))
    online.results_for(_model(_BASE), make_hf_folder(tmp_path / "ft2"))
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert _OFFLINE_CODE not in codes


def test_offline_a_compare_that_fails_is_not_said_compared(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A compare that gives no report says so in its own line
    (``provenance-scan-unusable``), never that it compared."""
    caplog.set_level(logging.INFO, logger="pitloom")
    monkeypatch.delenv("HF_ENDPOINT", raising=False)
    kit = write_fake_kit(kit_dir, compare="absent.json")  # the compare exits 1
    results = _runner_of(kit, offline=True).results_for(
        _model(_BASE), make_hf_folder(tmp_path / "ft")
    )
    assert [r["argv"][0] for r in kit_record(kit_dir)] == ["scan", "compare"]
    assert results[1].kind == "compare" and results[1].failure is not None
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert _OFFLINE_CODE not in codes
    assert "provenance-scan-unusable" in codes


def test_the_kit_gets_no_standard_input(tmp_path: Path, kit_dir: Path) -> None:
    """Whatever this process's standard input holds, the kit reads none of
    it: its own is the null device. The descriptor is swapped for a pipe
    holding text, so an inherited one would be read."""
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir))
    read_end, write_end = os.pipe()
    os.write(write_end, b"typed")
    os.close(write_end)
    saved = os.dup(0)
    os.dup2(read_end, 0)
    try:
        runner.results_for(_model(), folder)
    finally:
        os.dup2(saved, 0)
        os.close(saved)
        os.close(read_end)
    (run,) = kit_record(kit_dir)
    assert run["stdin"] == ""


@pytest.mark.parametrize("value", ["", "  "], ids=["empty", "blank"])
def test_a_blank_database_root_is_not_passed(
    tmp_path: Path, kit_dir: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    """Blank names no database: the kit is given none (it would read ``.``,
    its working directory), and Pitloom identifies the kit's own."""
    monkeypatch.setenv("PROVENANCEKIT_DB_ROOT", value)
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir))
    runner.results_for(_model(), folder)
    (run,) = kit_record(kit_dir)
    assert "PROVENANCEKIT_DB_ROOT" not in run["env"]
    assert runner.reference is None


def test_a_relative_database_root_is_the_one_the_kit_is_given(
    tmp_path: Path, kit_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The kit runs in a working directory of its own: a relative root is
    passed as the absolute path of the directory Pitloom reads the
    reference set's identity from, so ``Reference`` names the database the
    kit used."""
    database = tmp_path / "cwd" / "reldb"
    (database / "catalog").mkdir(parents=True)
    (database / "catalog" / "manifest.json").write_bytes(b"{}")
    monkeypatch.chdir(tmp_path / "cwd")
    monkeypatch.setenv("PROVENANCEKIT_DB_ROOT", "reldb")
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir))
    runner.results_for(_model(), folder)
    (run,) = kit_record(kit_dir)
    passed = run["env"]["PROVENANCEKIT_DB_ROOT"]
    assert os.path.isabs(passed) and os.path.samefile(passed, database)
    assert Path(run["cwd"]).name == "work"  # where "reldb" names nothing
    assert runner.reference == "catalog sha256:" + hashlib.sha256(b"{}").hexdigest()


def test_every_other_variable_is_passed_as_set_a_blank_one_too() -> None:
    env = kit_environment("t", offline=True, source={"HF_HOME": "", "LANG": " "})
    assert (env["HF_HOME"], env["LANG"]) == ("", " ")
