# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Running the Model Provenance Kit (``--provenance-scan``): what is
started, with which arguments and environment, what is refused before
anything starts, and how each failure of a run is bounded and said. The kit
is a fake (:mod:`tests._fake_kit`); no test reaches a real host.

See also: :mod:`tests.enrich.provenance_kit.test_runner_env` (the
environment and the standard input a run gets),
:mod:`tests.enrich.provenance_kit.test_kit_folder` (which model of a
folder a run is of), :mod:`tests.enrich.provenance_kit.test_runner_surfaces`
(every route, the SBOM), :mod:`tests.enrich.provenance_kit.test_kit_executable`
(finding the kit) and :mod:`tests.enrich.provenance_kit.test_kit_version`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import _runner
from pitloom.enrich.provenance_kit._runner import (
    FAILED_EMPTY,
    FAILED_EXIT,
    FAILED_NO_REPORT,
    FAILED_OVER_CAP,
    FAILED_TIMEOUT,
    SUBCOMMANDS,
    KitRunner,
    RunResult,
)
from tests._fake_kit import KIT_TOKEN, kit_pids, kit_record, write_fake_kit
from tests._pid import wait_pid_gone
from tests._provenance_kit import make_hf_folder
from tests._provenance_kit import scanned_model as _model
from tests._symlink import CAN_SYMLINK

from .conftest import left_behind

pytestmark = pytest.mark.platform  # processes, paths, an environment

_BASE = "distilbert/distilgpt2"
_NOT_SCANNED = ("scan", "tool-not-applicable")


def _failures(results: list[RunResult]) -> list[str | None]:
    return [result.failure for result in results]


def _runner_of(
    kit: Path, *, offline: bool = False, timeout: int | None = None
) -> KitRunner:
    return KitRunner.create(
        ProvenanceScanOptions(command=kit, timeout=timeout), offline=offline
    )


def test_the_runs_of_a_model_with_a_declared_base(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One scan and one compare, exactly these argv: --json, a private
    cache, --, an absolute folder; never --trust-remote-code, never another
    subcommand. A second model of the same folder runs nothing again."""
    caplog.set_level(logging.INFO, logger="pitloom")
    folder = make_hf_folder(tmp_path / "ft")
    kit = write_fake_kit(kit_dir)
    runner = _runner_of(kit)
    results = runner.results_for(_model(f" {_BASE} "), folder)
    again = runner.results_for(_model(_BASE), folder)
    runs = kit_record(kit_dir)
    assert [r["argv"][0] for r in runs] == ["scan", "compare"]
    assert SUBCOMMANDS == ("scan", "compare")
    for run in runs:
        argv = run["argv"]
        assert argv[1:3] == ["--json", "--cache-dir"]
        assert Path(argv[3]).name == "cache" and argv[4] == "--"
        assert os.path.isabs(argv[5]) and os.path.samefile(argv[5], folder)
        assert not any("trust" in a or "download" in a for a in argv[:5])
        assert (
            Path(run["cwd"]).name == "work"
            and Path(argv[3]).parent == Path(run["cwd"]).parent
        )
    assert [r["argv"][6:] for r in runs] == [[], [_BASE]]
    assert [(r.kind, r.base, r.failure) for r in results] == [
        ("scan", None, None),
        ("compare", _BASE, None),
    ]
    assert all(r.report is not None and r.report.kind == r.kind for r in results)
    assert [id(r) for r in again] == [id(r) for r in results]
    assert len(kit_record(kit_dir)) == 2
    assert left_behind(tmp_path) == []
    commands = [r for r in caplog.messages if r.startswith("Model Provenance Kit: $")]
    assert len(commands) == 2


@pytest.mark.parametrize(
    ("base", "passed"),
    [
        ("owner/name", "owner/name"),
        ("https://huggingface.co/owner/name", "owner/name"),
        ("owner/../name", None),
        ("-owner/name", None),
        ("--trust-remote-code", None),
        ("https://evil.example/owner/name", None),
        ("/etc/passwd", None),
        ("owner/na me", None),
        ("owner/name\nx", None),
        ("owner/\x1bname", None),
        ("C:\\models\\x", None),
    ],
    ids=[
        "hub-id",
        "hub-page",
        "dot-dot",
        "leading-dash",
        "option",
        "other-url",
        "path",
        "space",
        "newline",
        "escape",
        "windows-path",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_only_a_hub_id_is_passed_as_a_base(
    tmp_path: Path,
    kit_dir: Path,
    caplog: pytest.LogCaptureFixture,
    base: str,
    passed: str | None,
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    _runner_of(write_fake_kit(kit_dir)).results_for(_model(base), folder)
    compares = [r["argv"][6:] for r in kit_record(kit_dir) if r["argv"][0] == "compare"]
    assert compares == ([] if passed is None else [[passed]])
    refused = [m for m in caplog.messages if "not a Hugging Face model id" in m]
    assert len(refused) == (passed is None)
    assert all("\n" not in m and "\x1b" not in m for m in caplog.messages)


#: Several base models: a name, a Hub URL, another spelling of it, another
#: Hub id, a dataset id.
_BASES = [
    "Plain Name",
    f"https://huggingface.co/{_BASE}",
    _BASE.upper(),
    "org/other",
    "datasets/o/d",
]


@pytest.mark.parametrize("offline", [False, True], ids=["online", "offline"])
def test_each_base_model_not_compared_is_said_once(
    tmp_path: Path,
    kit_dir: Path,
    caplog: pytest.LogCaptureFixture,
    offline: bool,
) -> None:
    """The first base that names a Hub model is compared by its id, offline
    too (a compare reads the cache only); each other model is named once by
    the spelling its package is named by (a URL over the id it names), with
    its reason."""
    compared = [[_BASE]]
    why = "the kit compares with one base model, " + _BASE
    folder = make_hf_folder(tmp_path / "ft")
    model = _model(_BASES[0])
    model.base_models = list(_BASES)
    _runner_of(write_fake_kit(kit_dir), offline=offline).results_for(model, folder)
    compares = [r["argv"][6:] for r in kit_record(kit_dir) if r["argv"][0] == "compare"]
    assert compares == compared
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "provenance-scan-no-effect"
    ]
    head = "FILE=ft/model.safetensors: not compared with declared base model"
    hub = [] if compared else [f"{head} {_BASES[1]} by provenancekit: {why}"]
    hub_id = "not a Hugging Face model id"
    assert lines == [
        f"{head} Plain Name by provenancekit: {hub_id}",
        *hub,
        f"{head} org/other by provenancekit: {why}",
        f"{head} datasets/o/d by provenancekit: {hub_id}",
    ]


def test_the_model_itself_is_no_base_and_a_revision_is_said_as_one(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The model's own name is left out as the assembler leaves it out (no
    compare with it, no line); a Hub model at a revision is said as one."""
    folder = make_hf_folder(tmp_path / "ft")
    model = _model("https://huggingface.co/FT")
    model.base_models = ["https://huggingface.co/FT", "org/a@v1", "org/real"]
    _runner_of(write_fake_kit(kit_dir)).results_for(model, folder)
    compares = [r["argv"][6:] for r in kit_record(kit_dir) if r["argv"][0] == "compare"]
    assert compares == [["org/real"]]
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "provenance-scan-no-effect"
    ]
    assert lines == [
        "FILE=ft/model.safetensors: not compared with declared base model "
        "org/a@v1 by provenancekit: a Hugging Face model at a revision other "
        "than main, which the kit does not compare with"
    ]


def test_a_display_name_is_never_compared(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A GGUF display name names no Hub model, whatever it looks like (an
    id, an id at a revision): not compared, and said so."""
    folder = make_hf_folder(tmp_path / "ft")
    model = _model("Gpt2")
    model.base_models = ["Gpt2", "org/m@v1"]
    model.base_model_details = {0: BaseDetail(True), 1: BaseDetail(True)}
    _runner_of(write_fake_kit(kit_dir)).results_for(model, folder)
    assert not [r for r in kit_record(kit_dir) if r["argv"][0] == "compare"]
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "provenance-scan-no-effect"
    ]
    head = "FILE=ft/model.safetensors: not compared with declared base model"
    assert lines == [
        f"{head} {base} by provenancekit: not a Hugging Face model id"
        for base in ("Gpt2", "org/m@v1")
    ]


def _no_config(folder: Path) -> None:
    (folder / "config.json").unlink()


def _config_dir(folder: Path) -> None:
    (folder / "config.json").unlink()
    (folder / "config.json").mkdir()


def _dangling_config(folder: Path) -> None:
    if not CAN_SYMLINK:
        pytest.skip("no symbolic links here")
    (folder / "config.json").unlink()
    (folder / "config.json").symlink_to(folder / "absent.json")


@pytest.mark.parametrize(
    "spoil",
    [_no_config, _config_dir, _dangling_config],
    ids=["no-config", "config-is-a-directory", "dangling-config"],
)
def test_a_folder_the_kit_cannot_read_starts_nothing(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture, spoil: object
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    assert callable(spoil)
    spoil(folder)
    runner = _runner_of(write_fake_kit(kit_dir))
    results = runner.results_for(_model(_BASE), folder)
    assert [(r.kind, r.reason) for r in results] == [_NOT_SCANNED]
    assert kit_record(kit_dir) == []
    said = [m for m in caplog.messages if "not scanned with provenancekit" in m]
    assert said == [
        "FILE=ft/model.safetensors: not scanned with provenancekit: no "
        "config.json beside the model file (the kit reads a Hugging Face-style "
        "directory)"
    ]


@pytest.mark.parametrize(
    ("fmt", "where", "why"),
    [
        (AiModelFormat.GGUF, "folder", "not gguf"),
        (AiModelFormat.ONNX, "folder", "not onnx"),
        (AiModelFormat.SAFETENSORS, None, "no local directory"),
        (AiModelFormat.SAFETENSORS, "missing", "no config.json"),
        (AiModelFormat.SAFETENSORS, "-dash", None),
    ],
    ids=["gguf", "onnx", "hub-route", "missing-dir", "leading-dash-dir"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_an_unsupported_target_is_said_once_and_never_an_error(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fmt: AiModelFormat,
    where: str | None,
    why: str | None,
) -> None:
    folder = make_hf_folder(tmp_path / "-dash" if where == "-dash" else tmp_path / "ft")
    model_dir = {None: None, "missing": tmp_path / "absent"}.get(where, folder)
    if where == "-dash":
        # Relative, starting with "-": still passed absolute, after "--".
        monkeypatch.chdir(tmp_path)
        model_dir = Path("-dash")
    runner = _runner_of(write_fake_kit(kit_dir))
    reports = runner.results_for(_model(fmt=fmt), model_dir)
    said = [m for m in caplog.messages if "not scanned with provenancekit" in m]
    if why is None:
        (run,) = kit_record(kit_dir)
        assert run["argv"][4] == "--" and len(run["argv"]) == 6
        assert os.path.isabs(run["argv"][5])
        assert os.path.samefile(run["argv"][5], folder)
        assert len(reports) == 1 and said == []
    else:
        assert kit_record(kit_dir) == []
        assert [(r.kind, r.reason) for r in reports] == [_NOT_SCANNED]
        assert len(said) == 1 and why in said[0]


def test_a_failed_run_is_said_with_its_stderr_neutralised(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir, "fail"))
    assert _failures(runner.results_for(_model(), folder)) == [FAILED_EXIT]
    failed = [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    assert [r.pitloom_code for r in failed] == [  # type: ignore[attr-defined]
        "provenance-scan-unusable"
    ]
    assert failed[0].getMessage().endswith(": exited 1; no report read")
    relayed = [m for m in caplog.messages if m.startswith("provenancekit: ")]
    assert relayed and all("\x1b" not in m and "\x07" not in m for m in relayed)
    assert all("\n" not in m and "\r" not in m for m in caplog.messages)
    assert all(KIT_TOKEN not in m for m in caplog.messages)
    assert any("Error: Failed to extract" in m for m in relayed)
    # The kit's own text cannot forge a code on a relayed line.
    assert all(
        getattr(r, "pitloom_code", None) is None
        for r in caplog.records
        if r.getMessage().startswith("provenancekit: ")
    )
    assert left_behind(tmp_path) == []


@pytest.mark.parametrize(
    ("scenario", "code", "ending", "failure"),
    [
        (
            "garbage",
            "provenance-report-malformed",
            "output could not be parsed as JSON",
            FAILED_NO_REPORT,
        ),
        (
            "empty",
            "provenance-scan-unusable",
            "wrote no report; nothing read",
            FAILED_EMPTY,
        ),
    ],
    ids=["garbage", "empty"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_an_output_that_is_no_report_is_a_warning(
    tmp_path: Path,
    kit_dir: Path,
    caplog: pytest.LogCaptureFixture,
    scenario: str,
    code: str,
    ending: str,
    failure: str,
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir, scenario))
    assert _failures(runner.results_for(_model(), folder)) == [failure]
    (said,) = [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    assert said.levelname == "WARNING"
    assert said.pitloom_code == code  # type: ignore[attr-defined]
    assert ending in said.getMessage()


def test_an_output_over_the_cap_stops_the_run(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A kit writing without end is killed at the cap, said once."""
    monkeypatch.setattr(_runner, "PROVENANCE_REPORT_MAX_BYTES", 100_000)
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir, "flood"))
    assert _failures(runner.results_for(_model(), folder)) == [FAILED_OVER_CAP]
    said = [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    assert [r.pitloom_code for r in said] == ["over-cap"]  # type: ignore[attr-defined]
    assert "stopped, not read" in said[0].getMessage()
    assert said[0].getMessage().startswith("RUN=provenancekit scan ")
    assert left_behind(tmp_path) == []


def test_a_run_over_its_time_is_killed_with_what_it_started(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir, "hang"), timeout=4)
    started = time.monotonic()
    assert _failures(runner.results_for(_model(), folder)) == [FAILED_TIMEOUT]
    # The fake sleeps 20 seconds: a limit not applied is a failure here,
    # well before the sleepers end by themselves.
    assert time.monotonic() - started < 15
    pids = kit_pids(kit_dir)
    assert pids is not None, "the fake kit never started its grandchild"
    for pid in pids:
        assert wait_pid_gone(pid, 30), f"{pid} survived the kill"
    (said,) = [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    assert said.getMessage().endswith(
        ": stopped after 4 seconds, the time allowed; no report read"
    )
    (run,) = kit_record(kit_dir)
    assert not Path(run["cwd"]).exists()
    assert left_behind(tmp_path) == []
