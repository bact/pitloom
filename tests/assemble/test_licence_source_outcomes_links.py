# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcome of a licence file that is a link to nothing, or that is
in a ZIP archive Python imports from: a file is there and is not read.

See also: tests/extract/test_license_link.py and
tests/extract/test_license_link_archive.py (its ``WARNING:``),
tests/assemble/test_licence_source_outcomes_limits.py (the other files that
are not read).
"""

from __future__ import annotations

import io
import os
import shutil
import tarfile
import zipfile
from collections.abc import Callable
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.config import PitloomConfig
from pitloom.embed import embed_wheel_sbom
from tests._code_records import coded
from tests._installed_dependency import (
    BSD,
    INFO,
    LICENSE,
    MIT,
    install,
    library_graph,
    package_id,
)
from tests._installed_dependency import ROUTES as DEPENDENCY_ROUTES
from tests._licence_outcomes import outcomes_of
from tests._license_graph import hook_metadata, project_graph
from tests._license_links import CAP, GONE, OUT, line, said
from tests._root_licence import (
    LGPL_TEXT,
    MIT_TEXT,
    ROUTES,
    Sources,
    graph_of_sbom,
    main_package,
    write_project,
    write_wheel,
)
from tests._root_licence import said as licences_said
from tests._symlink import CAN_SYMLINK
from tests._zip_on_path import zip_on_path

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]
_needs_link = pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")

_FAILED = "Outcome: failed | Reason: file-unreadable | Reason-Class: fault"
_OUTSIDE = "Outcome: refused | Reason: outside-project | Reason-Class: policy"
_PKG_INFO = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nLicense: MIT\n"
#: The containers of a claim.
_SDIST = "demo-1.0.tar.gz"
_ZIP_SDIST = "demo-1.0.zip"
_WHEEL_INFO = "demo-1.0.dist-info/"
_Graph = list[dict[str, Any]]
_Links = dict[str, str]


def _record(source: str, container: str = "", why: str = _FAILED) -> str:
    held = f" | Container: {container}" if container else ""
    return f"Source: {source} | Kind: package-file{held} | {why}"


def _project(tmp: Path, links: _Links) -> Path:
    root = write_project(tmp / "d", Sources('license = {text = "MIT"}\n', files={}))
    for name, target in links.items():
        os.symlink(Path(target), root / name)
    return root


def _directory(tmp: Path, links: _Links) -> _Graph:
    root = _project(tmp, links)
    return graph_of_sbom(generate_project_sbom(root, offline=True))


def _hook(tmp: Path, links: _Links) -> _Graph:
    return project_graph(hook_metadata(_project(tmp, links)))


def _tar(tmp: Path, links: _Links) -> _Graph:
    path = tmp / "demo-1.0.tar.gz"
    with tarfile.open(path, "w:gz") as tf:
        info = tarfile.TarInfo("demo-1.0/PKG-INFO")
        info.size = len(_PKG_INFO)
        tf.addfile(info, io.BytesIO(_PKG_INFO))
        for name, target in links.items():
            link = tarfile.TarInfo(f"demo-1.0/{name}")
            link.type, link.linkname = tarfile.SYMTYPE, target
            tf.addfile(link)
    return graph_of_sbom(generate_project_sbom(path, offline=True))


def _write_zip(path: Path, files: dict[str, bytes], links: _Links) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
        for name, target in links.items():
            link = zipfile.ZipInfo(name)
            link.create_system, link.external_attr = 3, 0o120777 << 16
            zf.writestr(link, target)
    return path


def _zip(tmp: Path, links: _Links, pyproject: bytes = b"") -> _Graph:
    files = {"demo-1.0/PKG-INFO": _PKG_INFO, "demo-1.0/pyproject.toml": pyproject}
    inside = {f"demo-1.0/{name}": target for name, target in links.items()}
    path = _write_zip(tmp / "demo-1.0.zip", files, inside)
    return graph_of_sbom(generate_project_sbom(path, offline=True))


def _wheel(tmp: Path, links: _Links) -> _Graph:
    files = {
        "demo/__init__.py": b"",
        f"{_WHEEL_INFO}METADATA": _PKG_INFO,
        f"{_WHEEL_INFO}WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
        f"{_WHEEL_INFO}RECORD": b"",
    }
    inside = {f"{_WHEEL_INFO}licenses/{name}": to for name, to in links.items()}
    path = _write_zip(tmp / "demo-1.0-py3-none-any.whl", files, inside)
    return graph_of_sbom(generate_wheel_sbom(path, offline=True))


_on_each_route = pytest.mark.parametrize(
    ("read", "folder", "container"),
    [
        pytest.param(_directory, "", "", marks=_needs_link, id="directory"),
        pytest.param(_hook, "", "", marks=_needs_link, id="hook"),
        pytest.param(_tar, "", _SDIST, id="tar"),
        pytest.param(_zip, "", _ZIP_SDIST, id="zip"),
        pytest.param(
            _wheel,
            f"{_WHEEL_INFO}licenses/",
            "demo-1.0-py3-none-any.whl",
            id="wheel",
        ),
    ],
)


@_on_each_route
def test_a_licence_link_to_nothing_of_a_project(
    read: Callable[[Path, _Links], _Graph],
    folder: str,
    container: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = read(tmp_path, {"COPYING": "COPYING", "LICENSE": "gone"})
    assert sorted(outcomes_of(graph, main_package(graph))) == [
        _record(f"{folder}{name}", container) for name in ("COPYING", "LICENSE")
    ]
    assert len(said(caplog)) == 2
    assert all(
        one.endswith("; so Pitloom concludes no licence") for one in said(caplog)
    )
    found = licences_said(graph)
    assert (found.declared, found.concluded) == (["MIT"], [])


@_on_each_route
@pytest.mark.parametrize("beside", [{}, {"LICENSE": "gone"}], ids=["alone", "dead"])
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_licence_link_out_has_no_effect_on_the_licence(
    read: Callable[[Path, _Links], _Graph],
    folder: str,
    container: str,
    beside: _Links,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """It is said and has its record; a dead link beside it still leaves the
    licence open."""
    (tmp_path / "out").write_bytes(MIT_TEXT)
    out = {"COPYING": "../../../out" if container else "../out"}
    graph = read(tmp_path, out | beside)
    assert sorted(outcomes_of(graph, main_package(graph))) == [
        _record(f"{folder}COPYING", container, _OUTSIDE),
        *(_record(f"{folder}{name}", container) for name in beside),
    ]
    (said_out,) = [one for one in said(caplog) if "COPYING" in one]
    assert said_out.endswith(f"could not read for license files; {OUT}")
    found = licences_said(graph)
    assert (found.declared, found.concluded) == (["MIT"], [] if beside else ["MIT"])


@pytest.mark.parametrize(
    ("read", "container"), [(_tar, _SDIST), (_zip, _ZIP_SDIST)], ids=["tar", "zip"]
)
def test_a_licence_link_above_the_directory_of_an_sdist_is_outside(
    read: Callable[[Path, _Links], _Graph], container: str, tmp_path: Path
) -> None:
    graph = read(tmp_path, {"LICENSE": "../LICENSE"})
    want = [_record("LICENSE", container, _OUTSIDE)]
    assert outcomes_of(graph, main_package(graph)) == want
    assert licences_said(graph).concluded == ["MIT"]


def _embedded(tmp: Path, root: Path) -> _Graph:
    config = PitloomConfig(offline=True)
    wheel = write_wheel(tmp, "")
    return graph_of_sbom(
        embed_wheel_sbom(wheel, project_dir=root, pitloom_config=config)[2]
    )


@_needs_link
@pytest.mark.parametrize("route", ["directory", "clone", "hook", "embed-wheel"])
def test_a_licence_file_that_is_read_is_concluded_beside_one_outside(
    route: str, tmp_path: Path
) -> None:
    """Also where the metadata states none."""
    root = write_project(tmp_path / "d", Sources(files={"LICENSE": MIT_TEXT}))
    (tmp_path / "out").write_bytes(LGPL_TEXT)
    (root / "COPYING").symlink_to(Path("../out"))
    clone = reading_remote_clone(str(root)) if route == "clone" else nullcontext()
    if route == "hook":
        graph = project_graph(hook_metadata(root))
    elif route == "embed-wheel":
        graph = _embedded(tmp_path, root)
    else:
        with clone:
            graph = graph_of_sbom(generate_project_sbom(root, offline=True))
    found = licences_said(graph)
    assert (found.declared, found.concluded) == (["MIT"], ["MIT"])


@pytest.mark.parametrize(
    ("route", "name"),
    [
        ("directory", "../LICENSE"),
        ("hook", "../LICENSE"),
        ("embed-wheel", "../LICENSE"),
        ("sdist", "../LICENSE"),
        ("sdist", "/x/LICENSE"),
        ("sdist", "C:/x/LICENSE"),
    ],
)
def test_a_named_licence_file_outside_has_no_effect_on_the_licence(
    route: str, name: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "LICENSE").write_bytes(LGPL_TEXT)
    classifier = "License :: OSI Approved :: MIT License"
    table = f'license = {{file = "{name}"}}\nclassifiers = ["{classifier}"]\n'
    sources = Sources(table, f"Classifier: {classifier}\n")
    found = licences_said(ROUTES[route](tmp_path, sources))
    assert (found.declared, found.concluded) == (["MIT"], ["MIT"])
    assert not [one for one in caplog.messages if "concludes no licence" in one]


def test_a_license_file_header_that_leads_out_of_a_wheel(tmp_path: Path) -> None:
    (tmp_path / "LICENSE").write_bytes(LGPL_TEXT)
    sources = Sources(headers="License: MIT\nLicense-File: ../../../LICENSE\n")
    found = licences_said(ROUTES["wheel"](tmp_path, sources))
    assert (found.declared, found.concluded) == (["MIT"], ["MIT"])


def test_a_named_licence_file_of_a_zip_sdist_that_is_a_link_to_nothing(
    tmp_path: Path,
) -> None:
    pyproject = (
        b'[project]\nname = "demo"\nversion = "1.0"\nlicense = {file = "terms.txt"}\n'
    )
    graph = _zip(tmp_path, {"terms.txt": "gone"}, pyproject)
    want = [_record("terms.txt", _ZIP_SDIST)]
    assert outcomes_of(graph, main_package(graph)) == want


def _dependency(
    tmp: Path, headers: str, names: list[str], *, listed: bool = True
) -> Path:
    """An installed ``loomdep`` whose licence files *names* are links to
    nothing: *listed* as its ``License-File``, else at the root."""
    folder = "licenses/" if listed else ""
    site = install(tmp / "s", headers, {f"{folder}{n}": MIT_TEXT for n in names})
    for name in names:
        path = site / INFO / f"{folder}{name}"
        path.unlink()
        path.symlink_to("gone")
    return site


@_needs_link
@pytest.mark.parametrize("route", DEPENDENCY_ROUTES)
@pytest.mark.parametrize(
    ("headers", "is_listed"),
    [("", True), ("", False), (BSD, False), (MIT, True)],
    ids=["silent", "root", "family", "stated"],
)
def test_a_licence_link_to_nothing_of_a_dependency(
    route: str,
    headers: str,
    is_listed: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One the package lists is opened for its notices whatever the metadata
    states; one at the root is for a licence only."""
    site = _dependency(tmp_path, headers, ["LICENSE"], listed=is_listed)
    monkeypatch.syspath_prepend(str(site))
    graph = DEPENDENCY_ROUTES[route](tmp_path)
    path = f"{INFO}/{'licenses/' if is_listed else ''}LICENSE"
    assert outcomes_of(graph, package_id(graph)) == [_record(path)]
    assert said(caplog) == [line(path, GONE)]


@_needs_link
@pytest.mark.parametrize("name", ["LICENSE", "LICENSES/MIT.txt"])
def test_a_licence_link_out_of_a_dependency_has_no_effect_on_its_licence(
    name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    site = install(tmp_path / "s", "License: MIT\n", {f"licenses/{name}": b""})
    (tmp_path / "out").write_bytes(LGPL_TEXT)
    link = site / INFO / "licenses" / name
    link.unlink()
    link.symlink_to(tmp_path / "out")
    monkeypatch.syspath_prepend(str(site))
    graph = library_graph(tmp_path, read_files=True)
    package = package_id(graph)
    path = f"{INFO}/licenses/{name}"
    assert outcomes_of(graph, package) == [_record(path, why=_OUTSIDE)]
    assert said(caplog) == [line(path, OUT)]
    found = licences_said(graph, package)
    assert (found.declared, found.concluded) == (["MIT"], ["MIT"])


@_needs_link
@pytest.mark.parametrize(
    ("headers", "beside", "declared", "concluded"),
    [
        ("License: MIT\n", LGPL_TEXT, ["LGPL-2.1", "MIT"], []),
        ("License: MIT\n", None, ["MIT"], []),
        ("", MIT_TEXT, ["MIT"], ["MIT"]),
    ],
    ids=["another", "dead", "silent"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_link_out_of_a_dependency_hides_no_folder_of_licences(
    headers: str,
    beside: bytes | None,
    declared: list[str],
    concluded: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each licence is that of the package without the file outside."""
    files = {LICENSE: b"", "licenses/LICENSES/X.txt": beside or b""}
    site = install(tmp_path / "s", headers, files)
    (tmp_path / "out").write_bytes(MIT_TEXT)
    links = {LICENSE: str(tmp_path / "out")}
    if beside is None:
        links["licenses/LICENSES/X.txt"] = "gone"
    for name, target in links.items():
        (site / INFO / name).unlink()
        (site / INFO / name).symlink_to(target)
    monkeypatch.syspath_prepend(str(site))
    graph = library_graph(tmp_path, read_files=True)
    found = licences_said(graph, package_id(graph))
    assert (found.declared, found.concluded) == (declared, concluded)


@_needs_link
def test_the_links_past_the_cap_have_no_record_of_their_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    names = [f"LICENSE-{number}" for number in range(100, 140)]
    monkeypatch.syspath_prepend(str(_dependency(tmp_path, "", names)))
    graph = library_graph(tmp_path)
    found = outcomes_of(graph, package_id(graph))
    assert found[:CAP] == [_record(f"{INFO}/licenses/{one}") for one in names[:CAP]]
    assert len(said(caplog)) == CAP
    (past,) = found[CAP:]
    assert "Reason: over-license-file-limit" in past and "8 of 40 not read" in past


@pytest.mark.parametrize("name", ["licenses/LICENSE", "LICENSE"])
def test_a_licence_file_of_a_dependency_in_a_zip_archive(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = install(tmp_path / "s", "", {name: MIT_TEXT})
    packed = shutil.make_archive(str(tmp_path / "z"), "zip", site)
    with zip_on_path(monkeypatch, packed):
        graph = library_graph(tmp_path)
    assert outcomes_of(graph, package_id(graph)) == [_record(f"{INFO}/{name}")]


@pytest.mark.parametrize("route", DEPENDENCY_ROUTES)
@pytest.mark.parametrize("folder", ["licenses/", ""], ids=["listed", "root"])
@pytest.mark.parametrize("place", [pytest.param("link", marks=_needs_link), "zip"])
@pytest.mark.parametrize(
    ("row", "is_partial"),
    [("\n", False), ("a.py,,abc\n", False), (f"{INFO}/caf\xe9,,\n", True)],
    ids=["blank", "size", "own"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_licence_file_not_read_beside_a_damaged_record(
    route: str,
    folder: str,
    place: str,
    row: str,
    is_partial: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Each is said once: that the ``RECORD`` is damaged, when that can hide a
    licence file, and that the file of a good row is not read."""
    if place == "link":
        site = _dependency(tmp_path, "", ["LICENSE"], listed=bool(folder))
    else:
        site = install(tmp_path / "s", "", {f"{folder}LICENSE": MIT_TEXT})
    record = site / INFO / "RECORD"
    record.write_bytes(row.encode("latin-1") + record.read_bytes())
    if place == "link":
        monkeypatch.syspath_prepend(str(site))
        graph = DEPENDENCY_ROUTES[route](tmp_path)
    else:
        packed = shutil.make_archive(str(tmp_path / "z"), "zip", site)
        with zip_on_path(monkeypatch, packed):
            graph = DEPENDENCY_ROUTES[route](tmp_path)
    path = f"{INFO}/{folder}LICENSE"
    assert outcomes_of(graph, package_id(graph)) == [_record(path)]
    codes = sorted(code or "" for code, _ in coded(caplog))
    assert codes == ["file-unreadable", *["text-malformed/record"] * is_partial]


@pytest.mark.parametrize("read", [pytest.param(_directory, marks=_needs_link), _zip])
def test_the_links_of_a_project_past_the_cap_are_counted(
    read: Callable[[Path, _Links], _Graph], tmp_path: Path
) -> None:
    graph = read(tmp_path, {f"LICENSE-{n}": "gone" for n in range(100, 140)})
    found = outcomes_of(graph, main_package(graph))
    assert len(found) == CAP + 1
    assert "Source: LICENSE-132 " in found[-1] and "8 of 40 not read" in found[-1]
