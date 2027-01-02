# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The default name of an SBOM is one on every surface, whatever way the version
is written; a name the user gives stays as given.

See also: tests/core/test_file_names.py (the rule).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from hatchling.metadata.core import ProjectMetadata
from hatchling.plugin.manager import PluginManager

from pitloom.plugins._hatch_document import default_hook_sbom_basename
from tests._wheel_fixtures import make_wheel, run_cli

pytestmark = pytest.mark.platform

_VERSION = "1.0.0-RC1"
_DEFAULT = "my_demo-1.0.0rc1"


def _pyproject(root: Path) -> None:
    (root / "my_demo").mkdir()
    (root / "my_demo" / "__init__.py").write_bytes(b"")
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        f'[project]\nname = "My-Demo"\nversion = "{_VERSION}"\n',
        encoding="utf-8",
    )


def _setup_cfg(root: Path) -> None:
    (root / "setup.cfg").write_text(
        f"[metadata]\nname = My-Demo\nversion = {_VERSION}\n", encoding="utf-8"
    )


@pytest.mark.parametrize("write", [_pyproject, _setup_cfg])
def test_project(
    write: object,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert callable(write)
    write(tmp_path)
    monkeypatch.chdir(tmp_path)
    ran = run_cli(monkeypatch, capsys, "project", ".", "--offline")
    assert ran.status == 0
    assert ran.out == [f"PITLOOM_SBOM_OUTPUT_PATH={_DEFAULT}.spdx3.json"]
    assert (tmp_path / f"{_DEFAULT}.spdx3.json").is_file()


def test_hook(tmp_path: Path) -> None:
    _pyproject(tmp_path)
    metadata = ProjectMetadata(str(tmp_path), PluginManager())
    assert default_hook_sbom_basename(metadata) == _DEFAULT


@pytest.mark.parametrize(
    ("option", "name"),
    [([], _DEFAULT), (["--sbom-basename", "My-1.0-RC1"], "My-1.0-RC1")],
    ids=["default", "given"],
)
def test_embed_wheel(
    option: list[str],
    name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    wheel = make_wheel(tmp_path, name="my_demo", version=_VERSION)
    ran = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--offline", *option)
    assert ran.status == 0
    (line,) = ran.out
    assert line.endswith(f".dist-info/sboms/{name}.spdx3.json")
