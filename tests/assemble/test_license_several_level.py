# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The level of ``license-ambiguous/several-texts`` and ``/near-miss``: a
``WARNING:`` when the project has no concluded licence, an ``INFO:`` when a
caller gives one, and for a dependency.

See also: tests/assemble/test_license_files_said_true.py (the lines),
tests/assemble/test_license_detection_several.py (what several texts are).
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

from pitloom.__main__ import main
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from pitloom.logging_config import CODE_ATTR, detail_lines
from tests import _installed_dependency as installed
from tests._license_graph import hook_metadata, project_graph
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    ROUTES,
    Sources,
    said,
    write_project,
)

pytestmark = pytest.mark.usefixtures("licenseid_db_path")


class _Kind(NamedTuple):
    """A file no licence is read from: its text, its line, and what the line
    adds beside *stated*, a licence it leaves open."""

    data: bytes
    line: str
    beside: str
    stated: str = "MIT"


_KINDS = {
    "several-texts": _Kind(
        MIT_TEXT + b"\n\n" + APACHE_TEXT,
        "holds several licences (Apache-2.0, MIT); none concluded from it",
        ", nor beside ISC",
        "ISC",
    ),
    "near-miss": _Kind(
        MIT_TEXT.replace(b"shall be included", b"need not be included"),
        "closest to MIT, whose whole text was not found in it; no licence read from it",
        ", and none concluded beside MIT",
    ),
    "changed-word": _Kind(
        MIT_TEXT.replace(b"free of charge", b"for a small fee"),
        "closest to MIT, but it reads 'for a small fee' for 'free of charge'; "
        "no licence read from it",
        ", and none concluded beside MIT",
    ),
}
_CODES = {"license-ambiguous/several-texts", "license-ambiguous/near-miss"}


@pytest.fixture(name="kind", params=_KINDS)
def _kind(request: pytest.FixtureRequest) -> _Kind:
    return _KINDS[request.param]


def _lines(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [
        (record.levelname, record.getMessage().partition(": ")[2])
        for record in caplog.records
        if getattr(record, CODE_ATTR, "") in _CODES
    ]


@pytest.mark.parametrize("stated", [False, True])
@pytest.mark.parametrize("route", ["directory", "hook", "sdist", "embed-wheel", "cli"])
def test_a_project_with_no_concluded_licence_is_warned_of_once(
    kind: _Kind,
    route: str,
    stated: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    table = f'license = "{kind.stated}"\n' * stated
    headers = f"License-Expression: {kind.stated}\n" * stated
    sources = Sources(table, headers, {"LICENSE": kind.data})
    if route == "cli":
        root = write_project(tmp_path / "d", sources)
        argv = ["loom", "generate", str(root), "-o", str(tmp_path / "o"), "--offline"]
        monkeypatch.setattr(sys, "argv", argv)
        assert main() == 0
    else:
        assert said(ROUTES[route](tmp_path, sources)).concluded == []
    assert _lines(caplog) == [("WARNING", kind.line + kind.beside * stated)]


@pytest.mark.parametrize(
    "read", [lambda root: read_project(root)[0], hook_metadata], ids=["library", "hook"]
)
def test_a_licence_the_caller_concludes_makes_it_an_info(
    kind: _Kind,
    read: Callable[[Path], ProjectMetadata],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    root = write_project(tmp_path / "d", Sources(files={"LICENSE": kind.data}))
    metadata = read(root)
    metadata.license_concluded = "Apache-2.0 AND MIT"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = project_graph(metadata)
    assert said(graph).concluded == ["Apache-2.0 AND MIT"]
    assert _lines(caplog) == [("INFO", kind.line)]


@pytest.mark.parametrize("stated", [False, True])
def test_a_dependency_s_is_a_detail(
    kind: _Kind,
    stated: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Said with ``-v`` only, like each line of a dependency's licence file."""
    headers = f"License: {kind.stated}\n" if stated else ""
    site = installed.install(tmp_path / "s", headers, {"LICENSE": kind.data})
    monkeypatch.syspath_prepend(str(site))
    with detail_lines(True):
        installed.library_graph(tmp_path, read_files=True)
    assert _lines(caplog) == [("INFO", kind.line + kind.beside * stated)]


def test_the_same_file_of_two_projects_has_the_level_of_each(
    kind: _Kind, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Said once per outcome, whatever was said of the text before."""
    root = write_project(tmp_path, Sources("", "", {"LICENSE": kind.data}))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for concluded in ("MIT", None):
            metadata = read_project(root)[0]
            metadata.license_concluded = concluded
            project_graph(metadata)
    assert [level for level, _ in _lines(caplog)] == ["INFO", "WARNING"]


def test_the_same_near_miss_is_said_beside_each_stated_licence(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    data = _KINDS["near-miss"].data
    for stated in ("MIT", "ISC"):
        sources = Sources(f'license = "{stated}"\n', "", {"LICENSE": data})
        root = write_project(tmp_path / stated, sources)
        project_graph(read_project(root)[0])
    ends = [line.rpartition(" ")[2] for _, line in _lines(caplog)]
    assert ends == ["MIT", "ISC"]


@pytest.mark.parametrize("route", ROUTES)
def test_the_file_that_agrees_is_no_warning(
    route: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Another file leaves the licence open, and has the one ``WARNING:``."""
    files = {
        "LICENSE": _KINDS["several-texts"].data,
        "LICENSE-APACHE": APACHE_TEXT,
    }
    sources = Sources('license = "MIT"\n', "License-Expression: MIT\n", files)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert said(ROUTES[route](tmp_path, sources)).concluded == []
    assert _lines(caplog) == [("INFO", _KINDS["several-texts"].line)]
    warned = [r for r in caplog.records if r.levelname == "WARNING"]
    assert [getattr(r, CODE_ATTR, "") for r in warned] == [
        "license-conflict/license-file"
    ]
