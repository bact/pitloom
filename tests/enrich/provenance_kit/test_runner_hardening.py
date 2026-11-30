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

import json
import logging
import subprocess  # nosec B404
import tempfile
import types
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import bounded_run
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.base_model import BaseModelReference, hub_model_id
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import _kit_executable, _runner
from pitloom.enrich.provenance_kit._kit_executable import executable_refusal, find_kit
from pitloom.enrich.provenance_kit._runner import KitRunner
from pitloom.messages import CodedRuntimeError, CodedValueError, code_of
from tests._author_routes import CREATED, isolate
from tests._fake_kit import (
    CHATTY_LAST,
    KIT_TOKEN,
    kit_record,
    write_fake_kit,
)
from tests._model_fixtures import make_hf_folder
from tests._provenance_kit import capture_json
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform  # processes, paths

_REFUSED = "provenance-scan-unusable/kit-command"


def _model(*references: BaseModelReference) -> AiModelMetadata:
    return AiModelMetadata(
        name="ft",
        format_info=AiModelFormatInfo(
            file_name="model.safetensors",
            physical_path="ft/model.safetensors",
            model_format=AiModelFormat.SAFETENSORS,
        ),
        base_models=list(references) or None,
    )


@pytest.fixture(name="kit_dir")
def _kit_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    return tmp_path / "kit"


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
    monkeypatch.setattr(_kit_executable, "which", lambda _name: str(planted))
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
    assert runner.reports_for(_model(), folder) == []
    relayed = [
        r for r in caplog.records if r.getMessage().startswith("provenancekit: ")
    ]
    assert relayed and all(r.levelname == "WARNING" for r in relayed)
    assert relayed[-1].getMessage() == "provenancekit: " + CHATTY_LAST.decode()
    assert all(KIT_TOKEN[5:] not in m for m in caplog.messages)


@pytest.mark.parametrize(
    ("raw", "dropped", "kept"),
    [
        (b"cut\nwhole\n", 0, b"cut\nwhole\n"),
        (b"cut\nwhole\n", 7, b"whole\n"),
        (b"no line end at all", 7, b""),
        (b"\nwhole", 7, b"whole"),
    ],
    ids=["not-cut", "cut", "one-cut-line", "cut-at-a-line-start"],
)
def test_a_cut_tail_starts_at_a_whole_line(
    raw: bytes, dropped: int, kept: bytes
) -> None:
    # pylint: disable-next=protected-access
    assert _runner._whole_lines(raw, dropped) == kept


#: References each Hub-id decider must classify alike.
_REFERENCES = (
    BaseModelReference("owner/name"),
    BaseModelReference("gpt2"),
    BaseModelReference("https://huggingface.co/owner/page"),
    BaseModelReference("http://huggingface.co/owner/plain"),
    BaseModelReference("https://huggingface.co/datasets/o/d"),
    BaseModelReference("https://evil.example/owner/name"),
    BaseModelReference("My Base Model", repo_url="https://huggingface.co/o/repo"),
    BaseModelReference("Other", repo_url="https://github.com/o/r"),
    BaseModelReference("owner/../name"),
    BaseModelReference("-owner/name"),
    BaseModelReference("owner/na me"),
)


def test_the_kit_and_the_hub_reads_tell_a_hub_id_alike() -> None:
    """Drift guard: the runner's compare list is hub_model_id's verdict."""
    # pylint: disable-next=protected-access
    hub, other = _runner._base_ids(_model(*_REFERENCES))
    expected = [hub_model_id(r) for r in _REFERENCES]
    assert hub == [h for h in expected if h is not None]
    assert other == [
        r.model_id for r, h in zip(_REFERENCES, expected, strict=True) if h is None
    ]
    assert "o/repo" in hub  # the stated repository, as the Hub reads take it


def test_an_operand_still_passes_the_strict_grammar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whatever the shared decider says, an option is never an operand."""
    monkeypatch.setattr(_runner, "hub_model_id", lambda _r: "--trust-remote-code")
    # pylint: disable-next=protected-access
    assert _runner._base_ids(_model(BaseModelReference("x/y"))) == ([], ["x/y"])


def test_a_lone_surrogate_in_a_run_s_report_is_written_as_text(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The run goes on: its report read, the surrogate as six characters,
    said once (text-malformed); its digest taken."""
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, "surrogate")),
        offline=False,
    )
    (report,) = runner.reports_for(_model(), folder)
    assert report.model_info is not None
    assert report.model_info.model_type == "\\ud800"
    assert report.candidates[0].other.family_name == "x\\udc00"
    assert len(report.sha256) == 64
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("text-malformed") == 1
    assert len(kit_record(kit_dir)) == 1


@pytest.mark.parametrize("route", ["report-file", "run"])
def test_a_lone_surrogate_in_a_report_reaches_a_valid_sbom_as_text(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
) -> None:
    """End to end: the SBOM is written (its kit annotation is RFC 8785
    JSON, which no lone surrogate can enter), schema-valid, the surrogate
    as the text \\udXXX, said once."""
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    folder = make_hf_folder(tmp_path / "ft")
    options: dict[str, object] = {}
    if route == "run":
        kit = write_fake_kit(kit_dir, "surrogate")
        options["provenance_scan"] = ProvenanceScanOptions(command=kit)
    else:
        data = capture_json("scan-confirmed.json")
        data["model_info"]["model_path"] = str(folder)
        data["model_info"]["param_bucket"] = "<=1B\ud800"
        report = tmp_path / "kit.json"
        report.write_bytes(json.dumps(data).encode("utf-8"))
        assert b"\\ud800" in report.read_bytes()
        options["provenance_report"] = report
    sbom = generate_model_sbom(
        folder,
        offline=True,
        creation_metadata=CREATED,
        **options,  # type: ignore[arg-type]
    )
    statements = [
        json.loads(e["statement"])
        for e in json.loads(sbom)["@graph"]
        if e["type"] == "Annotation" and '"model-provenance-kit"' in e["statement"]
    ]
    assert [st["mpk.param_bucket"] for st in statements] == ["<=1B\\ud800"]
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
        runner.reports_for(_model(), folder)
    assert code_of(caught.value) == "provenance-scan-unusable/start"
    text = str(caught.value)
    assert ": could not be started as the provenance kit: " in text
    assert "\n" not in text and runner.executable in text
    assert caught.value.__cause__ is error
    assert not [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ft", "kit"]


def test_a_failure_after_the_start_is_a_warning_not_a_start_failure(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A read the system refuses once the kit runs: the run gave no report,
    said as a WARNING; the program is killed, the run goes on."""
    folder = make_hf_folder(tmp_path / "ft")
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, "report")),
        offline=False,
    )
    monkeypatch.setattr(
        bounded_run, "_read_capped", _raising(OSError(5, "Input/output error"))
    )
    assert runner.reports_for(_model(), folder) == []
    (said,) = [r for r in caplog.records if getattr(r, "pitloom_code", None)]
    assert said.levelname == "WARNING"
    assert said.pitloom_code == "provenance-scan-unusable"  # type: ignore[attr-defined]
    assert said.getMessage().endswith(
        ": failed while it ran: Input/output error; no report read"
    )
    assert "could not be started" not in said.getMessage()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ft", "kit"]


def _raising(error: OSError) -> Callable[..., NoReturn]:
    def _raise(*_args: object, **_kwargs: object) -> NoReturn:
        raise error

    return _raise
