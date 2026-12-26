# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom env`` with another environment active than the one Pitloom runs in:
what is said of each package is read where ``pipdeptree`` lists it.

See also: tests/core/test_installed_packages.py (the lookup).
"""

from __future__ import annotations

import importlib.metadata
import json
import logging
import os
import subprocess
import sys
import venv
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_env_sbom
from pitloom.core.project import ProjectMetadata
from pitloom.extract.env import Environment, packages_path

pytestmark = pytest.mark.platform

_CODE = "environment-ambiguous"
#: Installed where the tests run, and its version there.
_NAME = "packaging"
_HERE = importlib.metadata.version(_NAME)
_NOTICE = "Copyright (c) 2001 Someone Active"

_Said = list[str]


def _install(site: Path, version: str, *, stated: bool = True) -> None:
    """:data:`_NAME` in *site*, of details no release of it has."""
    info = site / f"{_NAME}-{version}.dist-info"
    (info / "licenses").mkdir(parents=True)
    (info / "licenses" / "LICENSE").write_bytes(_NOTICE.encode() + b"\n")
    lines = [
        "Metadata-Version: 2.4",
        f"Name: {_NAME}",
        *([f"Version: {version}"] if stated else []),
        "Summary: of the active one",
        "Author: Someone Active",
        "License-Expression: Zlib",
        "License-File: LICENSE",
    ]
    (info / "METADATA").write_bytes("\n".join([*lines, "", ""]).encode())
    record = f"{info.name}/METADATA,,\n{info.name}/licenses/LICENSE,,\n"
    (info / "RECORD").write_bytes(record.encode())


def _python_in(folder: Path) -> str:
    return str(folder / Path(sys.executable).name)


def _answer(site: Path, python: str, version: str) -> Callable[..., object]:
    """``subprocess.run`` of a ``pipdeptree`` that describes the environment
    of *python*, and of that interpreter asked for its path (*site*)."""

    def run(argv: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        if "pipdeptree" not in argv:
            assert argv[0] == python
            return subprocess.CompletedProcess(
                argv, 0, json.dumps([str(site)]).encode()
            )
        package = {
            "key": _NAME,
            "package_name": _NAME,
            "installed_version": version,
        }
        listed = json.dumps([{"package": package, "dependencies": []}])
        stderr = b"(resolved python: " + os.fsencode(python) + b")\n"
        return subprocess.CompletedProcess(argv, 0, listed.encode(), stderr)

    return run


def _sbom(caplog: pytest.LogCaptureFixture) -> tuple[str, _Said]:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        text = generate_env_sbom(offline=True)
    said = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == _CODE
    ]
    return text, said


def _package(text: str) -> dict[str, Any]:
    graph = json.loads(text)["@graph"]
    found: dict[str, Any] = next(
        e for e in graph if e["type"] == "software_Package" and e["name"] == _NAME
    )
    return found


@pytest.mark.parametrize(
    "version", [_HERE, "0.0.1"], ids=["same-version", "other-version"]
)
def test_the_details_are_of_the_active_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    version: str,
) -> None:
    site, python = tmp_path / "site", _python_in(tmp_path / "active")
    _install(site, version)
    monkeypatch.setattr(subprocess, "run", _answer(site, python, version))
    text, said = _sbom(caplog)
    package = _package(text)
    assert package["software_packageVersion"] == version
    assert package["description"] == "of the active one"
    assert package["software_copyrightText"] == _NOTICE
    names = {e.get("name") for e in json.loads(text)["@graph"]}
    assert "Someone Active" in names
    assert '"Zlib"' in text
    assert len(said) == 1 and Path(python).name in said[0]
    # Neither where it is, nor how it is spelt in JSON.
    assert tmp_path.name not in text


def test_a_package_not_found_there_has_no_details_of_pitlooms_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    python = _python_in(tmp_path / "active")
    monkeypatch.setattr(subprocess, "run", _answer(tmp_path / "gone", python, _HERE))
    package = _package(_sbom(caplog)[0])
    assert package["software_packageVersion"] == _HERE
    assert "description" not in package


def test_a_version_that_is_none_is_looked_up_there_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The file there holds U+FFFD too, so that file's own line says it; the
    one of Pitloom's environment holds a version."""
    site, python = tmp_path / "site", _python_in(tmp_path / "active")
    _install(site, "1\ufffd")
    monkeypatch.setattr(subprocess, "run", _answer(site, python, "1\ufffd"))
    package = _package(_sbom(caplog)[0])
    assert "software_packageVersion" not in package
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert "environment-unreadable/package" not in codes


@pytest.mark.parametrize("linked", [False, True], ids=["as-is", "by-a-link"])
def test_the_active_one_can_be_pitlooms_own(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, linked: bool
) -> None:
    """``pipdeptree`` names the interpreter also then: no line, and the lookup
    of the running interpreter."""
    folder = Path(sys.executable).parent
    if linked:
        link = tmp_path / "link"
        try:
            link.symlink_to(folder, target_is_directory=True)
        except OSError:
            pytest.skip("no symbolic links here")
        folder = link
    environment = Environment(
        ProjectMetadata(name="x"), [], str(folder / "another-name")
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert packages_path(environment) is None
    assert not caplog.records


@pytest.mark.parametrize(
    "variable",
    [
        "VIRTUAL_ENV",
        pytest.param(
            "CONDA_PREFIX",
            marks=pytest.mark.skipif(
                os.name == "nt", reason="conda has python.exe elsewhere than venv"
            ),
        ),
    ],
)
def test_live_pipdeptree_describes_the_active_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    variable: str,
) -> None:
    """The real tool, with its own words for the interpreter it took."""
    active = tmp_path / "active"
    venv.create(active, with_pip=False)
    site = next(active.rglob("site-packages"))
    _install(site, "0.0.1")
    for name in ("VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONPATH"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(variable, str(active))
    text, said = _sbom(caplog)
    assert _package(text)["description"] == "of the active one"
    assert len(said) == 1
    assert "active" in said[0]
