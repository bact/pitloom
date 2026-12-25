# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The level of ``license-ambiguous/several-texts``: a ``WARNING:`` when the
project has no concluded licence, an ``INFO:`` when a caller gives one, and for
a dependency.

See also: tests/assemble/test_license_files_said_true.py (the lines),
tests/assemble/test_license_detection_several.py (what several texts are).
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from pathlib import Path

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

_SEVERAL = MIT_TEXT + b"\n\n" + APACHE_TEXT
_LINE = "holds several licences (Apache-2.0, MIT); none concluded from it"
_STATED = {"alone": ("", ""), "beside": ('license = "MIT"\n', ", nor beside MIT")}


def _lines(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [
        (record.levelname, record.getMessage().partition(": ")[2])
        for record in caplog.records
        if getattr(record, CODE_ATTR, "") == "license-ambiguous/several-texts"
    ]


@pytest.mark.parametrize("stated", _STATED)
@pytest.mark.parametrize("route", ["directory", "hook", "sdist", "embed-wheel", "cli"])
def test_a_project_with_no_concluded_licence_is_warned_of_once(
    route: str,
    stated: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    table, end = _STATED[stated]
    headers = "License-Expression: MIT\n" if table else ""
    sources = Sources(table, headers, {"LICENSE": _SEVERAL})
    if route == "cli":
        root = write_project(tmp_path / "d", sources)
        argv = ["loom", "generate", str(root), "-o", str(tmp_path / "o"), "--offline"]
        monkeypatch.setattr(sys, "argv", argv)
        assert main() == 0
    else:
        assert said(ROUTES[route](tmp_path, sources)).concluded == []
    assert _lines(caplog) == [("WARNING", _LINE + end)]


@pytest.mark.parametrize(
    "read", [lambda root: read_project(root)[0], hook_metadata], ids=["library", "hook"]
)
def test_a_licence_the_caller_concludes_makes_it_an_info(
    read: Callable[[Path], ProjectMetadata],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    root = write_project(tmp_path / "d", Sources(files={"LICENSE": _SEVERAL}))
    metadata = read(root)
    metadata.license_concluded = "Apache-2.0 AND MIT"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = project_graph(metadata)
    assert said(graph).concluded == ["Apache-2.0 AND MIT"]
    assert _lines(caplog) == [("INFO", _LINE)]


@pytest.mark.parametrize("stated", [False, True])
def test_a_dependency_s_is_a_detail(
    stated: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Said with ``-v`` only, like each line of a dependency's licence file."""
    headers = "License: MIT\n" if stated else ""
    site = installed.install(tmp_path / "s", headers, {"LICENSE": _SEVERAL})
    monkeypatch.syspath_prepend(str(site))
    with detail_lines(True):
        installed.library_graph(tmp_path, read_files=True)
    assert _lines(caplog) == [("INFO", _LINE + ", nor beside MIT" * stated)]


def test_the_same_file_of_two_projects_has_the_level_of_each(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Said once per outcome, whatever was said of the text before."""
    root = write_project(tmp_path, Sources("", "", {"LICENSE": _SEVERAL}))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for concluded in ("MIT", None):
            metadata = read_project(root)[0]
            metadata.license_concluded = concluded
            project_graph(metadata)
    assert [level for level, _ in _lines(caplog)] == ["INFO", "WARNING"]
