# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom env`` with another environment active than the one Pitloom runs in:
what is said of each package is read where ``pipdeptree`` lists it.

See also: tests/core/test_installed_packages.py (the lookup).
"""

from __future__ import annotations

import contextlib
import importlib.metadata
import json
import logging
import os
import re
import subprocess
import sys
import venv
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_env_sbom, generate_project_sbom
from pitloom.core.project import ProjectMetadata
from pitloom.extract import env, env_left_out
from pitloom.extract.env import Environment, packages_path, read_environment
from tests._code_records import coded
from tests._installed_dependency import DEP, INFO, demo_project, install
from tests._symlink import CAN_SYMLINK
from tests._unreadable import refused

pytestmark = pytest.mark.platform

_CODE = "environment-ambiguous"
_NO_PATH = "environment-unreadable/search-path"
#: Installed where the tests run, and its version there.
_NAME = "packaging"
_HERE = importlib.metadata.version(_NAME)
_NOTICE = "Copyright (c) 2001 Someone Active"

#: The text of a licence that the one installed here is not under.
_ISC = """ISC License

Copyright (c) 2001 Someone Active

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND
FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS
OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER
TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF
THIS SOFTWARE.
"""

_Said = list[str]


def _patch_runs(monkeypatch: pytest.MonkeyPatch, run: object) -> None:
    """Have *run* stand for every program the environment is asked by."""
    monkeypatch.setattr(env, "run_timed", run)
    monkeypatch.setattr(env_left_out, "run_timed", run)


def _install(site: Path, version: str, licence: str | None = None) -> None:
    """:data:`_NAME` in *site*, of details no release of it has."""
    info = site / f"{_NAME}-{version}.dist-info"
    (info / "licenses").mkdir(parents=True)
    text = licence or f"{_NOTICE}\n"
    (info / "licenses" / "LICENSE").write_bytes(text.encode())
    lines = [
        "Metadata-Version: 2.4",
        f"Name: {_NAME}",
        f"Version: {version}",
        "Summary: of the active one",
        "Author: Someone Active",
        *([] if licence else ["License-Expression: Zlib"]),
        "License-File: LICENSE",
    ]
    (info / "METADATA").write_bytes("\n".join([*lines, "", ""]).encode())
    record = f"{info.name}/METADATA,,\n{info.name}/licenses/LICENSE,,\n"
    (info / "RECORD").write_bytes(record.encode())


def _python_in(folder: Path) -> str:
    return str(folder / Path(sys.executable).name)


def _answer(
    site: Path, python: str, version: str, name: str = _NAME
) -> Callable[..., object]:
    """``subprocess.run`` of a ``pipdeptree`` that describes the environment
    of *python*, and of that interpreter asked for its path (*site*)."""

    def run(argv: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        if "pipdeptree" not in argv:
            assert argv[0] == python
            return subprocess.CompletedProcess(
                argv, 0, json.dumps([str(site)]).encode()
            )
        package = {
            "key": name,
            "package_name": name,
            "installed_version": version,
        }
        listed = json.dumps([{"package": package, "dependencies": []}])
        stderr = b"(resolved python: " + os.fsencode(python) + b")\n"
        return subprocess.CompletedProcess(argv, 0, listed.encode(), stderr)

    return run


def _codes(caplog: pytest.LogCaptureFixture) -> list[str | None]:
    return [getattr(r, "pitloom_code", None) for r in caplog.records]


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
    _patch_runs(monkeypatch, _answer(site, python, version))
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
    _patch_runs(monkeypatch, _answer(tmp_path / "gone", python, _HERE))
    package = _package(_sbom(caplog)[0])
    assert package["software_packageVersion"] == _HERE
    assert "description" not in package
    assert _NO_PATH not in _codes(caplog)


def test_a_licence_file_is_read_there_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The one of the same version where Pitloom runs is of another licence."""
    site, python = tmp_path / "site", _python_in(tmp_path / "active")
    _install(site, _HERE, _ISC)
    _patch_runs(monkeypatch, _answer(site, python, _HERE))
    text = _sbom(caplog)[0]
    found = {
        e["simplelicensing_licenseExpression"]
        for e in json.loads(text)["@graph"]
        if "simplelicensing_licenseExpression" in e
    }
    assert found == {"ISC"}


@pytest.mark.parametrize("broken", ["both", "own", "active"])
@pytest.mark.parametrize(
    "file",
    [
        "RECORD",
        pytest.param(
            "METADATA",
            marks=pytest.mark.skipif(not CAN_SYMLINK, reason="needs symlinks"),
        ),
    ],
)
def test_an_unread_file_is_said_of_the_environment_it_is_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    file: str,
    broken: str,
) -> None:
    """The system refuses ``RECORD``, or ``METADATA`` is a link to itself:
    ``loom env`` names the active environment's, ``loom project`` the one of
    where Pitloom runs, and neither the other's."""
    sites = {one: install(tmp_path / one, "", {}) for one in ("own", "active")}
    damaged = {
        one: site / INFO / file
        for one, site in sites.items()
        if broken in (one, "both")
    }
    monkeypatch.syspath_prepend(str(sites["own"]))
    python = _python_in(tmp_path / "bin")
    answer = _answer(sites["active"], python, "1.0", DEP)
    project = demo_project(tmp_path)
    for path in damaged.values() if file == "METADATA" else ():
        path.unlink()
        path.symlink_to(path)

    def blamed(sbom: Callable[[], str]) -> list[str]:
        caplog.clear()
        with contextlib.ExitStack() as stack:
            for path in damaged.values() if file == "RECORD" else ():
                stack.enter_context(refused(path, monkeypatch))
            sbom()
        code = "installed-metadata-unusable/package"
        said = [message for which, message in coded(caplog) if which == code]
        return [
            one
            for message in said
            for one, site in sites.items()
            if str(site / INFO / file) in message
        ]

    assert blamed(lambda: generate_project_sbom(project, offline=True)) == [
        one for one in damaged if one == "own"
    ]
    _patch_runs(monkeypatch, answer)
    assert blamed(lambda: generate_env_sbom(offline=True)) == [
        one for one in damaged if one == "active"
    ]


def test_an_interpreter_that_gives_no_path_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing is taken from Pitloom's own environment instead."""
    python = _python_in(tmp_path / "active")
    answer = _answer(tmp_path, python, _HERE)

    def run(argv: list[str], **more: object) -> object:
        if "pipdeptree" not in argv:
            raise subprocess.CalledProcessError(1, argv)
        return answer(argv, **more)

    _patch_runs(monkeypatch, run)
    text, said = _sbom(caplog)
    assert "description" not in _package(text)
    assert len(said) == 1
    assert _codes(caplog).count(_NO_PATH) == 1


@pytest.mark.parametrize("folder", ["Jos\u00e9", "a\nb"], ids=["latin", "newline"])
def test_any_spelling_of_the_path_is_read(
    monkeypatch: pytest.MonkeyPatch, folder: str
) -> None:
    """``pipdeptree`` is asked for UTF-8, whatever the locale's encoding."""
    python = f"/x/{folder}/bin/python"

    def run(argv: list[str], **more: Any) -> subprocess.CompletedProcess[bytes]:
        stderr = f"(resolved python: {python})\r\nmore (or less)\n"
        encoding = more["env"]["PYTHONIOENCODING"]
        return subprocess.CompletedProcess(argv, 0, b"[]", stderr.encode(encoding))

    monkeypatch.setenv("PYTHONIOENCODING", "cp1252")
    _patch_runs(monkeypatch, run)
    assert read_environment().python == python


def test_a_version_that_is_none_is_looked_up_there_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The file there holds U+FFFD too, so that file's own line says it; the
    one of Pitloom's environment holds a version."""
    site, python = tmp_path / "site", _python_in(tmp_path / "active")
    _install(site, "1\ufffd")
    _patch_runs(monkeypatch, _answer(site, python, "1\ufffd"))
    package = _package(_sbom(caplog)[0])
    assert "software_packageVersion" not in package
    assert "environment-unreadable/package" not in _codes(caplog)


@pytest.mark.parametrize("active", ["VIRTUAL_ENV", "CONDA_PREFIX", None])
@pytest.mark.parametrize("inner", env.INTERPRETERS)
def test_a_pipdeptree_that_names_no_interpreter_is_told_which(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, active: str | None, inner: str
) -> None:
    """One that says it in other words: the list is of the interpreter the
    details are read from. A folder without one is passed over, and the current
    directory is none; ``VIRTUAL_ENV`` goes first."""
    python = tmp_path / "active" / inner
    python.parent.mkdir(parents=True)
    python.write_bytes(b"")
    (tmp_path / "none" / inner).parent.mkdir(parents=True)
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path / "none"))
    monkeypatch.chdir(tmp_path / "active")
    if active == "VIRTUAL_ENV":
        other = tmp_path / "conda" / inner
        other.parent.mkdir(parents=True)
        other.write_bytes(b"")
        monkeypatch.setenv("CONDA_PREFIX", str(tmp_path / "conda"))
    if active:
        monkeypatch.setenv(active, str(tmp_path / "active"))
    asked = []

    def run(argv: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        asked.append(argv[3:])
        return subprocess.CompletedProcess(argv, 0, b"[]", b"using another\n")

    _patch_runs(monkeypatch, run)
    found = read_environment().python
    if active:
        assert os.path.samefile(found, python)
        assert asked == [["--json"], ["--json", "--python", found]]
    else:
        assert (found, asked) == (sys.executable, [["--json"]])


def test_pitlooms_own_active_environment_is_listed_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    python = tmp_path / env.INTERPRETERS[0]
    python.parent.mkdir()
    python.write_bytes(b"")
    monkeypatch.setattr(sys, "executable", str(python.with_name("python3")))
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path))
    asked = []

    def run(argv: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        asked.append(argv)
        return subprocess.CompletedProcess(argv, 0, b"[]", b"")

    _patch_runs(monkeypatch, run)
    environment = read_environment()
    assert packages_path(environment, ["x"]) is None
    assert len(asked) == 1


def test_live_pipdeptree_takes_the_interpreter_it_is_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--python`` of the real tool, its own words not understood."""
    active = tmp_path / "active"
    venv.create(active, with_pip=False, symlinks=os.name != "nt")
    _install(next(active.rglob("site-packages")), "0.0.1")
    monkeypatch.delenv("PYTHONPATH", raising=False)
    monkeypatch.setenv("VIRTUAL_ENV", str(active))
    monkeypatch.setattr(env, "_RESOLVED", re.compile(b"(no such line)"))
    found = read_environment()
    assert [one["package"]["installed_version"] for one in found.tree] == ["0.0.1"]
    assert Path(found.python).is_relative_to(active)


@pytest.mark.parametrize("linked", [False, True], ids=["as-is", "by-a-link"])
def test_the_active_one_can_be_pitlooms_own(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, linked: bool
) -> None:
    """``pipdeptree`` names the interpreter also then: the lookup is of the
    running interpreter."""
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
        assert packages_path(environment, ["x"]) is None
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
    active = tmp_path / "active \u00e9"
    venv.create(active, with_pip=False, symlinks=os.name != "nt")
    site = next(active.rglob("site-packages"))
    _install(site, "0.0.1")
    monkeypatch.delenv("PYTHONPATH", raising=False)
    monkeypatch.setenv(variable, str(active))
    text, said = _sbom(caplog)
    assert _package(text)["description"] == "of the active one"
    assert len(said) == 1
    assert "active" in said[0]
