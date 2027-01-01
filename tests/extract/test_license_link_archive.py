# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file of an sdist or a wheel that is a link to nothing in it has
one ``WARNING:`` (``file-unreadable``) with the reason. An archive is
untrusted: the work for a link, and the number of lines, is bounded.

See also: tests/extract/test_license_link.py (a directory and a dependency).
"""

from __future__ import annotations

import io
import tarfile
import zipfile
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom.core.path_confine import UnreadLinkError
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES
from pitloom.extract._license_link import tar_links, zip_links
from pitloom.extract.project import _sdist_scan
from pitloom.extract.project._sdist_scan import read_named_member, scan_archive
from pitloom.extract.project.sdist import read_sdist
from pitloom.extract.wheel import read_wheel
from pitloom.messages.files import Cap
from tests._license_links import (
    CAP,
    GONE,
    LONG,
    LOOP,
    OUT,
    UNREADABLE,
    open_line,
    over_cap,
    said,
)
from tests._root_licence import MIT_TEXT

pytestmark = pytest.mark.platform
_PKG_INFO = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"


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
    held = (_Member("PKG-INFO", _PKG_INFO), _Member("docs/terms", MIT_TEXT), *members)
    with tarfile.open(sdist, "w:gz") as tf:
        for one in held:
            # a name that starts with a dot is spelled whole
            info = tarfile.TarInfo(one.name if one.name[0] == "." else _TOP + one.name)
            info.type, info.linkname, info.size = one.kind, one.link, len(one.data)
            tf.addfile(info, io.BytesIO(one.data))
    return sdist


@pytest.mark.parametrize(
    ("members", "reasons"),
    [
        ([_symlink("LICENSE", "missing.txt")], {"LICENSE": GONE}),
        ([_symlink("LICENSE", "../missing")], {"LICENSE": OUT}),
        ([_symlink("LICENSE", "../demo-1.0x")], {"LICENSE": OUT}),
        ([_symlink("LICENSE", "../demo-1.0/missing")], {"LICENSE": GONE}),
        ([_symlink("LICENSE", "../../out")], {"LICENSE": OUT}),
        ([_symlink("LICENSE", "/etc/x")], {"LICENSE": OUT}),
        ([_symlink("LICENSE", "")], {"LICENSE": GONE}),
        ([_symlink("LICENSE", "a/" * 512 + "x")], {"LICENSE": LONG}),
        (
            [_symlink("LICENSE", "COPYING"), _symlink("COPYING", "LICENSE")],
            {"LICENSE": LOOP, "COPYING": LOOP},
        ),
        ([_hard("LICENSE", "missing")], {"LICENSE": GONE}),
        ([_hard("LICENSE", "./docs//terms")], {}),
        ([_symlink("LICENSE", "docs/terms")], {}),
        ([_symlink("LICENSE", "docs")], {}),
        # a name is not a directory by the start of it, nor is a file one
        ([_symlink("LICENSE", "doc")], {"LICENSE": GONE}),
        ([_symlink("LICENSE", "docs/terms/../terms")], {"LICENSE": GONE}),
        (
            [
                _symlink("LICENSE", "a"),
                _symlink("a", "b"),
                _symlink("b", "c"),
                _symlink("c", "docs/terms"),
            ],
            {},
        ),
        ([_symlink("LICENSE", "./docs/../docs//terms")], {}),
        ([_symlink("LICENSE", "void"), _Member("void", kind=tarfile.DIRTYPE)], {}),
        ([_symlink("LICENSE", "more/terms"), _symlink("more", "docs")], {}),
        (
            [_symlink("LICENSE", "more/gone"), _symlink("more", "docs")],
            {"LICENSE": GONE},
        ),
        # to a file whose name an earlier link has, and to the archive itself
        (
            [_symlink("LICENSE", "x"), _symlink("x", "gone"), _Member("x", b"MIT\n")],
            {},
        ),
        ([_symlink("LICENSE", "..")], {}),
        ([_symlink("CITATION.cff", "gone")], {"CITATION.cff": GONE}),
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
        ([_symlink("./demo-1.0//LICENSE", "gone")], {"LICENSE": GONE}),
        ([_symlink("./other/LICENSE", "gone")], {}),
    ],
    ids=[
        "missing",
        "missing-above",
        "missing-beside",
        "missing-back",
        "out",
        "absolute",
        "empty",
        "long",
        "loop",
        "hard-missing",
        "hard",
        "file",
        "directory",
        "start-of-a-name",
        "above-a-file",
        "four-links",
        "spelling",
        "empty-directory",
        "through-a-link",
        "missing-through-a-link",
        "to-a-file-over-a-link",
        "archive",
        "citation",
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
    reasons: dict[str, str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    sdist = _sdist(tmp_path, *members)
    read_sdist(sdist)
    want = [open_line(f"{sdist.name}:{name}", why) for name, why in reasons.items()]
    assert sorted(said(caplog)) == sorted(want)


def test_a_read_of_the_root_members_only_says_no_link(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    scan_archive(_sdist(tmp_path, _symlink("LICENSE", "gone")), root_only=True)
    assert said(caplog) == []


def test_a_named_licence_file_that_is_a_link_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sdist = _sdist(tmp_path, _symlink("docs/own.txt", "gone"))
    assert read_named_member(sdist, "docs/own.txt") == UNREADABLE
    assert read_named_member(sdist, "docs/none.txt") is None
    assert said(caplog) == [open_line(f"{sdist.name}:docs/own.txt")]


def test_the_links_of_an_sdist_count_in_the_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    links = [_symlink(f"LICENSE-{number}", "gone") for number in range(45)]
    # neither counts: a link a file replaces, and one of another directory
    links += [_symlink("COPYING", "gone"), _symlink("./other/LICENSE", "gone")]
    read_sdist(_sdist(tmp_path, _Member("COPYING", b"MIT\n"), *links))
    assert len(said(caplog)) == CAP - 1
    (told,) = over_cap(caplog)
    assert "14 of its 46 licence files not read" in told


class _Counting(dict[str, Any]):
    """The links of an archive, counting how often one is looked up."""

    asked = 0

    def get(self, key: str, default: Any = None) -> Any:
        self.asked += 1
        return super().get(key, default)


@pytest.mark.parametrize(
    "target", ["a/../" * 40_000 + "x", "a/../" * 200 + "LICENSE"], ids=["long", "loop"]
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
        ("licenses/LICENSE", b"gone", (), GONE),
        ("licenses/LICENSE", b"../WHEEL", (), None),
        ("licenses/LICENSE", b"../WHEEL\xff", (), GONE),
        ("licenses/LICENSE", b"../void", ("void/",), None),
        ("licenses/LICENSE", b"a/" * 512 + b"x", (), LONG),
        ("licenses/LICENSE", b"a/" * 511 + b"x", (), LONG),
        ("licenses/LICENSE", b"../" + b"a" * 900, (), GONE),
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
    assert said(caplog) == ([open_line(shown, why)] if why else [])


def test_a_link_of_a_wheel_with_much_data_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    much = b"x" * (LICENSE_FILE_MAX_BYTES + 1)
    wheel = _wheel(tmp_path, {"licenses/LICENSE": much})
    tried = read_wheel(wheel)[0].licence_files_tried
    assert tried is not None
    (told,) = said(caplog)
    assert "; link target too long; " in told
    assert (len(tried.outcomes), over_cap(caplog)) == (1, [])
    with zipfile.ZipFile(wheel) as zf:
        (link,) = zip_links(zf).links.values()
        assert len(link.read()) == 1025


def test_the_link_of_each_of_two_wheels_of_one_name_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    for folder in ("a", "b"):
        (tmp_path / folder).mkdir()
        read_wheel(_wheel(tmp_path / folder, {"licenses/LICENSE": b"gone"}))
    assert len(said(caplog)) == 2


def test_the_links_of_a_wheel_count_in_the_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    links = {f"licenses/LICENSE-{number}": b"gone" for number in range(45)}
    read_wheel(_wheel(tmp_path, links))
    assert (len(said(caplog)), len(over_cap(caplog))) == (CAP, 1)


def _zip_sdist(directory: Path, links: dict[str, str], *files: str) -> Path:
    sdist = directory / "demo-1.0.zip"
    held = {"PKG-INFO": _PKG_INFO, "docs/terms": MIT_TEXT}
    with zipfile.ZipFile(sdist, "w") as zf:
        for name, data in {**held, **dict.fromkeys(files, MIT_TEXT)}.items():
            zf.writestr(_TOP + name, data)
        for name, target in links.items():
            link = zipfile.ZipInfo(_TOP + name)
            link.create_system, link.external_attr = 3, 0o120777 << 16
            zf.writestr(link, target)
    return sdist


@pytest.mark.parametrize(
    ("links", "read", "reasons"),
    [
        ({"LICENSE": "docs/terms"}, ["LICENSE"], {}),
        ({"LICENSE": "x/terms", "x": "docs"}, ["LICENSE"], {}),
        ({"LICENSE": "docs/terms", "COPYING": "LICENSE"}, ["COPYING", "LICENSE"], {}),
        ({"LICENSE": "COPYING.txt"}, ["COPYING.txt", "LICENSE"], {}),
        ({"LICENSE": "docs"}, [], {}),
        ({"LICENSE": "COPYING.real"}, [], {"LICENSE": GONE}),
        ({"LICENSE": "../../../etc/passwd"}, [], {"LICENSE": OUT}),
        ({"LICENSE": "LICENSE"}, [], {"LICENSE": LOOP}),
    ],
    ids=["file", "through", "two", "licence", "directory", "missing", "out", "loop"],
)
@pytest.mark.parametrize("kind", ["zip", "tar"])
def test_a_licence_link_of_an_sdist_is_read_as_the_file_it_leads_to(
    kind: str,
    links: dict[str, str],
    read: list[str],
    reasons: dict[str, str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The data of the link, its target's name, is no licence text, nor is the
    link a file of the archive."""
    files = ["COPYING.txt"] if "COPYING.txt" in links.values() else []
    if kind == "zip":
        sdist = _zip_sdist(tmp_path, links, *files)
    else:
        members = [_Member(name, MIT_TEXT) for name in files]
        members += [_symlink(name, target) for name, target in links.items()]
        sdist = _sdist(tmp_path, *members)
    held = scan_archive(sdist)
    assert held.licence == dict.fromkeys(read, MIT_TEXT)
    paths = ["PKG-INFO", "docs/terms", *files]
    assert [file.physical_path for file in held.files] == paths
    want = [open_line(f"{sdist.name}:{name}", why) for name, why in reasons.items()]
    assert said(caplog) == want
    assert read_sdist(sdist)[0].license_name == ("MIT" if read else None)


def test_a_file_over_the_cap_beside_a_link_of_its_name_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    cap = Cap(4, "byte", "license-detection")
    monkeypatch.setattr(_sdist_scan, "LICENSE_FILE_CAP", cap)
    sdist = _zip_sdist(tmp_path, {"./LICENSE": "docs/terms"}, "LICENSE")
    assert scan_archive(sdist).licence == {}
    assert len(over_cap(caplog)) == 1


def test_a_hard_link_of_a_tar_sdist_is_read(tmp_path: Path) -> None:
    sdist = _sdist(tmp_path, _hard("LICENSE", "docs/terms"))
    assert scan_archive(sdist).licence == {"LICENSE": MIT_TEXT}


def test_a_named_licence_link_of_a_zip_sdist_is_read(tmp_path: Path) -> None:
    sdist = _zip_sdist(tmp_path, {"docs/own": "terms", "docs/gone": "x"})
    assert read_named_member(sdist, "docs/own") == MIT_TEXT
    assert read_named_member(sdist, "docs/gone") == UNREADABLE
