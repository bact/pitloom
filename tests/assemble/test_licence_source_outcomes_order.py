# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which sources of a licence have an outcome beside others, in what order,
what a file that nothing needed costs, and how a path is written.

See also: tests/assemble/test_licence_source_outcomes.py (one per reason),
tests/assemble/test_licence_source_outcomes_limits.py (what is not read).
"""

from __future__ import annotations

import functools
import json
import logging
import tempfile
from collections.abc import Mapping
from pathlib import Path, PurePath
from typing import Any

import pytest
from licenseid import LicenseDetector

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import deps_pypi
from pitloom.core.path_confine import OutsideRootError, open_inside
from pitloom.extract import _license_detect, _license_text_match
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES
from pitloom.extract.project import _pyproject_fields
from tests._installed_dependency import (
    INFO,
    demo_project,
    install,
    library_graph,
    package_id,
)
from tests._lfs import lfs_pointer_bytes
from tests._licence_outcomes import outcomes_of
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    ROUTES,
    Sources,
    graph_of_sbom,
    main_package,
    said,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_OWN = (
    b"ACME Software Terms\n\nYou may look at this software on Tuesdays, when the "
    b"office is open. You may not feed it after midnight. Any use on a Wednesday "
    b"needs a letter from the president of ACME, signed twice.\n"
)
_POINTER_FILE = lfs_pointer_bytes(MIT_TEXT)
_PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n" + bytes(range(256)) * 4
_MIT_NAME = "License :: OSI Approved :: MIT License"
_HOME = "License :: Free For Home Use"

_NONE = "Outcome: inconclusive | Reason: names-no-license | Reason-Class: inconclusive"
_NO_MATCH = (
    "Kind: package-file | Outcome: inconclusive | Reason: no-match "
    "| Reason-Class: inconclusive"
)
_POINTER = (
    "Kind: pointer | Outcome: refused | Reason: lfs-pointer | Reason-Class: reference"
)
_OUTSIDE = "Outcome: refused | Reason: outside-project | Reason-Class: policy"
_NO_TEXT = (
    "Kind: package-file | Outcome: failed | Reason: format-unsupported "
    "| Reason-Class: unable"
)
_TOO_BIG = (
    "Kind: package-file | Outcome: refused | Reason: over-license-file-limit "
    f"| Reason-Class: limit | Note: license detection, byte limit "
    f"{LICENSE_FILE_MAX_BYTES}"
)
_TOML = "Source: pyproject.toml | Kind: manifest | Location: project"
_HATCH = "Source: Hatchling build backend | Kind: build-backend | Location: project"
_KEY = "| Kind: package-file | Location: license |"


def _table(text: str, *classifiers: str) -> str:
    names = f"classifiers = {json.dumps(classifiers)}\n" if classifiers else ""
    return f"license = {{text = {json.dumps(text)}}}\n{names}"


@pytest.mark.parametrize(
    ("table", "files", "expected"),
    [
        # what is passed over before a file's own words are, and by them
        (
            _table("Dual", _HOME),
            {"LICENSE": _OWN},
            [f"{_TOML}.classifiers | {_NONE}", f"{_TOML}.license.text | {_NONE}"],
        ),
        # a placeholder is no statement, whatever is declared in its place
        (_table("UNKNOWN"), {"LICENSE": _OWN}, []),
        # that of a file is declared, and leaves the others their records
        (
            "",
            {"LICENSE": b"UNKNOWN\n", "COPYING": _POINTER_FILE},
            [f"Source: COPYING | {_POINTER}"],
        ),
        # one text in a key and in a file is two sources, but for a table's
        (
            _table("Dual", _MIT_NAME),
            {"LICENSE": b"Dual\n"},
            [
                f"{_TOML}.license.text | {_NONE}",
                f"Source: LICENSE | Kind: package-file | {_NONE}",
            ],
        ),
        # a value that says more than the licence it names is declared
        (_table("MIT style", _MIT_NAME), {}, []),
        (_table("any style", _MIT_NAME), {}, [f"{_TOML}.license.text | {_NONE}"]),
        (
            _table("MIT"),
            {
                "CITATION.cff": b"license: Dual\n",
                "codemeta.json": b'{"license": "Shared"}',
                "COPYING": b"See the web site.\n",
                "LICENSE": _POINTER_FILE,
            },
            [
                f"Source: CITATION.cff {_KEY} {_NONE}",
                f"Source: codemeta.json {_KEY} {_NONE}",
                f"Source: LICENSE | {_POINTER}",
                f"Source: COPYING | Kind: package-file | {_NONE}",
            ],
        ),
        # a key of a file stands where the file does, not with the metadata
        (
            _table("MIT"),
            {
                "CITATION.cff": b"x" * (LICENSE_FILE_MAX_BYTES + 1),
                "codemeta.json": b'{"license": "Dual"}',
            },
            [
                f"Source: CITATION.cff | {_TOO_BIG}",
                f"Source: codemeta.json {_KEY} {_NONE}",
            ],
        ),
        # a placeholder a key of a file holds is no statement either
        (
            _table("MIT"),
            {
                "CITATION.cff": b"license: UNKNOWN\n",
                "codemeta.json": b'{"license": "UNKNOWN"}',
            },
            [],
        ),
        # a blank file that a table names, as one found by its name
        ('license = {file = "LICENSE"}\n', {"LICENSE": b" \n\n"}, []),
        (
            'license = {file = "LICENSE"}\n',
            {"LICENSE": b" \n\n", "COPYING": MIT_TEXT},
            [],
        ),
        ('license = {file = "TERMS"}\n', {"TERMS": b" \n\n"}, []),
        # one file, however its path is spelled
        (
            'license = {file = "demo/../LICENSE"}\n',
            {"LICENSE": _POINTER_FILE, "demo/__init__.py": b""},
            [f"Source: LICENSE | {_POINTER}"],
        ),
    ],
    ids=[
        *("two-values", "unknown", "placeholder", "twice", "more", "value"),
        *("order", "order-refused", "unknown-keys"),
        *("blank", "blank-beside", "blank-terms", "parent-step"),
    ],
)
@pytest.mark.parametrize("route", ["directory", "hook"])
def test_the_outcomes_of_a_project(
    tmp_path: Path,
    table: str,
    files: Mapping[str, bytes],
    expected: list[str],
    route: str,
) -> None:
    graph = ROUTES[route](tmp_path, Sources(table, files=files))
    if route == "hook":
        expected = [one.replace(_TOML, _HATCH) for one in expected]
    assert outcomes_of(graph, main_package(graph)) == expected


_LICENSES = f"Source: {INFO}/licenses/"
_HEADER = "Source: installed metadata | Kind: environment | Location: License"
_PYPI = "Source: PyPI JSON API | Kind: registry | Location: info.license"


@pytest.mark.parametrize(
    ("headers", "files", "pypi", "expected"),
    [
        # with no License-File header, found by name; own words are the licence
        (
            "",
            {"LICENSE": _OWN, "COPYING": _POINTER_FILE},
            None,
            [f"Source: {INFO}/COPYING | {_POINTER}"],
        ),
        # a file that leads to the folder, and is no text
        (
            "",
            {
                "licenses/LICENSE": b"See the \xe9 LICENSES folder",
                "licenses/LICENSES/MIT.txt": MIT_TEXT,
            },
            None,
            [f"{_LICENSES}LICENSE | {_NO_TEXT}"],
        ),
        # the values first, though the files are opened for their notices before
        (
            f"License: Dual\nClassifier: {_MIT_NAME}\n",
            {"licenses/LICENSE": _POINTER_FILE, "licenses/COPYING": _POINTER_FILE},
            None,
            [
                f"{_HEADER} | {_NONE}",
                f"{_LICENSES}LICENSE | {_POINTER}",
                f"{_LICENSES}COPYING | {_POINTER}",
            ],
        ),
        # the files at the top, read for the licence, then another's
        (
            "",
            {
                "licenses/_vendor/x/LICENSE": _POINTER_FILE,
                "licenses/LICENSE": _POINTER_FILE,
            },
            None,
            [
                f"{_LICENSES}LICENSE | {_POINTER}",
                f"{_LICENSES}_vendor/x/LICENSE | {_POINTER}",
            ],
        ),
        # PyPI asked after installed files and a value that name no licence
        (
            "License: See LICENSE\n",
            {"licenses/LICENSE": _OWN, "licenses/COPYING": _POINTER_FILE},
            {"license": "Dual", "classifiers": [_MIT_NAME]},
            [
                f"{_HEADER} | {_NONE}",
                f"{_PYPI} | {_NONE}",
                f"{_LICENSES}COPYING | {_POINTER}",
                f"{_LICENSES}LICENSE | {_NO_MATCH}",
            ],
        ),
    ],
    ids=["no-header", "leads-no-text", "values-first", "vendored", "pypi"],
)
def test_the_outcomes_of_a_dependency(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    headers: str,
    files: Mapping[str, bytes],
    pypi: dict[str, Any] | None,
    expected: list[str],
) -> None:
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", headers, files)))
    info = None if pypi is None else {"info": pypi}
    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", lambda *_a: info)
    sbom = generate_project_sbom(demo_project(tmp_path), offline=pypi is None)
    graph = graph_of_sbom(sbom)
    assert outcomes_of(graph, package_id(graph)) == expected


@pytest.mark.parametrize(
    ("error", "expected", "code"),
    [
        (OutsideRootError(), _OUTSIDE, "file-unreadable/outside-project"),
        (
            PermissionError(13, "no"),
            "Outcome: failed | Reason: file-unreadable | Reason-Class: fault",
            "file-unreadable",
        ),
    ],
    ids=["outside", "denied"],
)
def test_a_file_of_a_dependency_that_is_not_opened(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: OSError,
    expected: str,
    code: str,
) -> None:
    files = {"licenses/LICENSE": MIT_TEXT, "licenses/LICENSE-B": MIT_TEXT}
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", "", files)))

    def refuse(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path.name == "LICENSE":
            raise error
        return open_inside(path, *args, **kwargs)

    monkeypatch.setattr(_license_detect, "open_inside", refuse)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = library_graph(tmp_path)
    assert outcomes_of(graph, package_id(graph)) == [
        f"{_LICENSES}LICENSE | Kind: package-file | {expected}"
    ]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count(code) == 1


@pytest.mark.parametrize("of", ["project", "dependency"])
def test_the_database_is_not_asked_for_a_record(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    of: str,
) -> None:
    """A missing one is then not missed: neither for a placeholder in a file of
    the project, nor for the files of the folder of a dependency whose licence is
    the file at the top, which nothing needed and which have no record."""
    detectors: list[LicenseDetector] = []

    def missing(*args: Any, **kwargs: Any) -> LicenseDetector:
        kwargs["db_path"] = str(tmp_path / "none.db")
        detectors.append(LicenseDetector(*args, **kwargs))
        return detectors[-1]

    monkeypatch.setattr(_license_text_match, "LicenseDetector", missing)
    expected = []
    with caplog.at_level(logging.INFO, logger="pitloom"):
        if of == "project":
            sources = Sources(_table("MIT"), files={"LICENSE": b"UNKNOWN\n"})
            graph = ROUTES["directory"](tmp_path, sources)
            subject = main_package(graph)
            expected = [f"Source: LICENSE | Kind: package-file | {_NONE}"]
        else:
            files = {
                "licenses/LICENSE": b"MIT\n",
                "licenses/LICENSES/A.txt": APACHE_TEXT,
                "licenses/LICENSES/B.txt": _PDF,
            }
            monkeypatch.syspath_prepend(str(install(tmp_path / "site", "", files)))
            graph = library_graph(tmp_path)
            subject = package_id(graph)
    assert said(graph, subject).declared == ["MIT"]
    assert outcomes_of(graph, subject) == expected
    assert not detectors
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert "license-db-missing" not in codes


def test_a_file_that_is_no_text_needs_no_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = functools.partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    monkeypatch.setattr(_license_text_match, "LicenseDetector", missing)
    files = {"LICENSE": _PDF, "LICENSE-B": MIT_TEXT}
    graph = ROUTES["directory"](tmp_path, Sources(_table("MIT"), files=files))
    assert outcomes_of(graph, main_package(graph)) == [
        f"Source: LICENSE | {_NO_TEXT}",
        "Source: LICENSE-B | Kind: package-file | Outcome: failed | Reason: "
        "tool-missing | Reason-Class: unable | Note: LicenseID database",
    ]


_TOKEN = "ghp_" + "a1B2" * 9
_BY_KEY = f"{_TOML}.license.file | {_OUTSIDE}"


def _file(label: str) -> str:
    return f"Source: {label} | Kind: package-file | {_OUTSIDE}"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("../OUTER", _file("../OUTER")),
        ("x/../../OUTER", _file("../OUTER")),
        ("..\\OUTER", _file("../OUTER")),
        # LICENSE is a link out too, refused among the project's files
        ("x/../LICENSE", _file("LICENSE")),
        # from a root or a drive: the key stands for a path of one machine
        ("C:OUTER", _BY_KEY),
        ("\\OUTER", _BY_KEY),
        ("C:\\OUTER", _BY_KEY),
        (str(PurePath(tempfile.gettempdir(), "OUTER")), _BY_KEY),
        # masked as in the line of the file
        ("https://user:hunter2@h.org/T.txt", _file("https:/***:***@h.org/T.txt")),
        (f"k/{_TOKEN}", _file("k/ghp_***")),
    ],
    ids=[
        *("parent", "collapsed", "backslash", "one-file"),
        *("drive", "root", "drive-root", "absolute", "url", "token"),
    ],
)
@pytest.mark.parametrize("route", ["directory", "embed-wheel"])
def test_the_path_of_a_file_outside_the_project(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    name: str,
    expected: str,
) -> None:
    def refuse(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path.name not in ("CITATION.cff", "codemeta.json"):
            raise OutsideRootError
        return open_inside(path, *args, **kwargs)

    monkeypatch.setattr(_pyproject_fields, "open_inside", refuse)
    monkeypatch.setattr(_license_detect, "open_inside", refuse)
    files = {"LICENSE": MIT_TEXT} if name.endswith("LICENSE") else {}
    table = f"license = {{file = {json.dumps(name)}}}\n"
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = ROUTES[route](tmp_path, Sources(table, files=files))
    assert outcomes_of(graph, main_package(graph)) == [expected]
    # no line of a credential, which the SBOM does not hold
    codes = {getattr(r, "pitloom_code", None) for r in caplog.records}
    assert codes == {"file-unreadable/outside-project"}
    text = json.dumps(graph)
    assert "hunter2" not in text and _TOKEN not in text
