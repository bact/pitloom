# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A changed licence text that the metadata holds (``license.text``, a
``License`` header): declared as a custom licence, with a line on every route.

See also: tests/assemble/test_license_several_level.py (that of a file).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core import claim as cm
from pitloom.core.license_text_ref import TEXT_REF_PREFIX, text_ref
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract._license_root import read_root_licences
from pitloom.extract.project import read_project
from pitloom.logging_config import CODE_ATTR, detail_lines
from tests import _installed_dependency as installed
from tests._license_graph import project_graph
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    ROUTES,
    Sources,
    graph_of_sbom,
    said,
    write_project,
    write_wheel,
)

pytestmark = [pytest.mark.usefixtures("licenseid_db_path"), pytest.mark.platform]

_CHANGED = MIT_TEXT.replace(b"shall be included", b"need not be included").decode()
_REF = text_ref(_CHANGED)
_LINE = f"closest to MIT, whose whole text was not found in it; declared as {_REF}"
_OPEN = f"{_LINE}, none concluded"
_CODE = "license-ambiguous/near-miss"
_OWN = (
    b"ACME terms.\n\nYou may look at this software on Tuesdays, when the office is "
    b"open.\nYou may not feed it after midnight, nor on any Wednesday, without a "
    b"letter.\n"
)
_ONE_LINE = " ".join(_CHANGED.split())


def _header(text: str) -> str:
    return "License: " + text.replace("\n", "\n        ") + "\n"


def _table(text: str) -> str:
    return f"license = {{text = {json.dumps(text)}}}\n"


_TEXT = Sources(_table(_CHANGED), _header(_CHANGED))


def _lines(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [
        (record.levelname, record.getMessage())
        for record in caplog.records
        if getattr(record, CODE_ATTR, "") == _CODE
    ]


def _setup(name: str, body: str) -> Callable[[Path], list[dict[str, Any]]]:
    def build(tmp: Path) -> list[dict[str, Any]]:
        (tmp / name).write_bytes(body.encode())
        return graph_of_sbom(generate_project_sbom(tmp, offline=True))

    return build


_SETUP_PY = (
    "from setuptools import setup\n"
    f"setup(name='demo', version='1.0', license={_CHANGED!r})\n"
)
_SETUP_CFG = "[metadata]\nname = demo\nversion = 1.0\nlicense = " + "\n  ".join(
    line for line in _CHANGED.splitlines() if line
)
_BUILDS: dict[str, tuple[str, Callable[[Path], list[dict[str, Any]]]]] = {
    "directory": ("pyproject.toml", lambda tmp: ROUTES["directory"](tmp, _TEXT)),
    "hook": ("pyproject.toml", lambda tmp: ROUTES["hook"](tmp, _TEXT)),
    "setup.cfg": ("setup.cfg", _setup("setup.cfg", _SETUP_CFG)),
    "setup.py": ("setup.py", _setup("setup.py", _SETUP_PY)),
    "sdist": ("PKG-INFO", lambda tmp: ROUTES["sdist"](tmp, _TEXT)),
    "wheel": (
        "METADATA",
        lambda tmp: graph_of_sbom(
            generate_wheel_sbom(write_wheel(tmp, _TEXT.headers), offline=True)
        ),
    ),
    "embed-wheel": ("METADATA", lambda tmp: ROUTES["embed-wheel"](tmp, _TEXT)),
}


@pytest.mark.parametrize("route", _BUILDS)
def test_each_route_warns_of_a_changed_text(
    route: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source, build = _BUILDS[route]
    found = said(build(tmp_path))
    assert found.concluded == []
    (declared,) = found.declared
    assert " ".join(declared.split()) == " ".join(_CHANGED.split())
    # setup.cfg keeps no blank line of a value: another text, another id
    line = _OPEN.replace(_REF, text_ref(declared))
    assert _lines(caplog) == [("WARNING", f"FILE={source}: license: {line}")]


@pytest.mark.parametrize(
    ("sources", "lines"),
    [
        # the text of a file has the line of the file, and no other
        (_TEXT._replace(files={"LICENSE": _CHANGED.encode()}), 1),
        (Sources('license = {file = "T"}\n', files={"T": _CHANGED.encode()}), 1),
        (
            Sources(_table(_ONE_LINE), files={"LICENSE": _ONE_LINE.encode()}),
            1,
        ),
        (Sources(_table(MIT_TEXT.decode())), 0),
    ],
    ids=["file-too", "file-table", "one-line", "whole"],
)
def test_a_text_that_a_file_holds_or_that_is_whole_has_no_line_of_its_own(
    sources: Sources, lines: int, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    ROUTES["directory"](tmp_path, sources)
    found = _lines(caplog)
    assert len(found) == lines
    assert not [line for _, line in found if ": license: " in line]


def test_a_licence_the_caller_concludes_makes_it_an_info(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    metadata = read_project(write_project(tmp_path, _TEXT))[0]
    metadata.license_concluded = "MIT"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for _ in range(2):  # said once
            assert said(project_graph(metadata)).concluded == ["MIT"]
    assert _lines(caplog) == [("INFO", f"FILE=pyproject.toml: license: {_LINE}")]


@pytest.mark.parametrize("verbose", [False, True])
def test_a_dependency_s_is_a_detail(
    verbose: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    site = installed.install(tmp_path / "s", _TEXT.headers, {})
    monkeypatch.syspath_prepend(str(site))
    with detail_lines(verbose):
        installed.library_graph(tmp_path, read_files=True)
    line = ("INFO", f"PACKAGE={installed.DEP}: license: {_OPEN}")
    assert _lines(caplog) == [line] * verbose


def test_a_file_in_its_own_words_does_not_replace_the_changed_text(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The licence of the package is not told: as beside a file that is a near
    miss, its own words are not all there is."""
    found = said(ROUTES["directory"](tmp_path, _TEXT._replace(files={"LICENSE": _OWN})))
    assert (found.declared, found.concluded) == ([_CHANGED.strip()], [])
    assert _lines(caplog) == [("WARNING", f"FILE=pyproject.toml: license: {_OPEN}")]


def test_a_file_that_is_whole_is_declared_beside_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sources = _TEXT._replace(files={"LICENSE": MIT_TEXT})
    found = said(ROUTES["directory"](tmp_path, sources))
    assert (found.declared, found.concluded) == (["MIT", _CHANGED.strip()], [])
    assert len(_lines(caplog)) == 1


def test_an_sdist_s_named_file_and_header_are_one_text(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    files = {"T": _CHANGED.encode()}
    ROUTES["sdist"](
        tmp_path, Sources('license = {file = "T"}\n', _header(_CHANGED), files)
    )
    ((level, line),) = _lines(caplog)
    assert level == "WARNING"
    assert line.startswith("FILE=demo-1.0.tar.gz:T: closest to MIT")


def test_a_file_beside_it_is_said_to_leave_none_concluded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Each of the two is why: without both, that of the other file is."""
    changed = APACHE_TEXT.replace(b"irrevocable", b"revocable, limited and temporary")
    assert changed != APACHE_TEXT
    files = {"LICENSE": MIT_TEXT, "COPYING": changed}
    ROUTES["directory"](tmp_path, _TEXT._replace(files=files))
    text, file = sorted((line for _, line in _lines(caplog)), reverse=True)
    assert text == f"FILE=pyproject.toml: license: {_OPEN}"
    assert file.startswith("FILE=COPYING: closest to Apache-2.0")
    assert file.endswith(", and none concluded beside MIT")


def test_the_same_text_of_two_packages_is_said_of_each(
    caplog: pytest.LogCaptureFixture,
) -> None:
    source = cm.SourceRef(
        kind=cm.KIND_CORE_METADATA, label="METADATA", location="License"
    )
    with detail_lines(True), caplog.at_level(logging.INFO, logger="pitloom"):
        for package in ("one", "two", "one"):
            stated = StatedLicence(_CHANGED, source, package=package)
            model = ProjectMetadata(name=package, license_name=_CHANGED)
            model.stated_licences = (stated,)
            model.provenance["license"] = stated_licence_entry(
                LicenceOrigin(source, package=package)
            )
            read_root_licences(model)
    assert [line.partition(":")[0] for _, line in _lines(caplog)] == [
        "PACKAGE=one",
        "PACKAGE=two",
    ]


def _declared_ref(graph: list[dict[str, Any]]) -> str:
    """The one ``LicenseRef-`` the SBOM declares."""
    key = "simplelicensing_licenseExpression"
    (ref,) = {node[key] for node in graph if TEXT_REF_PREFIX in node.get(key, "")}
    return str(ref)


@pytest.mark.parametrize(
    ("text", "code"),
    [(_CHANGED, _CODE), (_OWN.decode(), "license-ambiguous/custom-text")],
    ids=["metadata", "file"],
)
def test_the_id_of_the_line_is_the_one_of_the_sbom(
    text: str, code: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Also of a text with a space on a blank line, which the SBOM leaves out."""
    spaced = text.replace("\n\n", "\n \n")
    assert spaced != text
    sources = Sources(_table(spaced))
    if code != _CODE:
        sources = Sources(files={"LICENSE": spaced.encode()})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ref = _declared_ref(ROUTES["directory"](tmp_path, sources))
    (line,) = [
        record.getMessage()
        for record in caplog.records
        if getattr(record, CODE_ATTR, "") == code
    ]
    assert ref == text_ref(text) and ref in line


def test_two_files_alike_but_for_blank_space_are_one_claim(tmp_path: Path) -> None:
    text = _OWN.decode()
    spaced = "\ufeff\ufeff" + text.replace("\n\n", "\n \n")
    claims = []
    for name, first in (("equal", text), ("spaced", spaced)):
        (tmp_path / name).mkdir()
        files = {"LICENSE": first.encode(), "LICENSE.txt": text.encode()}
        graph = ROUTES["directory"](tmp_path / name, Sources(files=files))
        assert _declared_ref(graph) == text_ref(text)
        stated = [str(node.get("statement", "")) for node in graph]
        claims.append([line for line in stated if text_ref(text) in line])
    assert claims[0] == claims[1] != []
