# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the commands do with a project whose file list was not read within its
limit: the SBOM says so, and an ID registry and an embed take nothing away.

See also: ``test_models_wheel_time_limit.py`` (the limit itself).
"""

from __future__ import annotations

import json
import sys
import zipfile
from functools import partial
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.core import discovery_limit
from pitloom.core._models_wheel import get_wheel_files
from tests._slow_listing import LONG_NAME, STARS, limit_past

pytestmark = [pytest.mark.platform, pytest.mark.own_process]

_LINE = "second file-discovery cap; file list not read [over-cap]"
_WHEN = ["--offline", "--creation-datetime", "2026-01-01T00:00:00Z"]


@pytest.fixture(name="project")
def _project(tmp_path: Path) -> Path:
    """A Hatchling project; its exclude pattern is slow on a long file name."""
    root = tmp_path / "p"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg/__init__.py").write_bytes(b"import json\n")
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = []\nbuild-backend = "hatchling.build"\n'
        b'[project]\nname = "pkg"\nversion = "1"\n'
        b'[tool.hatch.build]\nexclude = ["' + STARS.encode() + b'"]\n'
    )
    return root


def _slow(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    limit = limit_past(partial(_listed, project))
    (project / "pkg" / LONG_NAME).write_bytes(b"")
    monkeypatch.setattr(discovery_limit, "FILE_LIST_SECONDS", limit)


def _listed(project: Path) -> None:
    _merkle, files, cleanup = get_wheel_files(project)
    cleanup()
    assert files


def _loom(monkeypatch: pytest.MonkeyPatch, *args: str) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *args])
    assert main() == 0


def _files(sbom: Path) -> set[str]:
    graph = json.loads(sbom.read_bytes())["@graph"]
    return {e["name"] for e in graph if e["type"] == "software_File"}


def test_the_sbom_says_it_and_a_registry_keeps_its_entries(
    project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ids, sbom = tmp_path / "ids.json", tmp_path / "o.json"
    _loom(
        monkeypatch,
        "id",
        "generate",
        str(project / "pkg"),
        "-o",
        str(ids),
        "--project-dir",
        str(project),
    )
    command = ["project", str(project), "-o", str(sbom), "--id-registry", str(ids)]
    _loom(monkeypatch, *command, *_WHEN)
    assert "pkg/__init__.py" in _files(sbom)
    before = json.loads(ids.read_bytes())["elements"]["software_File"]
    assert "pkg/__init__.py" in before
    capsys.readouterr()
    _slow(project, monkeypatch)
    _loom(monkeypatch, *command, *_WHEN)
    assert capsys.readouterr().err.count(_LINE) == 1
    assert "pkg/__init__.py" not in _files(sbom)
    assert json.loads(ids.read_bytes())["elements"]["software_File"] == before
    outcome = "Outcome: failed | Reason: tool-failed | Reason-Class: fault"
    assert f"{outcome} | Note: file discovery, second limit " in sbom.read_text("utf-8")


def _wheel(path: Path) -> Path:
    info = "pkg-1.dist-info"
    metadata = b"Metadata-Version: 2.1\nName: pkg\nVersion: 1\n"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("pkg/__init__.py", b"import json\n")
        zf.writestr(f"{info}/METADATA", metadata)
        zf.writestr(f"{info}/WHEEL", b"Wheel-Version: 1.0\nTag: py3-none-any\n")
        zf.writestr(f"{info}/RECORD", b"")
    return path


def _embedded(wheel: Path) -> list[dict[str, Any]]:
    with zipfile.ZipFile(wheel) as zf:
        (name,) = [n for n in zf.namelist() if "/sboms/" in n]
        graph: list[dict[str, Any]] = json.loads(zf.read(name))["@graph"]
    return graph


def test_an_embed_lists_the_files_of_the_wheel(
    project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """They have a hash all the same; each SBOM of the batch says that the
    project's own list was not read, as ``loom project`` does."""
    wheels = [_wheel(tmp_path / f"pkg-1-{tag}-none-any.whl") for tag in ("py2", "py3")]
    command = ["embed-wheel", *map(str, wheels), "--project-dir", str(project)]
    _loom(monkeypatch, *command, *_WHEN)
    before = [_embedded(wheel) for wheel in wheels]
    assert _LINE not in capsys.readouterr().err
    wheels = [_wheel(wheel) for wheel in wheels]
    _slow(project, monkeypatch)
    _loom(monkeypatch, *command, *_WHEN)
    assert capsys.readouterr().err.count(_LINE) == 1
    outcome = "Outcome: failed | Reason: tool-failed | Reason-Class: fault | Note: file"
    for read, graph in zip(before, map(_embedded, wheels), strict=True):
        names = {e["name"] for e in graph if e["type"] == "software_File"}
        assert "pkg/__init__.py" in names
        assert outcome in json.dumps(graph) and outcome not in json.dumps(read)
        assert _package_hash(graph) == _package_hash(read) != []


def _package_hash(graph: list[dict[str, Any]]) -> Any:
    (package,) = [
        e for e in graph if e["type"] == "software_Package" and e["name"] == "pkg"
    ]
    return package.get("verifiedUsing", [])
