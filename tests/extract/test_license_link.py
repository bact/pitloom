# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that is a dangling link has one ``WARNING:``
(``file-unreadable``) on each route that finds licence files: a project
directory (command line, library, build hook), an sdist, a wheel and an
installed dependency.

See also: tests/extract/test_license_detect.py (the files that are read),
tests/extract/project/test_sdist_license.py (an sdist's).
"""

from __future__ import annotations

import io
import os
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.extract.project import read_project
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


def _line(file: str) -> str:
    return f"FILE={file}: could not read for license files; dangling symbolic link"


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [text for code, text in coded(caplog) if code == _CODE]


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
    named = ["CITATION.cff", "COPYING", "LICENSE", "LICENSE-MIT"]
    assert sorted(_said(caplog)) == sorted(map(_line, named))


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


@pytest.mark.parametrize(
    ("links", "named"),
    [
        ({"LICENSE": "missing.txt"}, ["LICENSE"]),
        ({"LICENSE": "../../outside"}, ["LICENSE"]),
        ({"LICENSE": "COPYING", "COPYING": "LICENSE"}, ["LICENSE", "COPYING"]),
        ({"LICENSE": "docs/terms"}, []),
        ({"LICENSE": "docs"}, []),
        ({"LICENSE": "more/terms", "more": "docs"}, []),
        ({"LICENSE.old": "missing.txt", "docs/LICENSE": "missing.txt"}, []),
    ],
    ids=["missing", "out", "loop", "file", "directory", "through-a-link", "no-licence"],
)
def test_a_link_of_an_sdist_that_leads_to_no_member_is_said(
    links: dict[str, str],
    named: list[str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    sdist = tmp_path / "demo-1.0.tar.gz"
    with tarfile.open(sdist, "w:gz") as tf:
        for name, data in {"PKG-INFO": _PKG_INFO, "docs/terms": b"MIT\n"}.items():
            info = tarfile.TarInfo(f"demo-1.0/{name}")
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        for name, target in links.items():
            info = tarfile.TarInfo(f"demo-1.0/{name}")
            info.type, info.linkname = tarfile.SYMTYPE, target
            tf.addfile(info)
    read_sdist(sdist)
    assert _said(caplog) == [_line(f"{sdist.name}:{name}") for name in named]


@pytest.mark.parametrize(("target", "count"), [("missing.txt", 1), ("../WHEEL", 0)])
def test_a_link_of_a_wheel_that_leads_to_no_member_is_said(
    target: str, count: int, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    wheel, info = tmp_path / "demo-1.0-py3-none-any.whl", "demo-1.0.dist-info"
    with zipfile.ZipFile(wheel, "w") as zf:
        for name in ("METADATA", "WHEEL", "RECORD"):
            zf.writestr(f"{info}/{name}", _PKG_INFO)
        link = zipfile.ZipInfo(f"{info}/licenses/LICENSE")
        link.create_system, link.external_attr = 3, 0o120777 << 16
        zf.writestr(link, target)
    read_wheel(wheel)
    said = [_line(f"{wheel.name}:{info}/licenses/LICENSE")]
    assert _said(caplog) == said * count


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
