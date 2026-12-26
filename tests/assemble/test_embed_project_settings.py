# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What :func:`pitloom.embed.embed_wheel_sbom` takes from the configuration
and the project beside the wheel: the creators and tools, and a
``codemeta.json`` that cannot be read, said once for a batch.

See also: tests/assemble/test_embed_inert_config.py (the keys it does not act
on).
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.core.config import read_pitloom_config
from pitloom.embed import embed_wheel_sbom

from .conftest import _make_dummy_wheel

pytestmark = pytest.mark.platform  # files written and read


def _project(root: Path, table: str = "") -> Path:
    root.mkdir()
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "demo_pkg"\nversion = "1.0.0"\n{table}', encoding="utf-8"
    )
    return root


@pytest.mark.parametrize("beside", [True, False], ids=["project-dir", "standalone"])
@pytest.mark.parametrize("none", [False, True], ids=["tool", "no-tool"])
def test_the_library_embed_records_the_configured_creation(
    beside: bool, none: bool, tmp_path: Path
) -> None:
    project = _project(
        tmp_path / "p",
        '[[tool.pitloom.creator]]\nname = "Ann"\ntype = "person"\n'
        '[[tool.pitloom.creation-tool]]\nname = "Forge"\n'
        f"[tool.pitloom.creation]\nno-creation-tool = {str(none).lower()}\n",
    )
    wheel = _make_dummy_wheel(tmp_path / "dist", "demo_pkg", "1.0.0")
    if beside:
        embed_wheel_sbom(wheel, project_dir=project)
    else:
        config = read_pitloom_config(project / "pyproject.toml")
        embed_wheel_sbom(wheel, pitloom_config=config)
    with zipfile.ZipFile(wheel) as archive:
        (name,) = [n for n in archive.namelist() if "/sboms/" in n]
        graph = json.loads(archive.read(name))["@graph"]
    names = {(e["type"], e.get("name")) for e in graph}
    (info,) = [e for e in graph if e["type"] == "CreationInfo"]
    assert ("Person", "Ann") in names
    assert (("Tool", "Forge") in names) is not none
    assert ("createdUsing" in info) is not none


def test_a_broken_codemeta_json_is_said_once_for_a_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (_project(tmp_path / "p") / "codemeta.json").write_bytes(b"{")
    wheels = [
        str(_make_dummy_wheel(tmp_path / at, "demo_pkg", "1.0.0")) for at in ("a", "b")
    ]
    argv = ["loom", "embed-wheel", *wheels, "--project-dir", str(tmp_path / "p")]
    monkeypatch.setattr(sys, "argv", argv)
    assert __main__.main() == 0
    assert capsys.readouterr().err.count("FILE=codemeta.json: ") == 1
