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
import shutil
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.extract._license_root import read_root_licences
from pitloom.extract._license_statement import StatementSource, read_statement
from pitloom.extract.project import read_project
from tests._code_records import coded
from tests._installed_dependency import ROUTES as DEPENDENCY_ROUTES
from tests._installed_dependency import install
from tests._license_graph import hook_metadata
from tests._root_licence import (
    APACHE_TEXT,
    ARCHIVES,
    LGPL3_TEXT,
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
    prefix = f"{ARCHIVES[route]}:" if route in ARCHIVES else ""
    other = read_statement(
        sources.files[second].decode(), StatementSource(second, second)
    )
    assert other is not None
    assert line == (
        f"FILE={prefix}{first}: license: the file states '{value}', "
        f"'{prefix}{second}' states '{other.expression}'; each is declared"
    )


@pytest.mark.parametrize("more", [{}, {"LICENSE-APACHE": APACHE_TEXT}])
def test_a_file_that_the_metadata_holds_beside_another(
    more: dict[str, bytes], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The metadata names ``LICENSE`` as its licence: only the files differ,
    and the first of two of one text is named."""
    files = {"LICENSE": APACHE_TEXT, "COPYING": MIT_TEXT, **more}
    sources = Sources('license = {file = "LICENSE"}\n', "", files)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES["directory"](tmp_path, sources))
    assert (found.concluded, len(found.conflicts)) == ([], 1)
    assert _said(caplog) == [
        "FILE=LICENSE: license: the file states 'Apache-2.0', 'COPYING' states "
        "'MIT'; each is declared"
    ]


def test_the_first_two_files_that_differ_are_named_once_for_each_project(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two files that agree come before the one that differs; another project,
    or a file that changed, has its own line."""
    agree = {"LICENSE": MIT_TEXT, "LICENSE-MIT": MIT_TEXT}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for name, last in [("a", b"ISC\n"), ("b", b"ISC\n"), ("b", b"Zlib\n")] * 2:
            root = tmp_path / name
            shutil.rmtree(root, ignore_errors=True)
            write_project(root, Sources("", "", {**agree, "LICENSE-OTHER": last}))
            metadata = read_project(root)[0]
            metadata.name = name
            read_root_licences(metadata)
    start = "FILE=LICENSE: license: the file states 'MIT', 'LICENSE-OTHER' states "
    ends = [f"{start}'{other}'; each is declared" for other in ("ISC", "ISC", "Zlib")]
    assert _said(caplog) == ends


@pytest.mark.parametrize("route", ROUTES)
def test_files_beside_a_conflict_of_the_metadata_have_no_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str
) -> None:
    """The metadata's own line names both licences that the files hold."""
    table, headers = _listed("Apache Software License")
    stated = Sources(
        'license = {text = "MIT"}\n' + table, "License: MIT\n" + headers, _BOTH
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, stated))
    assert found.concluded == []
    assert "metadata-conflict" in [code for code, _ in coded(caplog)]
    assert _said(caplog) == []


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


_GNU = {"COPYING": b"GPL-3.0-or-later\n", "COPYING.LESSER": LGPL3_TEXT}


def _listed(*names: str) -> tuple[str, str]:
    troves = [f"License :: OSI Approved :: {name}" for name in names]
    headers = "".join(f"Classifier: {one}\n" for one in troves)
    return f"classifiers = {troves}\n", headers


_DUAL = _listed("MIT License", "Apache Software License")
_BOTH = {"LICENSE-APACHE": APACHE_TEXT, "LICENSE-MIT": MIT_TEXT}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("sources", "named"),
    [
        (Sources("", "", _GNU), None),
        (Sources("", "", {**_GNU, "LICENSE-MIT": MIT_TEXT}), "LICENSE-MIT"),
        (Sources(*_DUAL, _BOTH), None),
        (Sources(*_DUAL, {**_BOTH, "COPYING": b"ISC\n"}), "COPYING"),
        # after the two, and a file of a listed licence and of another
        (Sources(*_DUAL, {**_BOTH, "LICENSE-Z": b"ISC\n"}), "LICENSE-Z"),
        (Sources(*_DUAL, {**_BOTH, "LICENSE-Z": b"MIT AND ISC\n"}), "LICENSE-Z"),
    ],
    ids=["gnu", "gnu-and-a-third", "listed", "third-first", "third-last", "part"],
)
def test_files_that_belong_together_have_a_record_and_no_line(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    sources: Sources,
    named: str | None,
) -> None:
    """The LGPL's file beside the GPL's, and the files of the classifiers that
    ``license-ambiguous`` names; a third licence still has its line."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == [] and len(found.declared) > 1
    lines = _said(caplog)
    assert len(lines) == (named is not None)
    assert all(named in line for line in lines if named)
    ambiguous = [c for c, _ in coded(caplog) if c == "license-ambiguous"]
    assert len(ambiguous) == ("classifiers" in sources.table)


_GPL, _LGPL = b"GPL-3.0-or-later\n", b"LGPL-3.0-or-later\n"


@pytest.mark.parametrize(
    ("files", "is_said"),
    [
        ({"copying.md": _GPL, "Copying.Lesser.TXT": _LGPL}, False),
        ({"COPYING": _LGPL, "COPYING.LESSER": _GPL}, True),
        ({"LICENSE": _GPL, "LICENSE.LESSER": _LGPL}, True),
        ({"LICENSE": _GPL, "COPYING.LESSER": _LGPL}, True),
        ({"COPYING": b"MIT\n", "COPYING.LESSER": _LGPL}, True),
        ({"COPYING": _GPL, "COPYING.LESSER": b"MIT\n"}, True),
        ({"COPYING": b"AGPL-3.0-only\n", "COPYING.LESSER": _LGPL}, True),
        ({"COPYING": b"GPL-3.0-only OR MIT\n", "COPYING.LESSER": _LGPL}, True),
    ],
    ids=["suffix", "swapped", "license", "mixed", "mit", "lesser-mit", "agpl", "or"],
)
def test_only_gnus_names_with_their_own_licences_are_a_pair(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    files: dict[str, bytes],
    is_said: bool,
) -> None:
    root = write_project(tmp_path / "a", Sources("", "", files))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read_root_licences(read_project(root)[0])
    assert len(_said(caplog)) == is_said


@pytest.mark.parametrize("route", DEPENDENCY_ROUTES)
@pytest.mark.parametrize(
    ("headers", "files"),
    [("", _GNU), (_listed("BSD License", "Apache Software License")[1], None)],
    ids=["gnu-pair", "listed"],
)
def test_files_of_a_dependency_that_belong_together_have_no_line(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    headers: str,
    files: dict[str, bytes] | None,
) -> None:
    files = files or {"LICENSE-APACHE": APACHE_TEXT, "LICENSE-BSD": b"BSD-3-Clause\n"}
    held = {f"licenses/{name}": text for name, text in files.items()}
    monkeypatch.syspath_prepend(str(install(tmp_path / "s", headers, held)))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        DEPENDENCY_ROUTES[route](tmp_path / "a")
    assert _said(caplog) == []
    codes = [code for code, _ in coded(caplog)]
    assert codes.count("license-ambiguous") == bool(headers)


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


def test_the_hook_says_a_licence_stated_twice_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A build reads the project for the sdist and for the wheel."""
    table = 'license = "MIT"\n' + _listed("MIT License")[0]
    root = write_project(tmp_path / "a", Sources(table))
    for _ in range(2):
        hook_metadata(root)
    assert [code for code, _ in coded(caplog)] == ["license-conflict"]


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
