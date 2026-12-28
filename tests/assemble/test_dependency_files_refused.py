# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed dependency of which the system refuses one folder or file:
its licence file is still read, or the loss is said.

See also: test_installed_metadata_unusable.py (its ``METADATA``) and
test_dependency_licences.py (what its licence files say).
"""

from __future__ import annotations

import errno
import json
import subprocess
from contextlib import AbstractContextManager, nullcontext
from importlib.metadata import PathDistribution
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.core_metadata_text import installed_files
from tests._installed_dependency import DEP, INFO, LICENSE, demo_project, install
from tests._unreadable import refused
from tests._wheel_fixtures import run_cli

pytestmark = pytest.mark.platform

_NOTICE = "Copyright 2020 Ann"
_FILE = (
    f"WARNING: FILE={INFO}/{LICENSE}: could not read for license files; "
    "Permission denied [file-unreadable]"
)
_RECORD = (
    "WARNING: FILE=%s: list of installed files: could not be opened; the package "
    "is kept without its licence files [installed-metadata-unusable/package]"
)


def _environment(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    """What ``pipdeptree`` lists: the dependency alone."""
    package = {"key": DEP, "package_name": DEP, "installed_version": "1.0"}
    tree = [{"package": package, "dependencies": []}]
    return subprocess.CompletedProcess([], 0, json.dumps(tree).encode(), b"")


@pytest.mark.parametrize("command", ["project", "env"])
@pytest.mark.parametrize(
    ("target", "line"),
    [
        (None, None),
        (DEP, None),
        (f"{INFO}/licenses", _FILE),
        (f"{INFO}/{LICENSE}", _FILE),
        (f"{INFO}/RECORD", _RECORD),
    ],
    ids=["none", "package", "licenses", "licence", "record"],
)
def test_a_refused_place_costs_what_it_holds_and_says_so(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    target: str | None,
    line: str | None,
    command: str,
) -> None:
    site = install(tmp_path / "site", "", {LICENSE: f"{_NOTICE}\n".encode()})
    (site / DEP).mkdir()
    (site / DEP / "__init__.py").write_bytes(b"")
    with (site / INFO / "RECORD").open("ab") as record:
        record.write(f"{DEP}/__init__.py,,\n".encode())
    monkeypatch.syspath_prepend(str(site))
    out = tmp_path / "out.json"
    argv = [command, *([demo_project(tmp_path)] if command == "project" else [])]
    held: AbstractContextManager[Any] = nullcontext()
    if target is not None:
        held = refused(site / target, monkeypatch)
    listed = patch("pitloom.extract.env.subprocess.run", _environment)
    with held, listed if command == "env" else nullcontext():
        done = run_cli(monkeypatch, capsys, *argv, "--offline", "-o", out)
    assert done.status == 0
    (package,) = [
        e for e in json.loads(out.read_bytes())["@graph"] if e.get("name") == DEP
    ]
    held_text = _NOTICE if line is None else "NOASSERTION"
    assert package["software_copyrightText"] == held_text
    said = [one for one in done.err if one.startswith("WARNING: FILE=")]
    assert said == (
        [] if line is None else [line.replace("%s", str(site / str(target)))]
    )


def test_a_list_of_files_that_ends_in_an_error_is_partial(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``importlib.metadata`` raises what is neither missing nor refused, such
    as a loop of links."""

    def fails(_self: PathDistribution, _name: str) -> str:
        raise OSError(errno.ELOOP, "loop")

    monkeypatch.setattr(PathDistribution, "read_text", fails)
    assert installed_files(PathDistribution(Path("x-1.dist-info"))) == ([], True)


@pytest.mark.parametrize(
    "fields", ["", f"License-File: {LICENSE}\n"], ids=["bare", "listed"]
)
def test_each_project_of_a_process_is_told_of_a_refused_record(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fields: str,
) -> None:
    site = install(tmp_path / "site", fields, {LICENSE: f"{_NOTICE}\n".encode()})
    monkeypatch.syspath_prepend(site)
    counts = []
    for name in ("one", "two"):
        project = demo_project(tmp_path / name)
        caplog.clear()
        with refused(site / INFO / "RECORD", monkeypatch):
            generate_project_sbom(project, offline=True)
        counts.append(caplog.text.count("list of installed files: could not"))
    assert counts == [1, 1]
