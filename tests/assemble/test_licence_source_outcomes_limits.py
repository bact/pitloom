# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcomes of licence files Pitloom does not read (past the cap
of files, outside the project, not readable), and how the outcomes of a
licence are written: every form and detail, a hostile name, a merge.

See also: tests/assemble/test_licence_source_outcomes.py (one per reason),
tests/assemble/test_license_files_cap.py (the warning of the cap).
"""

from __future__ import annotations

import functools
import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    generate_merged_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.path_confine import open_inside
from pitloom.core.provenance import ProvenanceConfig
from pitloom.extract import _license_detect
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES, LICENSE_FILES_MAX
from tests._installed_dependency import INFO, install, library_graph, package_id
from tests._lfs import lfs_pointer_bytes
from tests._licence_outcomes import outcomes_of
from tests._license_graph import hook_metadata, project_graph
from tests._raw_archive import write_raw_zip
from tests._root_licence import (
    MIT_TEXT,
    ROUTES,
    Sources,
    graph_of_sbom,
    main_package,
    write_project,
)
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_MIT = Sources('license = {text = "MIT"}\n', "License: MIT\n")
_OUTSIDE = "Outcome: refused | Reason: outside-project | Reason-Class: policy"
_NAMES_NONE = (
    "Outcome: inconclusive | Reason: names-no-license | Reason-Class: inconclusive"
)
_OVER = "Outcome: refused | Reason: over-license-file-limit | Reason-Class: limit"
_BIG = b"x" * (LICENSE_FILE_MAX_BYTES + 1)
_BYTES_NOTE = f"Note: license detection, byte limit {LICENSE_FILE_MAX_BYTES}"

_Graph = list[dict[str, Any]]


def _wheel(tmp: Path, files: dict[str, bytes]) -> _Graph:
    """The SBOM of a wheel that holds the licence *files*."""
    info = "demo-1.0.dist-info"
    members = {
        "demo/__init__.py": b"",
        f"{info}/METADATA": b"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n",
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
        f"{info}/RECORD": b"",
        **{f"{info}/licenses/{name}": data for name, data in files.items()},
    }
    path = write_raw_zip(tmp / "demo-1.0-py3-none-any.whl", members)
    return graph_of_sbom(generate_wheel_sbom(path, offline=True))


def _of_dependency(tmp: Path, files: dict[str, bytes]) -> list[str]:
    listed = {f"licenses/{name}": data for name, data in files.items()}
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(install(tmp / "site", "", listed)))
        graph = library_graph(tmp)
    return outcomes_of(graph, package_id(graph))


def _of_project(route: str, tmp: Path, files: dict[str, bytes]) -> list[str]:
    graph = ROUTES[route](tmp, Sources(files=files))
    return outcomes_of(graph, main_package(graph))


def _of_wheel(tmp: Path, files: dict[str, bytes]) -> list[str]:
    graph = _wheel(tmp, files)
    return outcomes_of(graph, main_package(graph))


#: By route: its reading of the outcomes, the folder of a file's ``Source``
#: and its ``Container``.
_BY_ROUTE: dict[str, tuple[Callable[[Path, dict[str, bytes]], list[str]], str, str]] = {
    "directory": (functools.partial(_of_project, "directory"), "", ""),
    "hook": (functools.partial(_of_project, "hook"), "", ""),
    "sdist": (
        functools.partial(_of_project, "sdist"),
        "",
        " | Container: demo-1.0.tar.gz",
    ),
    "wheel": (
        _of_wheel,
        "demo-1.0.dist-info/licenses/",
        " | Container: demo-1.0-py3-none-any.whl",
    ),
    "dependency": (_of_dependency, f"{INFO}/licenses/", ""),
}


@pytest.mark.parametrize("over", [0, 1, 8])
@pytest.mark.parametrize("route", _BY_ROUTE)
def test_the_files_past_the_cap_of_files_have_one_record(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, over: int
) -> None:
    read, folder, container = _BY_ROUTE[route]
    count = LICENSE_FILES_MAX + over
    # each is the MIT text: only one not read has an outcome
    files = {f"LICENSE-{n:02}": MIT_TEXT for n in range(count)}
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        found = read(tmp_path, files)
    note = f"license files, file limit {LICENSE_FILES_MAX}; {over} of {count} not read"
    record = (
        f"Source: {folder}LICENSE-{LICENSE_FILES_MAX} | Kind: package-file"
        f"{container} | {_OVER} | Note: {note}"
    )
    assert found == [record] * bool(over)
    said = f"{over} of its {count} licence files not read"
    assert any(said in message for message in caplog.messages) == bool(over)


def test_a_file_of_the_folder_that_is_no_text_is_recorded(tmp_path: Path) -> None:
    """The licence is the file at the top; those of the folder are tried."""
    files = {
        "LICENSE": MIT_TEXT,
        "LICENSES/A.txt": b"See the web site.\n",
        "LICENSES/B.txt": b"%PDF-1.4\n\xe2\xe3\x00\x01\xff" * 9,
    }
    assert _of_dependency(tmp_path, files) == [
        f"Source: {INFO}/licenses/LICENSES/B.txt | Kind: package-file | "
        "Outcome: failed | Reason: format-unsupported | Reason-Class: unable"
    ]


@pytest.mark.parametrize("route", ["wheel", "dependency"])
def test_a_file_over_the_byte_cap_beside_one_read(tmp_path: Path, route: str) -> None:
    read, folder, container = _BY_ROUTE[route]
    assert read(tmp_path, {"LICENSE-A": _BIG, "LICENSE-B": MIT_TEXT}) == [
        f"Source: {folder}LICENSE-A | Kind: package-file{container} | {_OVER} "
        f"| {_BYTES_NOTE}"
    ]


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (
            _BIG,
            f"Source: {INFO}/licenses/LICENSE | Kind: package-file | {_OVER} "
            f"| {_BYTES_NOTE}",
        ),
        (
            lfs_pointer_bytes(MIT_TEXT),
            f"Source: {INFO}/licenses/LICENSE | Kind: pointer | Outcome: refused "
            "| Reason: lfs-pointer | Reason-Class: reference",
        ),
        (b"See the web site.\n", None),
    ],
    ids=["cap", "pointer", "read"],
)
@pytest.mark.parametrize("read_files", [False, True])
def test_a_dependency_file_opened_for_its_notices_too(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    data: bytes,
    expected: str | None,
    read_files: bool,
) -> None:
    # A file is opened for its copyright notices whatever the metadata states;
    # for a licence only with *read_files*, as the metadata names one.
    files = {"licenses/LICENSE": data}
    monkeypatch.syspath_prepend(str(install(tmp_path / "s", _MIT.headers, files)))
    graph = library_graph(tmp_path, read_files=read_files)
    # The one read names none, and stops no conclusion.
    given = [] if expected is None else [expected]
    assert outcomes_of(graph, package_id(graph)) == given


def _named(name: str) -> Sources:
    return Sources(f"license = {{file = {json.dumps(name)}}}\n", files={})


@pytest.mark.parametrize("absolute", [False, True])
def test_a_named_file_outside_the_project(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, absolute: bool
) -> None:
    outer = tmp_path / "OUTER"
    outer.write_bytes(MIT_TEXT)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = ROUTES["directory"](
            tmp_path, _named(str(outer) if absolute else "../OUTER")
        )
    # an absolute path differs between machines: the key stands for it
    source = (
        "pyproject.toml | Kind: manifest | Location: project.license.file"
        if absolute
        else "../OUTER | Kind: package-file"
    )
    assert outcomes_of(graph, main_package(graph)) == [f"Source: {source} | {_OUTSIDE}"]
    assert tmp_path.name not in json.dumps(graph)
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("file-unreadable/outside-project") == 1


@pytest.mark.parametrize(
    "read_error", [None, PermissionError("no")], ids=["link", "denied"]
)
def test_a_licence_file_that_is_not_opened(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    read_error: OSError | None,
) -> None:
    project = write_project(tmp_path / "p", _MIT)
    if read_error is None:
        (tmp_path / "OUTER").write_bytes(MIT_TEXT)
        try:
            (project / "LICENSE").symlink_to(tmp_path / "OUTER")
        except OSError:
            pytest.skip("no symbolic link here")
        expected, code = _OUTSIDE, "file-unreadable/outside-project"
    else:
        (project / "LICENSE").write_bytes(MIT_TEXT)

        real = open_inside

        def refuse(path: Path, *args: Any, **kwargs: Any) -> Any:
            if path.name == "LICENSE":
                raise read_error
            return real(path, *args, **kwargs)

        monkeypatch.setattr(_license_detect, "open_inside", refuse)
        expected = "Outcome: failed | Reason: file-unreadable | Reason-Class: fault"
        code = "file-unreadable"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = graph_of_sbom(generate_project_sbom(project, offline=True))
    assert outcomes_of(graph, main_package(graph)) == [
        f"Source: LICENSE | Kind: package-file | {expected}"
    ]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count(code) == 1


@pytest.mark.parametrize("route", ["directory", "hook"])
def test_a_folder_named_as_a_licence_file_has_none(tmp_path: Path, route: str) -> None:
    project = write_project(tmp_path / "d", _MIT)
    (project / "LICENSE").mkdir()
    (project / "LICENSE" / "text").write_bytes(b"See the web site.\n")
    if route == "directory":
        graph = graph_of_sbom(generate_project_sbom(project, offline=True))
    else:
        graph = project_graph(hook_metadata(project))
    assert not outcomes_of(graph, main_package(graph))


@pytest.mark.parametrize("table", ["COPYRIGHT.legal", "LICENSE"])
@pytest.mark.parametrize("route", ["directory", "sdist"])
def test_a_pointer_a_table_names_has_one_record(
    tmp_path: Path, route: str, table: str
) -> None:
    sources = _named(table)._replace(files={table: lfs_pointer_bytes(MIT_TEXT)})
    graph = ROUTES[route](tmp_path, sources)
    container = " | Container: demo-1.0.tar.gz" if route == "sdist" else ""
    assert outcomes_of(graph, main_package(graph)) == [
        f"Source: {table} | Kind: pointer{container} | Outcome: refused "
        "| Reason: lfs-pointer | Reason-Class: reference"
    ]


def test_a_file_a_table_names_in_an_sdist_over_the_cap(tmp_path: Path) -> None:
    sources = _named("legal.txt")._replace(files={"legal.txt": _BIG})
    graph = ROUTES["sdist"](tmp_path, sources)
    assert outcomes_of(graph, main_package(graph)) == [
        "Source: legal.txt | Kind: package-file | Container: demo-1.0.tar.gz "
        f"| {_OVER} | {_BYTES_NOTE}"
    ]


_RECORD = f"Source: LICENSE | Kind: package-file | {_NAMES_NONE}"
_FIXED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")


@pytest.mark.parametrize("detail", ["minimal", "full"])
@pytest.mark.parametrize("fmt", ["comment", "annotation", "both"])
def test_every_form_and_detail_keeps_them(
    tmp_path: Path, fmt: str, detail: str
) -> None:
    files = {"LICENSE": b"See the web site.\n"}
    project = write_project(tmp_path / "p", _MIT._replace(files=files))
    config = ProvenanceConfig(format=fmt, detail=detail)
    sbom = generate_project_sbom(project, offline=True, provenance=config)
    graph = graph_of_sbom(sbom)
    subject = main_package(graph)
    (package,) = [e for e in graph if e.get("spdxId") == subject]
    assert outcomes_of(graph, subject) == [_RECORD] * (fmt != "comment")
    written = package.get("comment", "").splitlines()
    assert written.count(f"Source outcome/1: {_RECORD}") == (fmt != "annotation")


def test_a_hostile_file_name_forges_no_segment(tmp_path: Path) -> None:
    name = "LICENSE-A | Outcome: used | Reason: x; y\n"
    sources = _MIT._replace(files={name: b"See the web site.\n"})
    graph = ROUTES["sdist"](tmp_path, sources)
    (record,) = outcomes_of(graph, main_package(graph))
    keys = [segment.split(": ")[0] for segment in record.split(" | ")]
    assert keys == ["Source", "Kind", "Container", "Outcome", "Reason", "Reason-Class"]
    assert record.endswith(_NAMES_NONE)
    assert "\n" not in record


def test_a_merge_keeps_them(tmp_path: Path) -> None:
    files = {"LICENSE": b"See the web site.\n", "COPYING": _BIG}
    project = write_project(tmp_path / "p", _MIT._replace(files=files))
    sbom = generate_project_sbom(project, offline=True, creation_metadata=_FIXED)
    folder = tmp_path / "fragments"
    folder.mkdir()
    (folder / "demo.spdx3.json").write_bytes(sbom.encode())
    before = graph_of_sbom(sbom)
    expected = outcomes_of(before, main_package(before))
    assert len(expected) == 2
    merged_sbom = generate_merged_sbom(folder)
    (tmp_path / "merged.json").write_bytes(merged_sbom.encode())
    assert_spdx3_valid(folder / "demo.spdx3.json", tmp_path / "merged.json")
    merged = graph_of_sbom(merged_sbom)
    (package,) = [
        e["spdxId"]
        for e in merged
        if e["type"] == "software_Package" and e["name"] == "demo"
    ]
    assert outcomes_of(merged, package) == expected
