# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A test on each surface that can print a 0.25.2 message:
``file-unreadable/not-declared-encoding`` (the usage scan: CLI ``project`` and
``generate``, the library and the Hatchling hook, which runs the scan when
``scan-model-usage = true``) and ``model-field-invalid/own-base`` (a Hub model
whose card names itself as base: CLI ``model`` and ``generate``, the library).

See also: tests/extract/scanner/test_usage_encoding.py (the decoding),
tests/messages/test_file_unreadable.py (the catalogue entry) and
tests/assemble/test_ai_base_model.py (the lineage).
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from tests.assemble.test_scan_model_usage import _MODEL, _project
from tests.extract.conftest import make_hook
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

pytestmark = pytest.mark.platform

_ENCODING_CODE = "file-unreadable/not-declared-encoding"
_ENCODING_MESSAGE = (
    "FILE=demo/bad.py: could not read for usage scanning; not text of "
    "the encoding its coding cookie names: 'charmap' codec can't decode byte "
    "0x81 in position 45: character maps to <undefined>"
)
_ENCODING_LINE = f"WARNING: {_ENCODING_MESSAGE} [{_ENCODING_CODE}]"
_BASE_CODE = "model-field-invalid/own-base"
_BASE_MESSAGE = (
    "FORMAT=huggingface FILE=https://huggingface.co/acme/model: base "
    "model is the model itself; no descendantOf relationship"
)
_BASE_LINE = f"WARNING: {_BASE_MESSAGE} [{_BASE_CODE}]"


def _bad_script_project(tmp: Path) -> Path:
    """A project whose script says cp1252 and holds 0x81, which cp1252 lacks."""
    root = _project(tmp, True)
    (root / "demo" / "bad.py").write_bytes(
        b"# coding: cp1252\nopen('" + _MODEL.encode() + b"')  # \x81\n"
    )
    return root


def _cli_stderr(
    argv: list[str], mp: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> list[str]:
    mp.setattr(sys, "argv", ["loom", *argv])
    assert __main__.main() == 0
    return capsys.readouterr().err.splitlines()


def _coded(caplog: pytest.LogCaptureFixture, code: str) -> list[tuple[str, str]]:
    return [
        (r.levelname, r.getMessage())
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == code
    ]


@pytest.mark.parametrize("command", ["project", "generate"])
def test_cli_says_a_script_not_in_its_declared_encoding(
    command: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = _bad_script_project(tmp_path)
    argv = [command, str(project), "-o", str(tmp_path / "o.json"), "--offline"]
    lines = _cli_stderr(argv, monkeypatch, capsys)
    assert [ln for ln in lines if _ENCODING_CODE in ln] == [_ENCODING_LINE]


def test_library_says_a_script_not_in_its_declared_encoding(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = _bad_script_project(tmp_path)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        generate_project_sbom(project, offline=True, scan_model_usage=True)
    assert _coded(caplog, _ENCODING_CODE) == [("WARNING", _ENCODING_MESSAGE)]


def test_hook_scans_usage_and_says_a_script_not_in_its_declared_encoding(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = _bad_script_project(tmp_path)
    hook = make_hook(str(project), {})
    build_data: dict[str, Any] = {}
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        hook.initialize("standard", build_data)
    hook.finalize("standard", build_data, "")
    assert _coded(caplog, _ENCODING_CODE) == [("WARNING", _ENCODING_MESSAGE)]


@pytest.mark.parametrize("command", ["model", "generate"])
def test_cli_says_a_hub_model_is_its_own_base(
    command: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    argv = [command, "acme/model", "-o", str(tmp_path / "o.json")]
    with _patch_hf_calls(card_data={"base_model": "acme/model"}):
        lines = _cli_stderr(argv, monkeypatch, capsys)
    assert [ln for ln in lines if _BASE_CODE in ln] == [_BASE_LINE]


def test_library_says_a_hub_model_is_its_own_base(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with _patch_hf_calls(card_data={"base_model": "acme/model"}):
        generate_model_sbom("acme/model")
    assert _coded(caplog, _BASE_CODE) == [("WARNING", _BASE_MESSAGE)]
