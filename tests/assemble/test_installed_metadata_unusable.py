# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed package whose metadata file gives nothing
(:mod:`pitloom.extract._installed_metadata`): a project's dependency stays
without a version, an environment's package is left out, and one
``installed-metadata-unusable`` line names the file on each route.

See also: tests/extract/test_installed_metadata.py (the look through the path)
and tests/assemble/test_deps_resolution_pins.py (the version cascade).
"""

from __future__ import annotations

import errno
import json
import os
import subprocess
from contextlib import nullcontext
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom import generate_project_sbom
from pitloom.extract.env import read_environment
from tests._code_records import coded
from tests._unreadable import refused

pytestmark = pytest.mark.platform

_CODE = "installed-metadata-unusable"
_WHOLE = b"Metadata-Version: 2.1\nName: Loom.Dep\nVersion: 1.0\n"
_DENIED = os.strerror(errno.EACCES)
_MISSING = os.strerror(errno.ENOENT)


def _install(
    site: Path, content: bytes | None, info: str = "loom_dep-1.0.dist-info"
) -> Path:
    """The metadata file of an installed ``loom-dep`` holding *content*
    (``None``: not there)."""
    file = site / info / ("METADATA" if info.endswith("dist-info") else "PKG-INFO")
    file.parent.mkdir(parents=True)
    if content is not None:
        file.write_bytes(content)
    return file


def _graph(tmp_path: Path, *dependencies: str) -> list[dict[str, Any]]:
    project = tmp_path / "p"
    project.mkdir()
    (project / "demo.py").write_text("", encoding="utf-8")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        f'version = "1"\ndependencies = {json.dumps(dependencies)}\n',
        encoding="utf-8",
    )
    graph: list[dict[str, Any]] = json.loads(
        generate_project_sbom(project, offline=True)
    )["@graph"]
    return [e for e in graph if e["type"] == "software_Package"]


#: What the file holds, whether the system refuses it, and why it gives
#: nothing: ``None`` for a whole one.
_FILES: dict[str, tuple[bytes | None, bool, str | None]] = {
    "refused": (_WHOLE, True, f"could not read ({_DENIED})"),
    "missing": (None, False, f"could not read ({_MISSING})"),
    "not-utf8": (_WHOLE + b"Summary: caf\xe9\n", False, "could not read ('utf-8' "),
    "empty": (b"", False, "declares no "),
    "whole": (_WHOLE, False, None),
}


@pytest.mark.parametrize("dependency", ["loom-dep", "Loom_Dep>=1", "loom-dep==1.0"])
@pytest.mark.parametrize("case", _FILES)
def test_a_dependency_is_kept_without_a_version(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    case: str,
    dependency: str,
) -> None:
    """Named twice, said once; its version is not asked for when pinned."""
    content, deny, why = _FILES[case]
    file = _install(tmp_path / "site", content)
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    with refused(file, monkeypatch) if deny else nullcontext():
        packages = _graph(tmp_path, dependency, f"{dependency}; python_version > '3'")
    (found,) = [p for p in packages if p["name"].lower().startswith("loom")]
    known = why is None or "==" in dependency
    assert found.get("software_packageVersion") == ("1.0" if known else None)
    said = [text for code, text in coded(caplog) if code == _CODE]
    if known:
        assert not said
        return
    (line,) = said
    assert line.startswith(f"FILE={file}: {why}")
    assert line.endswith("kept without a version")


@pytest.mark.parametrize("case", _FILES)
@pytest.mark.parametrize("info", ["loom_dep-1.0.dist-info", "loom_dep.egg-info"])
def test_an_environments_package_is_left_out(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    case: str,
    info: str,
) -> None:
    """pipdeptree lists no package without a name; one it lists (another
    copy on the path) is not said to be left out."""
    content, deny, why = _FILES[case]
    file = _install(tmp_path / "site", content, info)
    _install(tmp_path / "again", None, info)
    monkeypatch.setattr("sys.path", [str(tmp_path / "site"), str(tmp_path / "again")])
    listed = {"package": {"key": "loom-dep", "package_name": "loom-dep"}}
    for tree in ([], [listed]):
        result = subprocess.CompletedProcess([], 0, json.dumps(tree), "")
        with (
            refused(file, monkeypatch) if deny else nullcontext(),
            mock.patch("subprocess.run", autospec=True, return_value=result),
        ):
            assert read_environment()[1] == tree
    ((code, line),) = coded(caplog)  # none for the listed one
    assert code == _CODE
    # A whole copy's name is pipdeptree's to list: only the broken one is said.
    named = tmp_path / "again" / info / file.name if why is None else file
    assert line.startswith(f"FILE={named}: {why or 'could not read ('}")
    assert line.endswith("package loom-dep left out of the SBOM")
