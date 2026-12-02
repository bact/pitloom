# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Running the Model Provenance Kit (``--provenance-scan``): what is
started, with which arguments and environment, what is refused before
anything starts, and how each failure of a run is bounded and said. The kit
is a fake (:mod:`tests._fake_kit`); no test reaches a real host.

See also: :mod:`tests.enrich.provenance_kit.test_runner_surfaces` (every
route, the SBOM), :mod:`tests.enrich.provenance_kit.test_kit_executable`
(finding the kit) and :mod:`tests.enrich.provenance_kit.test_kit_version`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.base_model import BaseModelReference
from pitloom.core.provenance_scan_options import (
    ProvenanceScanOptions,
    provenance_scan_argument,
)
from pitloom.enrich.provenance_kit import _runner
from pitloom.enrich.provenance_kit._runner import KitRunner
from pitloom.messages import code_of
from tests._fake_kit import KIT_TOKEN, kit_pids, kit_record, write_fake_kit
from tests._model_fixtures import make_hf_folder
from tests._pid import wait_pid_gone
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform  # processes, paths, an environment

_BASE = "distilbert/distilgpt2"


def _model(
    *bases: str,
    fmt: AiModelFormat = AiModelFormat.SAFETENSORS,
) -> AiModelMetadata:
    return AiModelMetadata(
        name="ft",
        format_info=AiModelFormatInfo(
            file_name="model.safetensors",
            physical_path="ft/model.safetensors",
            model_format=fmt,
        ),
        base_models=[BaseModelReference(base) for base in bases] or None,
    )


def _runner_of(
    kit: Path, *, offline: bool = False, timeout: int | None = None
) -> KitRunner:
    return KitRunner.create(
        ProvenanceScanOptions(command=kit, timeout=timeout), offline=offline
    )


@pytest.fixture(name="kit_dir")
def _kit_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The fake kit's directory; the system temporary directory a test's
    own, so no run directory is left unseen."""
    sys_tmp = tmp_path / "sys-tmp"
    sys_tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(sys_tmp))
    return tmp_path / "kit"


def _left_behind(tmp_path: Path) -> list[str]:
    return sorted(p.name for p in (tmp_path / "sys-tmp").iterdir())


def test_the_runs_of_a_model_with_two_declared_bases(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One scan and one compare per base, exactly these argv: --json, a
    private cache, --, an absolute folder; never --trust-remote-code. A
    second model of the same folder runs nothing again."""
    caplog.set_level(logging.INFO, logger="pitloom")
    folder = make_hf_folder(tmp_path / "ft")
    kit = write_fake_kit(kit_dir)
    runner = _runner_of(kit)
    model = _model(_BASE, " openai-community/gpt2 ", _BASE.upper())
    reports = runner.reports_for(model, folder)
    again = runner.reports_for(_model(_BASE), folder)
    runs = kit_record(kit_dir)
    assert [r["argv"][0] for r in runs] == ["scan", "compare", "compare"]
    for run in runs:
        argv = run["argv"]
        assert argv[1:3] == ["--json", "--cache-dir"]
        assert Path(argv[3]).name == "cache" and argv[4] == "--"
        assert os.path.isabs(argv[5]) and os.path.samefile(argv[5], folder)
        assert not any("trust-remote-code" in a for a in argv)
        assert (
            Path(run["cwd"]).name == "work"
            and Path(argv[3]).parent == Path(run["cwd"]).parent
        )
    assert [r["argv"][6:] for r in runs] == [
        [],
        [_BASE],
        ["openai-community/gpt2"],
    ]
    assert sorted(r.kind for r in reports) == ["compare", "compare", "scan"]
    assert {r.command for r in reports} == {
        "provenancekit scan ft",
        f"provenancekit compare ft {_BASE}",
        "provenancekit compare ft openai-community/gpt2",
    }
    assert {id(r) for r in again} <= {id(r) for r in reports}
    assert len(kit_record(kit_dir)) == 3
    assert _left_behind(tmp_path) == []
    commands = [r for r in caplog.messages if r.startswith("Model Provenance Kit: $")]
    assert len(commands) == 3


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
    _runner_of(write_fake_kit(kit_dir)).reports_for(_model(), folder)
    (run,) = kit_record(kit_dir)
    env = run["env"]
    for absent in ("PITLOOM_CANARY", "PYTHONPATH", "PROVENANCEKIT_SCAN_TOP_K"):
        assert absent not in env
    assert env["PROVENANCEKIT_TRUST_REMOTE_CODE"] == "false"
    assert env["PROVENANCEKIT_DB_ROOT"] == str(tmp_path / "db")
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
    _runner_of(write_fake_kit(kit_dir), offline=offline).reports_for(_model(), folder)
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


@pytest.mark.parametrize(
    "endpoint",
    ["http://hub.example.invalid", "https://user:s3cret@hub.example.invalid"],
    ids=["plain-http", "userinfo"],
)
def test_a_refused_endpoint_compares_with_no_hub_id(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    endpoint: str,
) -> None:
    """Said once per runner (url-unsafe/hf-endpoint), and once per model
    through the not-compared line; the scan still runs, offline."""
    monkeypatch.setenv("HF_ENDPOINT", endpoint)
    runner = _runner_of(write_fake_kit(kit_dir))
    for name in ("ft", "ft2"):
        runner.reports_for(_model(_BASE), make_hf_folder(tmp_path / name))
    assert [r["argv"][0] for r in kit_record(kit_dir)] == ["scan", "scan"]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("url-unsafe/hf-endpoint") == 1
    said = [m for m in caplog.messages if "not compared with declared base" in m]
    assert len(said) == 2
    assert all("HF_ENDPOINT is not used (" in m and _BASE in m for m in said)
    assert all("s3cret" not in m for m in caplog.messages)


def test_offline_passes_no_hub_id_and_says_so_once(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir), offline=True)
    runner.reports_for(_model(_BASE, "openai-community/gpt2"), folder)
    assert [r["argv"][0] for r in kit_record(kit_dir)] == ["scan"]
    said = [m for m in caplog.messages if "not compared with declared base" in m]
    assert said == [
        "FILE=ft/model.safetensors: not compared with declared base model "
        f"{_BASE}, openai-community/gpt2 by provenancekit: offline mode is on, "
        "and the kit would fetch it from the Hub"
    ]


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
    _runner_of(write_fake_kit(kit_dir)).reports_for(_model(base), folder)
    compares = [r["argv"][6:] for r in kit_record(kit_dir) if r["argv"][0] == "compare"]
    assert compares == ([] if passed is None else [[passed]])
    refused = [m for m in caplog.messages if "not a Hugging Face model id" in m]
    assert len(refused) == (passed is None)
    assert all("\n" not in m and "\x1b" not in m for m in caplog.messages)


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
    assert runner.reports_for(_model(_BASE), folder) == []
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
    reports = runner.reports_for(_model(fmt=fmt), model_dir)
    said = [m for m in caplog.messages if "not scanned with provenancekit" in m]
    if why is None:
        (run,) = kit_record(kit_dir)
        assert run["argv"][4] == "--" and len(run["argv"]) == 6
        assert os.path.isabs(run["argv"][5])
        assert os.path.samefile(run["argv"][5], folder)
        assert len(reports) == 1 and said == []
    else:
        assert kit_record(kit_dir) == [] and reports == []
        assert len(said) == 1 and why in said[0]


@pytest.mark.parametrize(
    ("value", "error"),
    [
        ("yes", TypeError),
        (1, TypeError),
        (ProvenanceScanOptions, TypeError),
    ],
    ids=["string", "int", "class"],
)
def test_the_library_argument_takes_a_bool_or_the_options(
    value: object, error: type[Exception]
) -> None:
    with pytest.raises(error) as caught:
        provenance_scan_argument(value)
    assert code_of(caught.value) == "option-invalid"
    assert provenance_scan_argument(False) is None
    assert provenance_scan_argument(True) == ProvenanceScanOptions()


@pytest.mark.parametrize(
    ("fields", "error"),
    [
        ({"command": ""}, ValueError),
        ({"command": 3}, TypeError),
        ({"timeout": 0}, ValueError),
        ({"timeout": 604_801}, ValueError),
        ({"timeout": True}, TypeError),
        ({"timeout": 1.5}, TypeError),
    ],
    ids=["empty-command", "int-command", "zero", "over-7-days", "bool", "float"],
)
def test_the_options_are_checked(fields: dict[str, object], error: type) -> None:
    with pytest.raises(error) as caught:
        ProvenanceScanOptions(**fields)  # type: ignore[arg-type]
    assert code_of(caught.value) == "option-invalid"


def test_a_failed_run_is_said_with_its_stderr_neutralised(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir, "fail"))
    assert runner.reports_for(_model(), folder) == []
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
    assert _left_behind(tmp_path) == []


@pytest.mark.parametrize(
    ("scenario", "code", "ending"),
    [
        ("garbage", "json-malformed", "not valid JSON for the provenance report"),
        ("empty", "provenance-scan-unusable", "wrote no report; nothing read"),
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
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir, scenario))
    assert runner.reports_for(_model(), folder) == []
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
    assert runner.reports_for(_model(), folder) == []
    said = [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    assert [r.pitloom_code for r in said] == ["over-cap"]  # type: ignore[attr-defined]
    assert "stopped, not read" in said[0].getMessage()
    assert _left_behind(tmp_path) == []


def test_a_run_over_its_time_is_killed_with_what_it_started(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    runner = _runner_of(write_fake_kit(kit_dir, "hang"), timeout=4)
    assert runner.reports_for(_model(), folder) == []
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
    assert _left_behind(tmp_path) == []
