# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The kit's executable is started once and stopped at once as the scan is
set up, so a kit the system will not start stops the run whether or not a
model is scanned (a project with no model, an embed batch before its first
wheel); a startable kit's probe leaves no process, pipe or temporary
directory; a target where the scan has no effect starts nothing. A run
interrupted before its capture takes over is killed too.

See also: :mod:`tests.enrich.provenance_kit.test_kit_required` (no kit) and
:mod:`tests.enrich.provenance_kit.test_runner_hardening` (a later run the
system will not start).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import os
import subprocess  # nosec B404
import sys
import tempfile
import threading
import zipfile
from collections.abc import Callable, Generator, Mapping
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Any, NoReturn

import pytest

from pitloom import __main__
from pitloom.assemble import (
    _generators_git,
    _generators_pypi,
    _model_generator,
    generate,
    generate_git_sbom,
    generate_model_sbom,
    generate_project_sbom,
    generate_pypi_sbom,
)
from pitloom.core import bounded_run, process_kill
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.config import PitloomConfig
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.core.temp_dirs import KILLED_TREE_PATIENCE_SECONDS, temp_dir
from pitloom.enrich.provenance_kit import _kit_start, _runner
from pitloom.enrich.provenance_kit._runner import KitRunner
from pitloom.extract.model_target import MODEL, PROJECT
from pitloom.extract.remote.git import GitCheckout
from pitloom.extract.remote.pypi import SDIST, WHEEL, PypiDownload
from pitloom.messages import CodedRuntimeError, Frame, code_of
from tests._author_routes import CREATED, isolate
from tests._fake_kit import kit_record, write_fake_kit
from tests._pid import wait_pid_gone
from tests._provenance_kit import kit_project as project
from tests._provenance_kit import kit_wheel, make_hf_folder, unstartable_kit
from tests.assemble.conftest import _make_sdist

pytestmark = pytest.mark.platform  # processes, paths, argv, PATH

_START = "provenance-scan-unusable/start"


@pytest.fixture(name="temp_root")
def _temp_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Every temporary directory of the test, in one directory (empty)."""
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    (tmp_path / "empty").mkdir()
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    root = tmp_path / "temp"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


class _Starts:
    """A spy on the starts of the module under test: each argv and
    process."""

    def __init__(self) -> None:
        self.started: list[tuple[list[str], subprocess.Popen[bytes]]] = []
        self.envs: list[dict[str, str]] = []

    def __call__(self, argv: list[str], **kwargs: Any) -> subprocess.Popen[bytes]:
        proc = bounded_run.start(argv, **kwargs)
        self.started.append((list(argv), proc))
        self.envs.append(dict(kwargs["env"]))
        return proc

    @property
    def probes(self) -> list[subprocess.Popen[bytes]]:
        return [p for argv, p in self.started if argv[-1] == "--help"]


@pytest.fixture(name="starts")
def _starts(monkeypatch: pytest.MonkeyPatch) -> _Starts:
    spy = _Starts()
    # The name the module under test calls, not bounded_run's own.
    monkeypatch.setattr(_kit_start, "start", spy)
    return spy


def _loom(
    mp: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *args: str | Path
) -> tuple[int, list[str]]:
    mp.setattr(sys, "argv", ["loom", *map(str, args)])
    status = __main__.main()
    err = capsys.readouterr().err.splitlines()
    return status, [ln for ln in err if ln.startswith(("ERROR: ", "WARNING: "))]


@pytest.mark.parametrize("named", [True, False], ids=["named", "on-path"])
def test_an_unstartable_kit_stops_a_project_with_no_model(
    tmp_path: Path,
    temp_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    named: bool,
) -> None:
    kit = unstartable_kit(tmp_path / "kit")
    root = project(tmp_path, models=0)
    out = tmp_path / "out.json"
    named_args: tuple[str | Path, ...] = ("--provenance-kit-command", kit)
    if not named:
        monkeypatch.setenv("PATH", str(kit.parent))
        named_args = ()
    args = ("project", root, "--provenance-scan", *named_args, "-o", out)
    status, lines = _loom(monkeypatch, capsys, *args)
    assert status == 1 and not out.exists()
    (error,) = lines
    assert error.startswith("ERROR: loom project: FILE=")
    assert ": could not be started as the provenance kit: " in error
    assert error.endswith(f"[{_START}]")
    with pytest.raises(CodedRuntimeError) as caught:
        generate_project_sbom(
            root,
            provenance_scan=ProvenanceScanOptions(command=kit if named else None),
            output_path=out,
        )
    assert code_of(caught.value) == _START and not out.exists()
    assert not list(temp_root.iterdir())


def _holds_an_sbom(wheel: Path) -> bool:
    with zipfile.ZipFile(wheel) as zf:
        return any("/sboms/" in name for name in zf.namelist())


def test_an_unstartable_kit_stops_an_embed_batch_before_any_wheel(
    tmp_path: Path,
    temp_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A project with no model: no run would ever start the kit."""
    kit = unstartable_kit(tmp_path / "kit")
    root = project(tmp_path, models=0)
    built = [kit_wheel(tmp_path / name) for name in ("a", "b")]
    before = [w.read_bytes() for w in built]
    args: list[str | Path] = ["embed-wheel", *built, "--project-dir", root]
    args.append("--provenance-scan")
    status, lines = _loom(monkeypatch, capsys, *args, "--provenance-kit-command", kit)
    (error,) = [ln for ln in lines if ln.startswith("ERROR: ")]
    assert status == 1 and error.endswith(f"[{_START}]")
    assert [w.read_bytes() for w in built] == before
    assert not any(_holds_an_sbom(w) for w in built)
    assert not list(temp_root.iterdir())


def _probe_gone(proc: subprocess.Popen[bytes]) -> None:
    """The probe was killed (or ended), reaped, and had no pipe."""
    assert proc.returncode is not None
    assert proc.stdout is None and proc.stderr is None and proc.stdin is None
    assert wait_pid_gone(proc.pid)


def test_a_startable_kit_is_probed_once_and_the_probe_leaves_nothing(
    tmp_path: Path, temp_root: Path, starts: _Starts
) -> None:
    kit = write_fake_kit(tmp_path / "kit")
    generate_project_sbom(
        project(tmp_path, models=2),
        offline=True,
        provenance_scan=ProvenanceScanOptions(command=kit),
        creation_metadata=CREATED,
    )
    (probe,) = starts.probes
    assert starts.started[0][1] is probe  # before any run
    assert len(starts.started) == 3  # the probe, a scan per model
    _probe_gone(probe)
    assert [r["argv"][0] for r in kit_record(tmp_path / "kit")] == ["scan", "scan"]
    assert not list(temp_root.iterdir())


def test_the_probe_is_offline_whatever_the_run_s_setting(
    tmp_path: Path, temp_root: Path, monkeypatch: pytest.MonkeyPatch, starts: _Starts
) -> None:
    """It only proves the start: no Hub token, no Hub access, also for a
    run that may reach the Hub."""
    del temp_root
    monkeypatch.setenv("HF_TOKEN", "hf_" + "P" * 34)
    kit = write_fake_kit(tmp_path / "kit")
    runner = KitRunner.create(ProvenanceScanOptions(command=kit), offline=False)
    assert not runner.offline
    (env,) = starts.envs
    assert "HF_TOKEN" not in env
    assert env["HF_HUB_OFFLINE"] == "1"


def test_an_embed_batch_probes_once(
    tmp_path: Path,
    temp_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    starts: _Starts,
) -> None:
    kit = write_fake_kit(tmp_path / "kit")
    built = [kit_wheel(tmp_path / name) for name in ("a", "b")]
    root = project(tmp_path, models=0)
    args: list[str | Path] = ["embed-wheel", *built, "--project-dir", root]
    args += ["--offline", "--provenance-scan", "--provenance-kit-command", kit]
    assert _loom(monkeypatch, capsys, *args)[0] == 0
    (probe,) = starts.probes
    assert len(starts.started) == 1
    _probe_gone(probe)
    assert not list(temp_root.iterdir())


def _hub_model(*_args: object, **_kwargs: object) -> AiModelMetadata:
    return AiModelMetadata(name="gpt2", extra_data={"hf.model_id": "o/gpt2"})


def _hub(base: Path, kit: Path, mp: pytest.MonkeyPatch) -> str:
    del base
    mp.setattr(_model_generator, "read_huggingface", _hub_model)
    return generate_model_sbom(
        "o/gpt2",
        provenance_scan=ProvenanceScanOptions(command=kit),
        creation_metadata=CREATED,
    )


def _sdist(base: Path, kit: Path, mp: pytest.MonkeyPatch) -> str:
    del mp
    metadata = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\n"
    sdist = _make_sdist(base, members={"PKG-INFO": metadata})
    return generate(
        sdist,
        provenance_scan=ProvenanceScanOptions(command=kit),
        creation_metadata=CREATED,
    )


def _wheel(base: Path, kit: Path, mp: pytest.MonkeyPatch) -> str:
    del mp
    return generate(
        kit_wheel(base / "w"),
        provenance_scan=ProvenanceScanOptions(command=kit),
        creation_metadata=CREATED,
    )


def _config(kit: Path) -> PitloomConfig:
    """A library caller's own config asking for a scan with *kit*."""
    return PitloomConfig(provenance_scan=ProvenanceScanOptions(command=kit))


def _git(base: Path, kit: Path, mp: pytest.MonkeyPatch, kind: str) -> str:
    """A Git URL, its fetch a stand-in: a project holding a model folder,
    or (*kind* ``model``) the model file the URL names."""
    folder, file = project(base, models=1), ""
    if kind == MODEL:
        folder, file = make_hf_folder(base / "ft"), "model.safetensors"

    @contextmanager
    def _fetch(url: str, **_options: object) -> Generator[GitCheckout, None, None]:
        yield GitCheckout(str(folder), url, None, "c0ffee", "", True, file)

    mp.setattr(_generators_git, "fetch_git_project", _fetch)
    return generate_git_sbom(
        "https://git.example/o/r",
        sbom_kind=kind,
        pitloom_config=_config(kit),
        creation_metadata=CREATED,
    )


def _pypi(base: Path, kit: Path, mp: pytest.MonkeyPatch, kind: str) -> str:
    """A PyPI URL, its download a stand-in: a wheel, or an sdist."""
    if kind == WHEEL:
        path = kit_wheel(base / "w")
    else:
        metadata = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\n"
        path = _make_sdist(base, members={"PKG-INFO": metadata})
    data = path.read_bytes()
    download = PypiDownload(
        path=path,
        filename=path.name,
        kind=kind,
        name="demo",
        version="1.0.0",
        project_url="https://pypi.org/project/demo/1.0.0/",
        file_url=f"https://files.example/{path.name}",
        sha256=hashlib.sha256(data).hexdigest(),
        size=len(data),
    )

    @contextmanager
    def _fetch(_url: str, **_options: object) -> Generator[PypiDownload, None, None]:
        yield download

    mp.setattr(_generators_pypi, "fetch_pypi_file", _fetch)
    return generate_pypi_sbom(
        "https://pypi.org/project/demo/1.0.0/",
        kind=kind,
        pitloom_config=_config(kit),
        creation_metadata=CREATED,
    )


_INERT: Mapping[str, Callable[[Path, Path, pytest.MonkeyPatch], str]] = {
    "hub-model": _hub,
    "sdist": _sdist,
    "wheel": _wheel,
    "git-project": lambda b, k, mp: _git(b, k, mp, PROJECT),
    "git-model": lambda b, k, mp: _git(b, k, mp, MODEL),
    "pypi-wheel": lambda b, k, mp: _pypi(b, k, mp, WHEEL),
    "pypi-sdist": lambda b, k, mp: _pypi(b, k, mp, SDIST),
}


@pytest.mark.parametrize("route", _INERT)
def test_where_the_scan_has_no_effect_nothing_is_started(
    tmp_path: Path,
    temp_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    starts: _Starts,
    route: str,
) -> None:
    """Even a kit the system would not start: none is looked for, also when
    a library caller's own config asks for the scan (a Git URL's checkout
    and a PyPI download are untrusted remote content)."""
    del temp_root
    kit = unstartable_kit(tmp_path / "kit")
    assert _INERT[route](tmp_path, kit, monkeypatch)
    assert not starts.started


def _model() -> AiModelMetadata:
    return AiModelMetadata(
        name="ft",
        format_info=AiModelFormatInfo(
            file_name="model.safetensors",
            physical_path="ft/model.safetensors",
            model_format=AiModelFormat.SAFETENSORS,
        ),
    )


def test_an_interrupt_before_the_capture_takes_over_kills_the_kit(
    tmp_path: Path, temp_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ctrl-C between the start and capture_started(): the kit is killed
    and reaped, its pipes closed, its directory removed."""
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(tmp_path / "kit", "hang")),
        offline=True,
    )
    handed: list[subprocess.Popen[bytes]] = []

    def _interrupted(
        proc: subprocess.Popen[bytes], *_args: object, **_kw: object
    ) -> NoReturn:
        handed.append(proc)
        raise KeyboardInterrupt

    # The name the module under test calls.
    monkeypatch.setattr(_runner, "capture_started", _interrupted)
    with pytest.raises(KeyboardInterrupt):
        runner.results_for(_model(), folder)
    assert len(handed) == 1
    proc = handed[0]
    assert proc.returncode is not None  # killed and reaped
    assert proc.stdout is not None and proc.stdout.closed
    assert proc.stderr is not None and proc.stderr.closed
    assert wait_pid_gone(proc.pid)
    assert not list(temp_root.iterdir())


def test_a_start_whose_kill_fails_is_waited_for_a_bounded_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The kill the system refuses (Windows: no taskkill, TerminateProcess
    denied): stop() returns, quietly, the process left with its pipes
    closed, never waited for without end."""
    proc = bounded_run.start(
        [sys.executable, "-c", "import time; time.sleep(600)"],
        env=dict(os.environ),
        stdin=subprocess.DEVNULL,
    )

    def _refused(_proc: subprocess.Popen[bytes]) -> NoReturn:
        raise PermissionError(13, "Access is denied")

    # The names the module that stops it reads.
    real_kill = process_kill.kill_tree
    monkeypatch.setattr(bounded_run, "kill_tree", _refused)
    monkeypatch.setattr(bounded_run, "REFUSED_KILL_WAIT_SECONDS", 0.05)
    stopper = threading.Thread(target=bounded_run.stop, args=(proc,), daemon=True)
    try:
        stopper.start()
        stopper.join(10)
        assert not stopper.is_alive()
        assert proc.returncode is None  # left running
        assert proc.stdout is not None and proc.stdout.closed
        assert proc.stderr is not None and proc.stderr.closed
    finally:
        real_kill(proc)
        proc.wait()
        stopper.join(10)


def test_the_directories_of_a_start_are_removed_patiently(
    temp_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A killed tree on Windows lets go of its working directory late: the
    removal is asked to try again, for a bounded time."""
    asked: list[float] = []

    def _spy(
        prefix: str, *, frame: Frame, patience: float = 0.0
    ) -> AbstractContextManager[Path]:
        asked.append(patience)
        return temp_dir(prefix, frame=frame, patience=patience)

    # The name the module under test calls.
    monkeypatch.setattr(_kit_start, "temp_dir", _spy)
    with _kit_start.run_dirs() as dirs:
        assert dirs.work.is_dir()
    assert asked == [KILLED_TREE_PATIENCE_SECONDS] and asked[0] > 0
    assert not list(temp_root.iterdir())
