# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A run of the Model Provenance Kit when Pitloom is asked to stop, and
when the kit exits leaving something behind: a real SIGTERM or SIGHUP to a
process in the middle of a run kills the kit's process group and removes
the run's temporary directory before the process ends by that signal
(POSIX); a kit that exits and leaves a child holding its output open still
gives its report, at once. The kit is a fake (:mod:`tests._fake_kit`).

See also: :mod:`tests.assemble.test_build_termination` (the same guard
around a build) and :mod:`tests.core.test_bounded_run` (the bounded run).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import contextlib
import os
import signal
import subprocess  # nosec B404
import sys
import textwrap
import time
from pathlib import Path

import pytest

from pitloom.core import bounded_run
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit._kit_start import KIT_ACTIVITY, held_run
from pitloom.enrich.provenance_kit._runner import KitRunner
from tests._fake_kit import kit_pids, kit_record, write_fake_kit
from tests._pid import wait_pid_gone
from tests._provenance_kit import make_hf_folder, scanned_model
from tests.build_and_read_shared import pitloom_subprocess_env

from .conftest import left_behind

pytestmark = pytest.mark.platform  # processes, signals

_POSIX = sys.platform != "win32"

#: Runs the kit named by its arguments on a model folder, as a command does.
_DRIVER = textwrap.dedent(
    """
    import sys
    from pathlib import Path
    from pitloom.core.ai_metadata import (
        AiModelFormat, AiModelFormatInfo, AiModelMetadata,
    )
    from pitloom.core.provenance_scan_options import ProvenanceScanOptions
    from pitloom.enrich.provenance_kit._runner import KitRunner
    from pitloom.logging_config import configure_logging

    configure_logging()
    model = AiModelMetadata(
        name="ft",
        format_info=AiModelFormatInfo(
            file_name="model.safetensors",
            physical_path="ft/model.safetensors",
            model_format=AiModelFormat.SAFETENSORS,
        ),
    )
    options = ProvenanceScanOptions(command=sys.argv[1], timeout=120)
    runner = KitRunner.create(options, offline=True)
    runner.results_for(model, Path(sys.argv[2]))
    print("the run returned")
    """
)


def _kit_dirs(sys_tmp: Path) -> list[str]:
    return sorted(p.name for p in sys_tmp.glob("pitloom-kit-*"))


@pytest.mark.skipif(not _POSIX, reason="POSIX signals")
@pytest.mark.parametrize("sig_name", ["SIGTERM", "SIGHUP"])
def test_a_real_signal_during_a_run_kills_the_kit_and_removes_its_directory(
    tmp_path: Path, sig_name: str
) -> None:
    sig = signal.Signals[sig_name]
    folder = make_hf_folder(tmp_path / "ft")
    kit = write_fake_kit(tmp_path / "kit", "hang")
    sys_tmp = tmp_path / "sys-tmp"
    sys_tmp.mkdir()
    env = pitloom_subprocess_env(TMPDIR=str(sys_tmp))
    with subprocess.Popen(  # nosec B603
        [sys.executable, "-c", _DRIVER, str(kit), str(folder)],
        cwd=tmp_path,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as driver:
        try:
            deadline = time.monotonic() + 60
            while kit_pids(tmp_path / "kit") is None and driver.poll() is None:
                assert time.monotonic() < deadline, "the kit never started"
                time.sleep(0.05)
            pids = kit_pids(tmp_path / "kit")
            assert pids is not None, driver.communicate()[1].decode()
            # There while the kit runs, so the check after the signal is
            # not vacuous.
            assert len(_kit_dirs(sys_tmp)) == 1
            driver.send_signal(sig)
            out, err = driver.communicate(timeout=60)
        finally:
            if driver.poll() is None:
                driver.kill()
                driver.communicate()
    # Ended by the signal itself, after the cleanup; not a normal return.
    assert driver.returncode == -sig
    assert b"the run returned" not in out
    assert _kit_dirs(sys_tmp) == []
    for pid in pids:
        assert wait_pid_gone(pid, 30), f"{pid} outlived the signal"
    said = (
        f"WARNING: Model Provenance Kit: received {sig_name} during the "
        "provenance scan; exiting after cleanup [interrupted]"
    )
    assert said.encode() in err, err.decode()


def test_the_start_probe_and_a_run_hold_the_same_activity(tmp_path: Path) -> None:
    """The directories are made, and removed, inside the hold: a signal in
    between acts when the block is left."""
    assert KIT_ACTIVITY.name == "the provenance scan"
    with held_run() as (dirs, watch):
        root = dirs.work.parent
        assert root.is_dir() and root.name.startswith("pitloom-kit-")
        watch()  # no signal recorded: returns
    assert not root.exists()
    del tmp_path


@pytest.mark.skipif(not _POSIX, reason="an exited process anchors no tree on Windows")
def test_a_kit_that_exits_leaving_its_output_held_still_gives_its_report(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A report written, exit status 0, and a child of the kit's group
    still holding the pipe: the run ends at the kit's exit, not at the
    time limit, the child is killed, and the report is read."""
    monkeypatch.setattr(bounded_run, "AFTER_EXIT_SECONDS", 0.5)
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, "held"), timeout=15),
        offline=False,
    )
    started = time.monotonic()
    (result,) = runner.results_for(scanned_model(), folder)
    elapsed = time.monotonic() - started
    assert result.failure is None and result.report is not None
    assert result.report.candidates[0].confirmed
    assert elapsed < 10
    assert len(kit_record(kit_dir)) == 1 and left_behind(tmp_path) == []
    pids = kit_pids(kit_dir)
    assert pids is not None
    # Killed, not ended: the child sleeps 20 seconds from its start.
    assert wait_pid_gone(pids[1], 5)
    assert not _unsafe(caplog)


def _unsafe(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "provenance-scan-unsafe"
    ]


@pytest.mark.skipif(not _POSIX, reason="a session of its own is POSIX")
def test_a_helper_out_of_the_group_still_holding_the_output_is_said(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A child in a session of its own, which the group kill does not
    reach, holds the pipe: the report is read at the bound, and one
    ``WARNING:`` says a process the kit started may still be running."""
    monkeypatch.setattr(bounded_run, "AFTER_EXIT_SECONDS", 0.5)
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, "escaped"), timeout=15),
        offline=False,
    )
    try:
        (result,) = runner.results_for(scanned_model(), folder)
    finally:
        pids = kit_pids(kit_dir)
        if pids is not None:
            with contextlib.suppress(OSError):
                os.kill(pids[1], signal.SIGKILL)
    assert pids is not None and wait_pid_gone(pids[1], 10)
    assert result.failure is None and result.report is not None
    assert _unsafe(caplog) == [
        f"FILE=provenancekit scan {folder}: a process it started still held its "
        "output 1 second after it exited, and may still be running; "
        "report read"
    ]
