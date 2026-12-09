# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The detector of a content type is the key ``detector`` of
``[tool.pitloom.content-type]`` and the argument ``content_type_detector``
on every surface (the CLI, the library API, ``setup.cfg``, the Hatchling
hook); the key ``method`` is an unknown key like any other, and is not read.

A surface *reads* a key when a value outside the choices is refused there.

See also: :mod:`tests.test_config_key_surfaces` (the unknown-key warning on
every surface) and :mod:`tests.core.test_config` (the key's values).
"""

from __future__ import annotations

import logging
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.core.config import (
    ContentTypeConfig,
    PitloomConfig,
    parse_pitloom_config,
)
from pitloom.core.config_cascade import ConfigOverrides
from pitloom.core.creation import CreationMetadata
from pitloom.messages import code_of
from tests.extract.conftest import make_hook
from tests.warning_helpers import logged_warnings, stderr_warnings

pytestmark = pytest.mark.platform

_PINNED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_HEAD = '[project]\nname = "demo"\nversion = "1.0.0"\n'
_CFG_HEAD = "[metadata]\nname = demo\nversion = 1.0\n"
_OFFLINE = ["--offline", "--creation-datetime", "2026-01-01T00:00:00Z"]
_HINT = "unknown key method; renamed to detector, use that key"
_UNKNOWN = f"[tool.pitloom.content-type]: {_HINT}"
_UNKNOWN_CFG = f"[tool:pitloom:content-type]: {_HINT}"
_REFUSED = "detector: must be one of auto, extension, magika, got a string 'bogus'"


def _toml(key: str) -> str:
    return f'{_HEAD}[tool.pitloom.content-type]\n{key} = "bogus"\n'


def _cfg(key: str) -> str:
    return f"{_CFG_HEAD}[tool:pitloom:content-type]\n{key} = bogus\n"


def _project(tmp_path: Path, text: str) -> Path:
    project = tmp_path / "p"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_text("", encoding="utf-8")
    name = "setup.cfg" if text.startswith("[metadata]") else "pyproject.toml"
    (project / name).write_text(text, encoding="utf-8")
    return project


def _unknown(messages: list[str]) -> list[str]:
    """Each unknown-key message from its table on, without its code."""
    found = [m for m in messages if "unknown key" in m]
    return [m[m.index("[tool") :].removesuffix(" [config-unknown-key]") for m in found]


def _hook(root: Path) -> None:
    hook = make_hook(str(root), {})
    build_data: dict[str, Any] = {}
    hook.initialize("standard", build_data)
    hook.finalize("standard", build_data, "")


@pytest.mark.parametrize(
    ("text", "table"),
    [(_toml("detector"), "[tool.pitloom.content-type]")]
    + [(_cfg("detector"), "[tool:pitloom:content-type]")],
    ids=["pyproject", "setup.cfg"],
)
def test_cli_reads_the_detector_key(
    text: str,
    table: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    argv = ["loom", "project", str(_project(tmp_path, text)), *_OFFLINE]
    monkeypatch.setattr(sys, "argv", argv)
    assert __main__.main() == 1
    err = capsys.readouterr().err
    assert f"{table} {_REFUSED} [config-invalid]" in err
    assert "unknown key" not in err


@pytest.mark.parametrize(
    ("text", "message"),
    [(_toml("method"), _UNKNOWN), (_cfg("method"), _UNKNOWN_CFG)],
    ids=["pyproject", "setup.cfg"],
)
def test_cli_method_key_is_unknown_and_not_read(
    text: str,
    message: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "o.json"
    argv = ["loom", "project", str(_project(tmp_path, text)), "-o", str(out)]
    monkeypatch.setattr(sys, "argv", [*argv, *_OFFLINE])
    assert __main__.main() == 0
    assert _unknown(stderr_warnings(capsys.readouterr().err)) == [message]
    assert out.is_file()


def test_library_reads_the_detector_key_only(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = _project(tmp_path, _toml("detector"))
    with pytest.raises(ValueError, match="detector: must be one of") as caught:
        generate_project_sbom(project, creation_metadata=_PINNED, offline=True)
    assert code_of(caught.value) == "config-invalid"
    (project / "pyproject.toml").write_text(_toml("method"), encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        generate_project_sbom(project, creation_metadata=_PINNED, offline=True)
    assert _unknown(logged_warnings(caplog)) == [_UNKNOWN]


def test_hatchling_hook_reads_the_detector_key_only(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        project = _project(Path(tmp), _toml("detector"))
        with pytest.raises(ValueError, match="detector: must be one of"):
            _hook(project)
        (project / "pyproject.toml").write_text(_toml("method"), encoding="utf-8")
        with caplog.at_level(logging.WARNING):
            _hook(project)
    assert _unknown(logged_warnings(caplog)) == [_UNKNOWN]


def test_parsed_config_keeps_the_default_under_the_method_key() -> None:
    old = {"tool": {"pitloom": {"content-type": {"method": "extension"}}}}
    new = {"tool": {"pitloom": {"content-type": {"detector": "extension"}}}}
    assert parse_pitloom_config(old).content_type.detector == "auto"
    assert parse_pitloom_config(new).content_type.detector == "extension"
    assert parse_pitloom_config(new).content_type_detector == "extension"


@pytest.mark.parametrize(
    ("factory", "old"),
    [
        (generate_project_sbom, {"content_type_method": "extension"}),
        (PitloomConfig, {"content_type_method": "extension"}),
        (ConfigOverrides, {"content_type_method": "extension"}),
        (ContentTypeConfig, {"method": "extension"}),
    ],
    ids=["generate_project_sbom", "PitloomConfig", "ConfigOverrides", "table"],
)
def test_library_refuses_the_old_argument_name(
    factory: Any, old: dict[str, str], tmp_path: Path
) -> None:
    args = (tmp_path,) if factory is generate_project_sbom else ()
    with pytest.raises(TypeError, match="unexpected keyword argument"):
        factory(*args, **old)
    assert not hasattr(ContentTypeConfig(), "method")
    assert ContentTypeConfig(detector="extension").detector == "extension"
    assert PitloomConfig(content_type_detector="extension").content_type == (
        ContentTypeConfig(detector="extension")
    )
