# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that is a link to nothing has one ``WARNING:``
(``file-unreadable``) with the reason, on each route that finds licence files:
a project directory (command line, library, build hook), an sdist, a wheel and
an installed dependency.

See also: tests/extract/test_license_detect.py (the files that are read),
tests/extract/project/test_sdist_license.py (an sdist's).
"""

from __future__ import annotations

import errno
import importlib
import io
import os
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom.__main__ import main
from pitloom.core.path_confine import UnreadLinkError
from pitloom.extract._license_detect import read_license_members
from pitloom.extract._license_link import tar_links
from pitloom.extract.project import read_project
from pitloom.extract.project._sdist_scan import read_named_member, scan_archive
from pitloom.extract.project.sdist import read_sdist
from pitloom.extract.wheel import read_wheel
from tests._code_records import coded
from tests._installed_dependency import INFO, LICENSE, ROUTES, install
from tests._license_graph import hook_metadata
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform
_needs_link = pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
_CODE = "file-unreadable"
_PKG_INFO = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"


_CAP = 32


def _line(file: str, why: str = "dangling link") -> str:
    return f"FILE={file}: could not read for license files; {why}"


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [text for code, text in coded(caplog) if (code or "").startswith(_CODE)]


def _over_cap(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [text for code, text in coded(caplog) if code == "over-cap"]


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
        os.symlink(target, root / name)
    assert callable(read)
    read(root)
    read(root)
    named = [_line(one) for one in ("CITATION.cff", "LICENSE", "LICENSE-MIT")]
    assert sorted(_said(caplog)) == sorted([*named, _line("COPYING", "loop of links")])


@_needs_link
def test_a_link_whose_target_may_not_be_read_is_not_called_dangling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    root = _project(tmp_path / "p")
    os.symlink("shut/LICENSE", root / "LICENSE")
    refused = PermissionError(errno.EACCES, "Permission denied", str(root / "LICENSE"))
    real = os.stat

    def stat(path: Any, **options: Any) -> os.stat_result:
        if str(path).endswith("LICENSE"):
            raise refused
        return real(path, **options)

    with monkeypatch.context() as patched:
        patched.setattr("pitloom.extract._license_link.os.stat", stat)
        read_license_members(root)
    assert _said(caplog) == [_line("LICENSE", "Permission denied")]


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
    assert len(read) == min(files, _CAP)
    assert len(_said(caplog)) == _CAP - len(read)
    (line,) = _over_cap(caplog)
    assert f"{files + 45 - _CAP} of its {files + 45} licence files not read" in line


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
        f"WARNING: {_line('LICENSE')} [{_CODE}]"
    ]
    assert "INFO: FILE=COPYING: licence file read as MIT" in err


class _Member(NamedTuple):
    """A member of an sdist: a file of *data*, else of *kind* to *link*."""

    name: str
    data: bytes = b""
    kind: bytes = tarfile.REGTYPE
    link: str = ""


def _symlink(name: str, link: str) -> _Member:
    return _Member(name, kind=tarfile.SYMTYPE, link=link)


def _hard(name: str, link: str) -> _Member:
    return _Member(name, kind=tarfile.LNKTYPE, link=f"{_TOP}{link}")


_TOP = "demo-1.0/"


def _sdist(directory: Path, *members: _Member) -> Path:
    sdist = directory / "demo-1.0.tar.gz"
    held = (_Member("PKG-INFO", _PKG_INFO), _Member("docs/terms", b"MIT\n"), *members)
    with tarfile.open(sdist, "w:gz") as tf:
        for one in held:
            # a name that starts with a dot is spelled whole
            info = tarfile.TarInfo(one.name if one.name[0] == "." else _TOP + one.name)
            info.type, info.linkname, info.size = one.kind, one.link, len(one.data)
            tf.addfile(info, io.BytesIO(one.data))
    return sdist


_GONE, _LOOP = "dangling link", "loop of links"
_LONG, _OUT = "link target too long", "outside the project directory"


@pytest.mark.parametrize(
    ("members", "said"),
    [
        ([_symlink("LICENSE", "missing.txt")], {"LICENSE": _GONE}),
        ([_symlink("LICENSE", "../missing")], {"LICENSE": _GONE}),
        ([_symlink("LICENSE", "../../out")], {"LICENSE": _OUT}),
        ([_symlink("LICENSE", "/etc/x")], {"LICENSE": _OUT}),
        ([_symlink("LICENSE", "")], {"LICENSE": _GONE}),
        ([_symlink("LICENSE", "a/" * 512 + "x")], {"LICENSE": _LONG}),
        (
            [_symlink("LICENSE", "COPYING"), _symlink("COPYING", "LICENSE")],
            {"LICENSE": _LOOP, "COPYING": _LOOP},
        ),
        ([_hard("LICENSE", "missing")], {"LICENSE": _GONE}),
        ([_hard("LICENSE", "./docs//terms")], {}),
        ([_symlink("LICENSE", "docs/terms")], {}),
        ([_symlink("LICENSE", "docs")], {}),
        ([_symlink("LICENSE", "./docs/../docs//terms")], {}),
        ([_symlink("LICENSE", "void"), _Member("void", kind=tarfile.DIRTYPE)], {}),
        ([_symlink("LICENSE", "more/terms"), _symlink("more", "docs")], {}),
        (
            [_symlink("LICENSE", "more/gone"), _symlink("more", "docs")],
            {"LICENSE": _GONE},
        ),
        # a directory that holds a link only
        ([_symlink("LICENSE", "x"), _symlink("x/y", "../docs/terms")], {}),
        # ".." is above where the link leads: docs/deep/.. is docs
        (
            [
                _symlink("LICENSE", "more/../terms"),
                _symlink("more", "docs/deep"),
                _Member("docs/deep/x"),
            ],
            {},
        ),
        # the regular file is read, wherever the link of its name stands
        ([_Member("LICENSE", b"MIT\n"), _symlink("LICENSE", "gone")], {}),
        ([_symlink("LICENSE", "gone"), _Member("LICENSE", b"MIT\n")], {}),
        ([_symlink("LICENSE.old", "gone"), _symlink("docs/LICENSE", "gone")], {}),
        # a member's name is normalised; another top directory is not the project
        ([_symlink("./demo-1.0//LICENSE", "gone")], {"LICENSE": _GONE}),
        ([_symlink("./other/LICENSE", "gone")], {}),
    ],
    ids=[
        "missing",
        "missing-above",
        "out",
        "absolute",
        "empty",
        "long",
        "loop",
        "hard-missing",
        "hard",
        "file",
        "directory",
        "spelling",
        "empty-directory",
        "through-a-link",
        "missing-through-a-link",
        "directory-of-a-link",
        "above-a-link",
        "file-first",
        "file-last",
        "no-licence",
        "member-name",
        "other-top",
    ],
)
def test_a_link_of_an_sdist_that_leads_to_no_member_is_said(
    members: list[_Member],
    said: dict[str, str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    sdist = _sdist(tmp_path, *members)
    read_sdist(sdist)
    want = [_line(f"{sdist.name}:{name}", why) for name, why in said.items()]
    assert sorted(_said(caplog)) == sorted(want)


def test_a_read_of_the_root_members_only_says_no_link(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    scan_archive(_sdist(tmp_path, _symlink("LICENSE", "gone")), root_only=True)
    assert _said(caplog) == []


def test_a_named_licence_file_that_is_a_link_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sdist = _sdist(tmp_path, _symlink("docs/own.txt", "gone"))
    assert read_named_member(sdist, "docs/own.txt") is None
    assert read_named_member(sdist, "docs/none.txt") is None
    assert _said(caplog) == [_line(f"{sdist.name}:docs/own.txt")]


def test_the_links_of_an_sdist_count_in_the_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    links = [_symlink(f"LICENSE-{number}", "gone") for number in range(45)]
    read_sdist(_sdist(tmp_path, _Member("COPYING", b"MIT\n"), *links))
    assert len(_said(caplog)) == _CAP - 1
    (line,) = _over_cap(caplog)
    assert "14 of its 46 licence files not read" in line


class _Counting(dict[str, Any]):
    """The links of an archive, counting how often one is looked up."""

    asked = 0

    def get(self, key: str, default: Any = None) -> Any:
        self.asked += 1
        return super().get(key, default)


@pytest.mark.parametrize(
    "target", ["a/" * 40_000 + "x", "a/../" * 200 + "LICENSE"], ids=["long", "loop"]
)
def test_the_work_for_one_link_is_bounded(target: str, tmp_path: Path) -> None:
    """Neither a target of 40,000 parts nor a loop is followed without end."""
    with tarfile.open(_sdist(tmp_path, _symlink("LICENSE", target))) as tf:
        found = tar_links(tf)
    links = _Counting(found.links)
    with pytest.raises(UnreadLinkError):
        found._replace(links=links).follow(f"{_TOP}LICENSE", ())
    assert 0 < links.asked < 10_000


def _wheel(directory: Path, links: dict[str, bytes], *files: str) -> Path:
    wheel, info = directory / "demo-1.0-py3-none-any.whl", "demo-1.0.dist-info"
    with zipfile.ZipFile(wheel, "w") as zf:
        for name in ("METADATA", "WHEEL", "RECORD", *files):
            zf.writestr(f"{info}/{name}", b"" if name.endswith("/") else _PKG_INFO)
        for name, target in links.items():
            link = zipfile.ZipInfo(f"{info}/{name}")
            link.create_system, link.external_attr = 3, 0o120777 << 16
            zf.writestr(link, target)
    return wheel


@pytest.mark.parametrize(
    ("link", "target", "files", "why"),
    [
        ("licenses/LICENSE", b"gone", (), _GONE),
        ("licenses/LICENSE", b"../WHEEL", (), None),
        ("licenses/LICENSE", b"../WHEEL\xff", (), _GONE),
        ("licenses/LICENSE", b"../void", ("void/",), None),
        ("licenses/LICENSE", b"a/" * 512 + b"x", (), _LONG),
        ("licenses/LICENSE", b"a/" * 511 + b"x", (), _LONG),
        ("licenses/LICENSE", b"../" + b"a" * 900, (), _GONE),
        # the file in licenses/ is the one read
        ("LICENSE", b"gone", ("licenses/LICENSE",), None),
    ],
    ids=[
        "missing",
        "file",
        "not-utf8",
        "directory",
        "long",
        "long-in-all",
        "short",
        "not-read",
    ],
)
def test_a_link_of_a_wheel_that_leads_to_no_member_is_said(
    link: str,
    target: bytes,
    files: tuple[str, ...],
    why: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    wheel = _wheel(tmp_path, {link: target}, *files)
    read_wheel(wheel)
    shown = f"{wheel.name}:demo-1.0.dist-info/{link}"
    assert _said(caplog) == ([_line(shown, why)] if why else [])


def test_the_links_of_a_wheel_count_in_the_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    links = {f"licenses/LICENSE-{number}": b"gone" for number in range(45)}
    read_wheel(_wheel(tmp_path, links))
    assert (len(_said(caplog)), len(_over_cap(caplog))) == (_CAP, 1)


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
    assert _said(caplog) == [_line(f"{INFO}/{name}")]


def _linked(tmp_path: Path, headers: str, links: dict[str, str]) -> Path:
    """An installed dependency whose ``.dist-info`` holds *links*."""
    site = install(tmp_path / "site", headers, {})
    for name, target in links.items():
        link = site / INFO / name
        link.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, link)
    return site


@_needs_link
@pytest.mark.parametrize(
    ("listed", "links", "said"),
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
        (["LICENSE", "MISSING"], {"LICENSE": "LICENSE"}, ["LICENSE"]),
    ],
    ids=["root", "both", "root-unused", "root-read", "outside", "through", "loop"],
)
def test_a_listed_link_of_a_dependency(
    listed: list[str],
    links: dict[str, str],
    said: list[str],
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
    why = _LOOP if "LICENSE" in links.values() else _GONE
    assert _said(caplog) == [_line(f"{INFO}/{name}", why) for name in said]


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
    assert len(_said(caplog)) == _CAP
    (line,) = _over_cap(caplog)
    assert line.startswith("PACKAGE=") and "13 of its 45 licence files" in line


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
    monkeypatch.syspath_prepend(packed)
    importlib.invalidate_caches()
    ROUTES["library"](tmp_path)
    said = [_line(f"{INFO}/{LICENSE}", "not a file on disk")] if has_licence else []
    assert _said(caplog) == said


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
    (line,) = _said(caplog)
    assert "\n" not in line and "LICENSE-MIT\\n" in line
