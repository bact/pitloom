# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file that counts and was not read leaves the licence open: what is
stated stays declared, none is concluded, and one warning says why, on every
route of a project.

See also: tests/assemble/test_licence_source_outcomes_links.py (links) and
tests/assemble/test_licence_source_outcomes.py (the records) and
tests/assemble/test_licence_file_unread_dependency.py (a dependency's).
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import pytest

from pitloom._embed_overlay import adopt_project_authors
from pitloom.assemble import generate_project_sbom
from pitloom.core import file_identity
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.internal_error import InternalError
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES, LICENSE_FILES_MAX
from pitloom.extract.project import _pyproject_license
from pitloom.extract.project._pyproject_license import (
    license_table_file,
    unread_license_file,
)
from tests._lfs import lfs_pointer_bytes
from tests._license_graph import hook_metadata, project_graph
from tests._root_licence import (
    MIT_TEXT,
    ROUTES,
    Sources,
    graph_of_sbom,
    said,
    write_project,
)
from tests._symlink import CAN_SYMLINK

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_MIT = Sources('license = "MIT"\n', "License-Expression: MIT\n")
_NONE = "so Pitloom concludes no licence"
_NOT_TEXT = f"licence file is not plain UTF-8 text; no licence read from it, {_NONE}"
_BIG = b"x" * (LICENSE_FILE_MAX_BYTES + 1)
_POINTER = lfs_pointer_bytes(MIT_TEXT)
_UTF_16 = MIT_TEXT.decode().encode("utf-16")
_PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n" + bytes(range(256)) * 4
_LATIN_1 = "Copyright (c) 2020 José Nuñez\n".encode("latin-1")
#: Copyright lines of a file in Latin-1.
_NOTICES = (
    "Copyright \xa9 2020 José Nuñez\n",
    "\xa9 2020 José\nAll rights reserved.\n",
    " * Copyright 2020 José\n",
    "\xa9 2020 José Nuñez\n" * 9,
)
#: Copyright lines with stray control characters.
_STRAY = (b"Copyright 2020 \x0bAcme\n", b"\x1b[1mCopyright\x1b[0m 2020 Ac\x00me\n")
_MANY = {f"LICENSE-{n}": MIT_TEXT for n in range(100, 101 + LICENSE_FILES_MAX)}

#: The licence files of a package, and the code and the words of the warning.
_UNREAD: dict[str, tuple[dict[str, bytes], str, str]] = {
    "big": ({"LICENSE": _BIG}, "over-cap", f"cap; not read, {_NONE}"),
    "many": (_MANY, "over-cap", f"1 of its 33 licence files not read, {_NONE}"),
    "pointer": (
        {"LICENSE": _POINTER},
        "license-lfs-pointer",
        f"Git LFS pointer, not the licence text; no licence read from it, {_NONE}",
    ),
    "utf-16": ({"LICENSE": _UTF_16}, "license-unreadable", _NOT_TEXT),
    "pdf": ({"LICENSE": _PDF}, "license-unreadable", _NOT_TEXT),
    # too short to be a licence's text, had it been one
    "short": ({"LICENSE": "MIT".encode("utf-16")}, "license-unreadable", _NOT_TEXT),
    "own-end": (
        {"LICENSE": b"The terms of Acme for this product.\n" * 9 + b"\x1a"},
        "license-unreadable",
        _NOT_TEXT,
    ),
    # another file that is read, and agrees, does not tell what this one says
    "beside": (
        {"LICENSE": MIT_TEXT, "COPYING": _POINTER},
        "license-lfs-pointer",
        _NONE,
    ),
}


def _open_lines(caplog: pytest.LogCaptureFixture) -> list[tuple[int, str, str]]:
    return [
        (r.levelno, getattr(r, "pitloom_code", ""), r.getMessage())
        for r in caplog.records
        if _NONE in r.getMessage()
    ]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("case", _UNREAD)
@pytest.mark.parametrize("stated", [True, False], ids=["stated", "silent"])
def test_a_file_that_was_not_read_leaves_none_concluded(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    case: str,
    stated: bool,
) -> None:
    files, code, words = _UNREAD[case]
    sources = (_MIT if stated else Sources())._replace(files=files)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    is_read = MIT_TEXT in files.values()
    assert found.declared == ["MIT"] * (stated or is_read)
    assert (found.concluded, found.conflicts) == ([], [])
    ((level, said_code, line),) = _open_lines(caplog)
    assert (level, said_code) == (logging.WARNING, code)
    assert words in line


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    "files",
    [
        {"LICENSE": b""},
        {"COPYRIGHT": _LATIN_1},
        {"LICENSE": MIT_TEXT.replace(b"MIT", b"MIT \xe9", 1)},
        # a file whose name does not count
        {"LICENSE-third-party.txt": _POINTER},
        {"LICENSE": MIT_TEXT, "CITATION.cff": _BIG},
        {"LICENSE": MIT_TEXT, "codemeta.json": _POINTER},
        {"codemeta.json": b'{"license": "In-house \\u0001 terms"}'},
        {"LICENSE": b"\xff\xfe \0\n\0"},
        *({"COPYRIGHT": text.encode("latin-1")} for text in _NOTICES),
        {"COPYRIGHT": b"Copyright 2020 Acme\n\x1a"},
        {"LICENSE": b"See the website.\n\0\0"},
        *({"COPYRIGHT": text} for text in _STRAY),
    ],
    ids=[
        *("blank", "copyright", "latin-1", "bundled", "citation", "codemeta", "value"),
        *("blank-utf-16", "sign", "two-lines", "comment", "many"),
        *("old-end", "nul-end", "stray", "colour"),
    ],
)
def test_what_leaves_the_conclusion(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    files: dict[str, bytes],
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, _MIT._replace(files=files)))
    assert (found.declared, found.concluded) == (["MIT"], ["MIT"])
    assert not _open_lines(caplog)


def _named(name: str, data: bytes) -> Sources:
    """A project that states ``MIT`` by a classifier, and the licence file *name*
    by its ``license`` table."""
    table = (
        f'license = {{file = "{name}"}}\n'
        'classifiers = ["License :: OSI Approved :: MIT License"]\n'
    )
    headers = "Classifier: License :: OSI Approved :: MIT License\n"
    return Sources(table, headers, {name: data})


@pytest.mark.parametrize("name", ["terms.txt", "LICENSE"])
@pytest.mark.parametrize("route", ["directory", "hook", "sdist", "embed-wheel"])
def test_a_named_pointer_leaves_none_concluded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, name: str
) -> None:
    """A ``license.file`` counts whatever its name."""
    found = said(ROUTES[route](tmp_path, _named(name, _POINTER)))
    assert (found.declared, found.concluded) == (["MIT"], [])
    assert len(_open_lines(caplog)) == 1


def test_a_named_file_of_an_sdist_that_is_no_text(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A directory with one is refused, as by its build backend."""
    found = said(ROUTES["sdist"](tmp_path, _named("terms.txt", _UTF_16)))
    assert (found.declared, found.concluded) == (["MIT"], [])
    ((_, code, _),) = _open_lines(caplog)
    assert code == "license-unreadable"


@pytest.mark.parametrize("name", ["docs/T", "LICENSE"])
@pytest.mark.parametrize("route", ["directory", "hook", "sdist", "embed-wheel"])
def test_a_named_file_over_the_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, name: str
) -> None:
    found = said(ROUTES[route](tmp_path, _named(name, _BIG)))
    assert (found.declared, found.concluded) == (["MIT"], [])
    ((_, code, _),) = _open_lines(caplog)
    assert code.startswith("over-cap")


@pytest.mark.parametrize("data", [_POINTER, _BIG], ids=["pointer", "big"])
@pytest.mark.parametrize("route", ["directory", "hook", "sdist", "embed-wheel"])
def test_a_citation_named_as_the_licence_file_leaves_the_conclusion(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, data: bytes
) -> None:
    found = said(ROUTES[route](tmp_path, _named("CITATION.cff", data)))
    assert "MIT" in found.declared
    assert not _open_lines(caplog)


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
@pytest.mark.parametrize("name", ["LICENSE", "CITATION.cff"])
def test_a_named_link_out_of_the_project_has_no_effect(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str
) -> None:
    (tmp_path / "OUT").write_bytes(MIT_TEXT)
    project = write_project(tmp_path / "d", _named(name, b"")._replace(files={}))
    (project / name).symlink_to(tmp_path / "OUT")
    graph = graph_of_sbom(generate_project_sbom(project, offline=True))
    assert said(graph).concluded == ["MIT"]
    assert not _open_lines(caplog)
    for_field = [one for one in caplog.messages if "for project.license.file;" in one]
    assert len(for_field) == (name == "CITATION.cff")


@pytest.mark.parametrize("data", [_POINTER, _BIG], ids=["pointer", "big"])
def test_a_wheel_that_lists_its_citation(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, data: bytes
) -> None:
    headers = _MIT.headers + "License-File: CITATION.cff\n"
    sources = Sources("", headers, {"CITATION.cff": data})
    assert said(ROUTES["wheel"](tmp_path, sources)).concluded == ["MIT"]
    assert not _open_lines(caplog)


@pytest.mark.parametrize("data", [_POINTER, _UTF_16], ids=["pointer", "utf-16"])
def test_the_licence_a_caller_concludes_stands(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, data: bytes
) -> None:
    project = write_project(tmp_path / "d", _MIT._replace(files={"LICENSE": data}))
    metadata = hook_metadata(project)
    metadata.license_concluded = "ISC"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(project_graph(metadata))
    assert (found.declared, found.concluded) == (["MIT"], ["ISC"])
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert "license-unreadable" not in codes


def test_a_conclusion_of_the_caller_hides_no_later_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The same file, first with a caller's licence and then without."""
    project = write_project(tmp_path / "d", _MIT._replace(files={"LICENSE": _UTF_16}))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for concluded in ("ISC", None):
            metadata = hook_metadata(project)
            metadata.license_concluded = concluded
            found = said(project_graph(metadata))
    assert found.concluded == []
    assert len(_open_lines(caplog)) == 1


@pytest.mark.parametrize(
    ("name", "data"), [("LICENSE", _UTF_16), ("terms.txt", _POINTER)]
)
def test_each_project_has_its_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, data: bytes
) -> None:
    """Two projects made in one process, with the same file."""
    sources = (
        _named(name, data) if data is _POINTER else _MIT._replace(files={name: data})
    )
    for project in ("one", "two"):
        root = write_project(tmp_path / project, sources)
        manifest = root / "pyproject.toml"
        text = manifest.read_text(encoding="utf-8")
        assert 'name = "demo"' in text
        manifest.write_bytes(text.replace('"demo"', f'"{project}"', 1).encode())
        for _ in range(2):
            assert not said(
                graph_of_sbom(generate_project_sbom(root, offline=True))
            ).concluded
    assert len(_open_lines(caplog)) == 2


@pytest.mark.parametrize("is_stated", [True, False])
def test_a_copyright_file_in_latin_1_is_no_open_licence(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, is_stated: bool
) -> None:
    sources = (_MIT if is_stated else Sources())._replace(
        files={"COPYRIGHT": _NOTICES[0].encode("latin-1")}
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES["directory"](tmp_path, sources)
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert "license-unreadable" not in codes


@pytest.mark.parametrize("route", ["directory", "hook"])
def test_a_named_file_from_the_root_of_the_disk(tmp_path: Path, route: str) -> None:
    (tmp_path / "OUT").write_bytes(MIT_TEXT)
    sources = _named((tmp_path / "OUT").as_posix(), b"")._replace(files={})
    found = said(ROUTES[route](tmp_path, sources))
    assert (found.declared, found.concluded) == (["MIT"], ["MIT"])


def test_a_pointer_of_a_clone_is_told_how_to_clone(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with reading_remote_clone():
        ROUTES["directory"](tmp_path, _MIT._replace(files={"LICENSE": _POINTER}))
    ((_, _, line),) = _open_lines(caplog)
    assert line.endswith(f"{_NONE}; clone with git lfs, then run on the directory")


@pytest.mark.parametrize("route", ["directory", "hook"])
def test_a_named_file_over_the_cap_shows_no_path_of_this_machine(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str
) -> None:
    name = "docs/T"
    project = write_project(tmp_path / "d", _named(name, _BIG))
    file = project / "pyproject.toml"
    text = file.read_text(encoding="utf-8")
    whole = (project / name).as_posix()
    file.write_text(text.replace(f'"{name}"', f'"{whole}"'), encoding="utf-8")
    assert whole in file.read_text(encoding="utf-8")
    if route == "hook":
        graph = project_graph(hook_metadata(project))
    else:
        graph = graph_of_sbom(generate_project_sbom(project, offline=True))
    assert said(graph).concluded == []
    ((_, _, line),) = _open_lines(caplog)
    assert line.startswith("FILE=docs/T: ")
    assert project.as_posix() not in str(graph)


def test_a_named_pointer_beside_a_file_of_the_same_name(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Of two names that differ in case each is read: the second has its line too,
    also where the current directory holds a ``LICENSE`` and ignores the case."""
    on_disk = Path("LICENSE")
    monkeypatch.setattr(_pyproject_license, "_on_disk", lambda *_args: on_disk)
    files = {"LICENSE": MIT_TEXT, "license": _POINTER}
    sources = _named("license", b"")._replace(files=files)
    found = said(ROUTES["sdist"](tmp_path, sources))
    assert (found.declared, found.concluded) == (["MIT"], [])
    ((_, _, line),) = _open_lines(caplog)
    assert line.startswith("FILE=demo-1.0.tar.gz:license: ")


@pytest.mark.parametrize("route", ["directory", "hook"])
@pytest.mark.parametrize("data", [_POINTER, _BIG], ids=["pointer", "big"])
def test_a_file_named_in_another_letter_case(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, data: bytes
) -> None:
    """On a file system that ignores the case, it is one file, with one line."""
    root = tmp_path / ("demo-1.0" if route == "hook" else "d")
    sources = _named("license", b"")._replace(files={"LICENSE": data})
    project = write_project(root, sources)
    if not (project / "license").exists():
        pytest.skip("needs a file system that ignores the case")
    assert not said(
        project_graph(hook_metadata(project))
        if route == "hook"
        else graph_of_sbom(generate_project_sbom(project, offline=True))
    ).concluded
    ((_, _, line),) = _open_lines(caplog)
    assert line.startswith("FILE=LICENSE: ")


def test_the_label_of_a_file_is_spelt_as_its_directory_lists_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As above, on any file system: two links of one file, one of them listed."""
    (tmp_path / "LICENSE").write_bytes(MIT_TEXT)
    if not (tmp_path / "license").exists():
        os.link(tmp_path / "LICENSE", tmp_path / "license")
    monkeypatch.setattr(file_identity, "_listdir", lambda _: ["LICENSE"])
    found = license_table_file("x", tmp_path / "license", tmp_path)
    assert found is not None
    assert found.source.label == "LICENSE"


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
@pytest.mark.parametrize("name", ["docs/T", "CITATION.cff"])
def test_a_named_link_to_nothing_beside_a_wheel(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str
) -> None:
    """The project cannot be read for it; the wheel's licence is left open."""
    (tmp_path / "docs").mkdir()
    write_project(tmp_path, _named(name, b"")._replace(files={}))
    (tmp_path / name).symlink_to("nothing")
    tried = unread_license_file(tmp_path)
    counts = name == "docs/T"
    assert tried is not None
    assert (tried.is_open, len(_open_lines(caplog))) == (counts, counts)
    metadata = hook_metadata(write_project(tmp_path / "wheel", _MIT))
    assert said(project_graph(metadata)).concluded == ["MIT"]
    assert not adopt_project_authors(metadata, tmp_path)
    assert said(project_graph(metadata)).concluded == ([] if counts else ["MIT"])


def test_an_error_of_the_program_is_not_hidden(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object, **__: object) -> None:
        raise InternalError("x")

    write_project(tmp_path, _named("LICENSE", MIT_TEXT))
    monkeypatch.setattr(_pyproject_license, "read_license_bytes", fail)
    with pytest.raises(InternalError):
        unread_license_file(tmp_path)


@pytest.mark.parametrize("name", ["docs/../LICENSE", "../d/LICENSE", "./LICENSE"])
@pytest.mark.parametrize("data", [_POINTER, _BIG], ids=["pointer", "big"])
def test_a_file_has_one_name_however_it_is_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, data: bytes
) -> None:
    files = {"LICENSE": data, "docs/x": b""}
    project = write_project(tmp_path / "d", _named(name, b"")._replace(files=files))
    graph = graph_of_sbom(generate_project_sbom(project, offline=True))
    assert said(graph).concluded == []
    ((_, _, line),) = _open_lines(caplog)
    assert line.startswith("FILE=LICENSE: ")
    assert name not in json.dumps(graph)


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
def test_a_name_that_goes_up_from_a_link_is_not_shortened(tmp_path: Path) -> None:
    """``docs/../LICENSE`` is then beside what ``docs`` leads to."""
    (tmp_path / "a" / "docs").mkdir(parents=True)
    (tmp_path / "a" / "LICENSE").write_bytes(MIT_TEXT)
    (tmp_path / "docs").symlink_to(Path("a", "docs"), target_is_directory=True)
    (tmp_path / "LICENSE").write_bytes(MIT_TEXT + b"\n")
    path = tmp_path / "docs" / ".." / "LICENSE"
    if path.read_bytes() != MIT_TEXT:
        pytest.skip("the system shortens the name itself")
    # pylint: disable-next=protected-access
    assert _pyproject_license._on_disk(path, tmp_path) == path
    # inside by its link, outside once shortened
    path = tmp_path / "docs" / ".." / ".." / "LICENSE"
    assert path.read_bytes() == MIT_TEXT + b"\n"
    # pylint: disable-next=protected-access
    assert _pyproject_license._on_disk(path, tmp_path) == path


@pytest.mark.parametrize(
    ("table", "is_open"),
    [
        ('license = {file = "docs/T"}', True),
        ('license = {file = "big"}', True),
        ('license = {file = "../LICENSE"}', False),
        ('license = {file = "read"}', None),
        ('license = {file = "none"}', None),
        ("license = {file = 1}", None),
        ('license = "MIT"', None),
        ("license = [", None),
    ],
    ids=["pointer", "big", "outside", "read", "missing", "number", "text", "no-toml"],
)
def test_the_named_file_of_a_project_that_is_not_read(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    table: str,
    is_open: bool | None,
) -> None:
    files = {"docs/T": _POINTER, "big": _BIG, "read": MIT_TEXT}
    (tmp_path / "LICENSE").write_bytes(MIT_TEXT)
    project = write_project(tmp_path / "d", Sources(table + "\n", "", files))
    tried = unread_license_file(project)
    assert (None if tried is None else tried.is_open) is is_open
    assert len(_open_lines(caplog)) == bool(is_open)


def test_a_named_file_whose_name_is_none(tmp_path: Path) -> None:
    project = write_project(tmp_path, _named("a\\u0000b", b"")._replace(files={}))
    with pytest.raises(ValueError, match="License file not found"):
        generate_project_sbom(project)
