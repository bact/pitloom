# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that is a link to nothing has one ``WARNING:``
(``file-unreadable``) with the reason, on each route that finds licence files:
a project directory (command line, library, build hook), an sdist, a wheel and
an installed dependency.

See also: tests/extract/test_license_link_archive.py (the links of an
archive), tests/extract/test_license_detect.py (the files that are read),
tests/extract/project/test_sdist_license.py (an sdist's).
"""

from __future__ import annotations

import errno
import os
import shutil
import sys
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.assemble.spdx3._deps_license_files import dist_license_files
from pitloom.extract._license_detect import read_license_members
from pitloom.extract._license_link import link_failures
from pitloom.extract.project import read_project
from tests._installed_dependency import INFO, LICENSE, ROUTES, install
from tests._license_graph import hook_metadata
from tests._license_links import CAP, GONE, LOOP, line, open_line, over_cap, said
from tests._symlink import CAN_SYMLINK
from tests._zip_on_path import zip_on_path

pytestmark = pytest.mark.platform
_needs_link = pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
_CODE = "file-unreadable"


def _project(root: Path) -> Path:
    root.mkdir()
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        b'version = "1.0"\n'
    )
    return root


@_needs_link
@pytest.mark.parametrize("read", [read_project, hook_metadata])
def test_each_dangling_licence_file_of_a_project_is_said(
    read: object, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A loop and a link out to nothing dangle too; a directory of the name, a
    link to one, and a file of no licence's name have no line."""
    root = _project(tmp_path / "p")
    (root / "LICENSE-APACHE").mkdir()
    for name, target in {
        "LICENSE": "missing.txt",
        "COPYING": "COPYING",
        "LICENSE-MIT": "../nowhere/LICENSE",
        "CITATION.cff": "gone.cff",
        "LICENCE": "LICENSE-APACHE",
        "LICENSE.old": "missing.txt",
    }.items():
        os.symlink(Path(target), root / name)
    assert callable(read)
    read(root)
    read(root)
    named = [open_line(one) for one in ("CITATION.cff", "LICENSE", "LICENSE-MIT")]
    assert sorted(said(caplog)) == sorted(
        [*named, open_line("COPYING", "loop of links")]
    )


def test_a_folder_that_cannot_be_listed_holds_no_link(tmp_path: Path) -> None:
    """Gone since it was found, or a file by then."""
    (tmp_path / "file").write_bytes(b"")
    assert not link_failures(tmp_path / "gone")
    assert not link_failures(tmp_path / "file")


@_needs_link
def test_a_link_whose_target_may_not_be_read_is_not_called_dangling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    root = _project(tmp_path / "p")
    os.symlink(Path("shut", "LICENSE"), root / "LICENSE")
    refused = PermissionError(errno.EACCES, "Permission denied", str(root / "LICENSE"))
    real = os.stat

    def stat(path: Any, **options: Any) -> os.stat_result:
        if str(path).endswith("LICENSE"):
            raise refused
        return real(path, **options)

    with monkeypatch.context() as patched:
        patched.setattr("pitloom.extract._license_link.os.stat", stat)
        read_license_members(root)
    assert said(caplog) == [open_line("LICENSE", "Permission denied")]


@_needs_link
@pytest.mark.parametrize("files", [0, 40])
def test_links_count_in_the_cap_after_the_files(
    files: int, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A link never takes the place of a file that is read."""
    root = _project(tmp_path / "p")
    for number in range(files):
        (root / f"LICENSE-{number}").write_bytes(b"MIT\n")
    for number in range(100, 145):
        os.symlink("gone", root / f"LICENSE-{number}")
    read = read_license_members(root)
    assert len(read) == min(files, CAP)
    assert len(said(caplog)) == CAP - len(read)
    (told,) = over_cap(caplog)
    assert f"{files + 45 - CAP} of its {files + 45} licence files not read" in told


@_needs_link
def test_loom_project_prints_the_line_beside_the_file_it_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _project(tmp_path / "p")
    os.symlink("missing.txt", root / "LICENSE")
    (root / "COPYING").write_bytes(b"MIT\n")
    argv = ["loom", "project", str(root), "-o", str(tmp_path / "o.json"), "--offline"]
    monkeypatch.setattr(sys, "argv", argv)
    assert main() == 0
    err = capsys.readouterr().err.splitlines()
    assert [one for one in err if one.endswith(f"[{_CODE}]")] == [
        f"WARNING: {open_line('LICENSE')} [{_CODE}]"
    ]
    assert "INFO: FILE=COPYING: licence file read as MIT" in err


@_needs_link
@pytest.mark.parametrize("listed", [True, False], ids=["listed", "by-name"])
@pytest.mark.parametrize("route", ROUTES)
def test_a_dangling_licence_file_of_a_dependency_is_said(
    route: str,
    listed: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Python 3.12 and later leave it out of the files a distribution lists."""
    name = LICENSE if listed else "LICENSE"
    site = install(tmp_path / "site", "", {name: b"MIT\n"})
    (site / INFO / name).unlink()
    os.symlink("missing.txt", site / INFO / name)
    monkeypatch.syspath_prepend(str(site))
    ROUTES[route](tmp_path)
    assert said(caplog) == [line(f"{INFO}/{name}")]


def _linked(tmp_path: Path, headers: str, links: dict[str, str]) -> Path:
    """An installed dependency whose ``.dist-info`` holds *links*."""
    site = install(tmp_path / "site", headers, {})
    for name, target in links.items():
        link = site / INFO / name
        link.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(Path(target), link)  # Windows follows no "/"
    return site


@_needs_link
@pytest.mark.parametrize(
    ("listed", "links", "named"),
    [
        (["LICENSE"], {"LICENSE": "gone"}, ["LICENSE"]),
        (
            ["LICENSE"],
            {"licenses/LICENSE": "gone", "LICENSE": "gone"},
            ["licenses/LICENSE"],
        ),
        (["LICENSE"], {"licenses/LICENSE": "../METADATA", "LICENSE": "gone"}, []),
        (["LICENSE"], {"licenses/LICENSE": "gone", "LICENSE": "METADATA"}, []),
        (["../../../secret", "../secret"], {"../secret": "gone"}, []),
        (["in/secret"], {"in": "../..", "../../secret": "gone"}, []),
        (["x\x00/LICENSE"], {"LICENSE": "gone"}, []),
        (["LICENSE", "MISSING"], {"LICENSE": "LICENSE"}, ["LICENSE"]),
    ],
    ids=[
        "root",
        "both",
        "root-unused",
        "root-read",
        "outside",
        "through",
        "nul",
        "loop",
    ],
)
def test_a_listed_link_of_a_dependency(
    listed: list[str],
    links: dict[str, str],
    named: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The first of the two places a ``License-File`` names, and only in the
    ``.dist-info``."""
    headers = "".join(f"License-File: {one}\n" for one in listed)
    site = _linked(tmp_path, headers, links)
    with (site / INFO / "RECORD").open("a", encoding="utf-8") as record:
        record.writelines(f"{INFO}/{name},,\n" for name in links)
    monkeypatch.syspath_prepend(str(site))
    ROUTES["library"](tmp_path)
    why = LOOP if "LICENSE" in links.values() else GONE
    assert said(caplog) == [line(f"{INFO}/{name}", why) for name in named]


@_needs_link
@pytest.mark.parametrize("by_header", [True, False])
def test_the_links_of_a_dependency_count_in_the_cap(
    by_header: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    names = [f"LICENSE-{number}" for number in range(45)]
    headers = "".join(f"License-File: {n}\n" for n in names) if by_header else ""
    site = _linked(tmp_path, headers, dict.fromkeys(names, "gone"))
    monkeypatch.syspath_prepend(str(site))
    ROUTES["library"](tmp_path)
    assert len(said(caplog)) == CAP
    (told,) = over_cap(caplog)
    assert told.startswith("PACKAGE=") and "13 of its 45 licence files" in told


@_needs_link
def test_a_link_that_a_distribution_lists_is_not_a_file_of_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Python 3.11 and earlier list it. The files of bundled code, read for
    their copyright, do not count in the cap."""
    site = _linked(tmp_path, "", {"LICENSE": "gone", "COPYING": "METADATA"})
    names = ["LICENSE", "COPYING", *(f"vendor/LICENSE-{n}" for n in range(40))]
    dist = SimpleNamespace(
        files=[PurePosixPath(INFO, name) for name in names],
        locate_file=lambda entry: site / entry,
        # No RECORD: asked for its files.
        read_text=lambda name: (
            None
            if name == "RECORD" or not (site / INFO / name).is_file()
            else (site / INFO / name).read_text(encoding="utf-8")
        ),
    )
    found = dist_license_files(dist, names)
    assert [str(one) for one in found] == [f"{INFO}/{name}" for name in names[1:]]
    assert said(caplog) == [line(f"{INFO}/LICENSE")]
    assert over_cap(caplog) == []


@pytest.mark.parametrize("has_licence", [True, False])
def test_a_dependency_in_a_zip_archive_gives_an_sbom(
    has_licence: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Its paths are of no file system: a licence file there is said."""
    files = {LICENSE: b"MIT\n"} if has_licence else {}
    site = install(tmp_path / "site", "", files)
    packed = shutil.make_archive(str(tmp_path / "deps"), "zip", site)
    with zip_on_path(monkeypatch, packed):
        ROUTES["library"](tmp_path)
    told = [line(f"{INFO}/{LICENSE}", "not a file on disk")] if has_licence else []
    assert said(caplog) == told


@_needs_link
@pytest.mark.skipif(sys.platform == "win32", reason="no such file name")
def test_only_a_licence_files_name_has_a_line_and_it_is_escaped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A name with a line break inside is no licence file's, of a file or of a
    link."""
    for name in ("LICENSE\nX", "LICENSE-MIT\n"):
        os.symlink("gone", tmp_path / name)
    read_license_members(tmp_path)
    (told,) = said(caplog)
    assert "\n" not in told and "LICENSE-MIT\\n" in told
