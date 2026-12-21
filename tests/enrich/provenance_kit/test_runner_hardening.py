# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Running the Model Provenance Kit against hostile input: an executable
Windows would run through ``cmd.exe`` (refused on every OS, its Windows
rule dry-run with ``ntpath``), a chatty failing kit whose standard error is
cut (its last line kept, a line cut at its start never relayed), base
models only one Hub-id rule tells apart, a report holding a lone
surrogate, and a program the system will not start (the run stops) versus
one that fails after it started (a warning). The kit is a fake (:mod:`tests._fake_kit`).

See also: :mod:`tests.enrich.provenance_kit.test_runner` (the runs) and
:mod:`tests.enrich.provenance_kit.test_runner_surfaces` (every route).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import subprocess  # nosec B404
import sys
import time
import types
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import bounded_run, process_kill
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import _kit_executable, _runner
from pitloom.enrich.provenance_kit._kit_executable import executable_refusal, find_kit
from pitloom.enrich.provenance_kit._runner import (
    FAILED_BROKEN,
    FAILED_EXIT,
    FAILED_NOT_STOPPED,
    KitRunner,
)
from pitloom.messages import CodedRuntimeError, CodedValueError, code_of
from tests._author_routes import CREATED, isolate
from tests._fake_kit import (
    CHATTY_LAST,
    KIT_TOKEN,
    kit_pids,
    kit_record,
    write_fake_kit,
)
from tests._provenance_kit import make_hf_folder
from tests._provenance_kit import scanned_model as _model
from tests._spdx3_validate import assert_spdx3_valid

from .conftest import left_behind

_WINDOWS = sys.platform == "win32"

pytestmark = pytest.mark.platform  # processes, paths

_REFUSED = "provenance-scan-unusable/kit-command"


@pytest.mark.parametrize(
    ("path", "windows", "refused"),
    [
        ("/k/provenancekit", False, None),
        ("/k/kit.exe", False, None),
        ("/k/kit.py", False, None),
        ("/k/kit.cmd", False, "batch"),
        ("/k/KIT.BAT", False, "batch"),
        ("/k/kit.Cmd. .", False, "batch"),
        ("/k/dir\\kit.cmd", False, "batch"),
        ("C:\\k\\provenancekit.exe", True, None),
        ("C:\\k\\PROVENANCEKIT.EXE", True, None),
        ("C:\\k\\provenancekit", True, "not-exe"),
        ("C:\\k\\kit.py", True, "not-exe"),
        ("C:\\k\\kit.CMD.", True, "batch"),
        ("C:\\k\\kit.bat ", True, "batch"),
        ("C:/k/kit.cmd", True, "batch"),
        ("C:\\k\\kit.cmd::$DATA", True, "not-exe"),
        ("C:\\k\\kit.exe::$DATA", True, "not-exe"),
    ],
    ids=[
        "posix-plain",
        "posix-exe",
        "posix-script",
        "posix-cmd",
        "posix-bat-upper",
        "posix-trailing-dots",
        "posix-backslash-is-a-name",
        "win-exe",
        "win-exe-upper",
        "win-no-suffix",
        "win-script",
        "win-cmd-trailing-dot",
        "win-bat-trailing-space",
        "win-forward-slash",
        "win-stream-of-cmd",
        "win-stream-of-exe",
    ],
)
def test_which_executable_is_run(path: str, windows: bool, refused: str | None) -> None:
    """The Windows rule dry-run with ntpath on every OS."""
    why = executable_refusal(path, windows=windows)
    kinds = {None: None, "batch": ".bat or .cmd", "not-exe": "not an .exe"}
    if refused is None:
        assert why is None
    else:
        assert why is not None and str(kinds[refused]) in why


@pytest.mark.parametrize("name", ["kit.cmd", "KIT.BAT"], ids=["cmd", "bat-upper"])
def test_a_named_batch_file_stops_the_run_on_every_os(
    tmp_path: Path, name: str
) -> None:
    kit = tmp_path / name
    kit.write_bytes(b"@echo off\r\n")
    with pytest.raises(CodedValueError) as caught:
        KitRunner.create(ProvenanceScanOptions(command=kit), offline=False)
    assert code_of(caught.value) == _REFUSED
    text = str(caught.value)
    assert name in text and ": not run as the provenance kit: " in text
    assert "cmd.exe" in text


def test_a_batch_file_on_path_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Windows' lookup honours PATHEXT: provenancekit.CMD may be found."""
    planted = tmp_path / "bin" / "provenancekit.CMD"
    planted.parent.mkdir()
    planted.write_bytes(b"@echo off\r\n")
    monkeypatch.setenv("PATH", str(planted.parent))
    monkeypatch.setattr(_kit_executable, "path_lookup", lambda _name: str(planted))
    with pytest.raises(CodedValueError) as caught:
        find_kit(None)
    assert code_of(caught.value) == _REFUSED
    assert ": provenancekit on PATH not run as the provenance kit: " in str(
        caught.value
    )
    assert not caplog.records


def test_a_chatty_failed_run_relays_its_last_line_never_a_cut_one(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Over 64 KiB of standard error: the last bytes are kept (the reason it
    failed), and the line the cut falls in, a token's tail, is dropped."""
    caplog.set_level(logging.DEBUG, logger="pitloom")
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, "chatty")),
        offline=False,
    )
    (result,) = runner.results_for(_model(), folder)
    assert result.failure == FAILED_EXIT
    relayed = [
        r for r in caplog.records if r.getMessage().startswith("provenancekit: ")
    ]
    assert relayed and all(r.levelname == "WARNING" for r in relayed)
    assert relayed[-1].getMessage() == "provenancekit: " + CHATTY_LAST.decode()
    assert all(KIT_TOKEN[5:] not in m for m in caplog.messages)


def test_a_lone_surrogate_in_a_run_s_report_is_written_as_text(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The run goes on: its report read, the surrogate as six characters,
    said once (text-malformed)."""
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, "surrogate")),
        offline=False,
    )
    (result,) = runner.results_for(_model(), folder)
    assert result.report is not None
    assert result.report.candidates[0].family_id == "x\\udc00"
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("text-malformed") == 1
    assert len(kit_record(kit_dir)) == 1


def test_a_lone_surrogate_in_a_report_reaches_a_valid_sbom(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """End to end: the SBOM is written, schema-valid, with the match the
    report confirms; the surrogate said once."""
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    folder = make_hf_folder(tmp_path / "ft")
    kit = write_fake_kit(kit_dir, "surrogate")
    sbom = generate_model_sbom(
        folder,
        offline=True,
        creation_metadata=CREATED,
        provenance_scan=ProvenanceScanOptions(command=kit),
    )
    assert "Technique: weight-comparison" in sbom and "\\ud" not in sbom
    out = tmp_path / "sbom.json"
    out.write_text(sbom, encoding="utf-8")
    assert_spdx3_valid(out)
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("text-malformed") == 1


@pytest.mark.parametrize(
    "error",
    [
        PermissionError(13, "Permission denied\nWARNING: forged [x]"),
        OSError(8, "Exec format error\nWARNING: forged"),
    ],
    ids=["permission", "exec-format"],
)
def test_a_program_that_cannot_be_started_stops_the_run_in_one_line(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: OSError,
) -> None:
    """The system's text may hold a newline and a forged level: one
    ERROR line, raised, the run directory removed."""
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, "report")),
        offline=False,
    )
    # The name the module under test uses, not the shared stdlib's.
    monkeypatch.setattr(
        bounded_run,
        "subprocess",
        types.SimpleNamespace(**{**vars(subprocess), "Popen": _raising(error)}),
    )
    with pytest.raises(CodedRuntimeError) as caught:
        runner.results_for(_model(), folder)
    assert code_of(caught.value) == "provenance-scan-unusable/start"
    text = str(caught.value)
    assert ": could not be started as the provenance kit: " in text
    assert "\n" not in text and runner.executable in text
    assert caught.value.__cause__ is error
    assert not [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    assert left_behind(tmp_path) == []


def test_a_failure_after_the_start_is_a_warning_not_a_start_failure(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A failure the system raises once the kit runs: the run gave no
    report, said as a WARNING; the program is killed, the run goes on."""
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, "hang")),
        offline=False,
    )
    raise_io = _raising(OSError(5, "Input/output error"))

    def once_both_run(*args: object, **kwargs: object) -> NoReturn:
        # Its grandchild started: a kill in its start (Windows has no
        # process group) would miss it, and it would hold the directory.
        deadline = time.monotonic() + 30
        while kit_pids(kit_dir) is None and time.monotonic() < deadline:
            time.sleep(0.05)
        raise_io(*args, **kwargs)

    # The name the module under test calls.
    monkeypatch.setattr(_runner, "capture_started", once_both_run)
    (result,) = runner.results_for(_model(), folder)
    assert kit_pids(kit_dir) is not None
    assert (result.report, result.failure) == (None, FAILED_BROKEN)
    (said,) = [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    assert said.levelname == "WARNING"
    assert said.pitloom_code == "provenance-scan-unusable"  # type: ignore[attr-defined]
    assert said.getMessage().endswith(
        ": failed while it ran: Input/output error; no report read"
    )
    assert "could not be started" not in said.getMessage()
    assert left_behind(tmp_path) == []


def test_a_kit_that_cannot_be_killed_is_left_and_the_run_goes_on(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A kill the system refuses: the run ends within a bound (the wait
    for the kill, twice, and the patient removal), said once; the kit is
    left running, here ended by the test."""
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, "hang"), timeout=1),
        offline=False,
    )
    real_kill = process_kill.kill_tree
    handed: list[subprocess.Popen[bytes]] = []
    # Each job kept open until the test's own kill (Windows): through the
    # job, it reaches what the tree walk misses.
    held: list[subprocess.Popen[bytes]] = []
    monkeypatch.setattr(bounded_run, "kill_tree", handed.append)
    monkeypatch.setattr(bounded_run, "close_job", held.append)
    monkeypatch.setattr(bounded_run, "REFUSED_KILL_WAIT_SECONDS", 0.2)
    started = time.monotonic()
    try:
        (result,) = runner.results_for(_model(), folder)
        assert time.monotonic() - started < 60
        assert (result.report, result.failure) == (None, FAILED_NOT_STOPPED)
        assert len(handed) == 2 and handed[0].poll() is None  # left running
    finally:
        for proc in handed[:1]:
            real_kill(proc)
            proc.wait(30)
        for proc in held:
            process_kill.close_job(proc)
    coded = [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    # Windows cannot remove a directory a running process works in.
    if _WINDOWS and len(coded) == 2:
        left = coded.pop().pitloom_code  # type: ignore[attr-defined]
        assert left == "temp-dir-unwritable"
    (said,) = coded
    assert said.levelname == "WARNING"
    assert said.pitloom_code == "provenance-scan-unusable"  # type: ignore[attr-defined]
    assert ": could not be stopped: still running 0.2 seconds after" in (
        said.getMessage()
    )


def _raising(error: OSError) -> Callable[..., NoReturn]:
    def _raise(*_args: object, **_kwargs: object) -> NoReturn:
        raise error

    return _raise
