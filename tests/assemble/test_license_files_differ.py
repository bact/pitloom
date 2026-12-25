# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two licence files of a package that differ from each other, where the
metadata differs from none: one ``WARNING:``
(``license-conflict/license-file``) on each route, for the project and for a
dependency.

See also: tests/assemble/test_license_file_conflict.py (a file that differs
from the metadata, and what has no line).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.extract._license_root import read_root_licences
from pitloom.extract._license_statement import StatementSource, read_statement
from pitloom.extract.project import read_project
from tests._code_records import coded
from tests._installed_dependency import ROUTES as DEPENDENCY_ROUTES
from tests._installed_dependency import install
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    ROUTES,
    Sources,
    said,
    write_project,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    found = coded(caplog)
    return [text for code, text in found if code == "license-conflict/license-file"]


_GPL_MIT = {"LICENSE-GPL": b"GPL-3.0-only\n", "LICENSE-MIT": MIT_TEXT}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("sources", "named"),
    [
        (Sources("", "", _GPL_MIT), ("LICENSE-GPL", "GPL-3.0-only", "LICENSE-MIT")),
        # agreeing files before, a third that differs after
        (
            Sources("", "", {"LICENSE": MIT_TEXT, **_GPL_MIT, "COPYING": b"ISC\n"}),
            ("LICENSE", "MIT", "COPYING"),
        ),
        # a value that names no licence
        (
            Sources('license = {text = "Dual"}\n', "License: Dual\n", _GPL_MIT),
            ("LICENSE-GPL", "GPL-3.0-only", "LICENSE-MIT"),
        ),
    ],
    ids=["two", "four", "no-licence"],
)
def test_two_licence_files_of_a_project(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    sources: Sources,
    named: tuple[str, str, str],
) -> None:
    """The first two that differ, where the metadata differs from none."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert (found.concluded, len(found.conflicts)) == ([], 1)
    (line,) = _said(caplog)
    first, value, second = named
    prefix = "demo-1.0.tar.gz:" if route == "sdist" else ""
    other = read_statement(
        sources.files[second].decode(), StatementSource(second, second)
    )
    assert other is not None
    assert line == (
        f"FILE={prefix}{first}: license: the file states '{value}', "
        f"'{prefix}{second}' states '{other.expression}'; each is declared"
    )


def test_a_file_that_the_metadata_holds_beside_another(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The metadata names ``LICENSE`` as its licence: only the files differ."""
    files = {"LICENSE": APACHE_TEXT, "COPYING": MIT_TEXT}
    sources = Sources('license = {file = "LICENSE"}\n', "", files)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES["directory"](tmp_path, sources))
    assert (found.concluded, len(found.conflicts)) == ([], 1)
    assert _said(caplog) == [
        "FILE=LICENSE: license: the file states 'Apache-2.0', 'COPYING' states "
        "'MIT'; each is declared"
    ]


@pytest.mark.parametrize("route", DEPENDENCY_ROUTES)
def test_two_licence_files_of_a_dependency(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
) -> None:
    files = {f"licenses/{name}": text for name, text in _GPL_MIT.items()}
    monkeypatch.syspath_prepend(str(install(tmp_path / "s", "", files)))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for name in ("a", "b"):
            DEPENDENCY_ROUTES[route](tmp_path / name)
    (line,) = _said(caplog)
    folder = "loomdep-1.0.dist-info/licenses"
    assert line == (
        f"PACKAGE=loomdep: license: '{folder}/LICENSE-GPL' states 'GPL-3.0-only', "
        f"'{folder}/LICENSE-MIT' states 'MIT'; each is declared"
    )


def test_a_licence_a_caller_concludes_settles_the_files(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = write_project(tmp_path / "a", Sources("", "", _GPL_MIT))
    metadata = read_project(root)[0]
    metadata.license_concluded = "MIT"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        record = read_root_licences(metadata).record
    assert record is not None and record.no_conclusion is None
    assert _said(caplog) == []


def test_the_cli_says_it_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = write_project(tmp_path / "a", Sources("", "", _GPL_MIT))
    out = tmp_path / "out.json"
    argv = ["loom", "project", str(root), "--offline", "-o", str(out)]
    monkeypatch.setattr("sys.argv", argv)
    assert main() == 0
    lines = capsys.readouterr().err.splitlines()
    assert [line for line in lines if "license-conflict" in line] == [
        "WARNING: FILE=LICENSE-GPL: license: the file states 'GPL-3.0-only', "
        "'LICENSE-MIT' states 'MIT'; each is declared [license-conflict/license-file]"
    ]
