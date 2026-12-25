# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core Metadata that is not UTF-8, on each route that reads one."""

from __future__ import annotations

import errno
import io
import json
import sys
import tarfile
from importlib.metadata import PathDistribution, distribution
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.core_metadata_text import decode_core_metadata, installed_files
from tests._wheel_fixtures import make_wheel

pytestmark = pytest.mark.platform

CODE = "text-malformed/not-utf8"
HEAD = b"Metadata-Version: 2.1\nName: loomdep\nVersion: 1.0\n"
LATIN = HEAD + b"Summary: caf\xe9\n"


@pytest.mark.parametrize(
    ("raw", "touched"),
    [
        (HEAD + "Summary: caf\u00e9\n".encode(), False),
        (HEAD + "Summary: \ufffd\n".encode(), False),
        (LATIN, True),
        (HEAD + b"\ncaf\xe9\n", False),
        (HEAD + b"description: caf\xe9\n", False),
        (HEAD + "DESCRIPTION: \u00e9\n".encode() + b"\n\xe9", False),
        (HEAD + b"X-\xe9: a\n", True),
        (b"\xff\xfe\x00", True),
        (b"", False),
    ],
    ids=[
        "utf8",
        "own-fffd",
        "summary",
        "body",
        "description",
        "capitals",
        "name",
        "no-header",
        "empty",
    ],
)
def test_only_a_byte_an_sbom_can_hold_counts(raw: bytes, touched: bool) -> None:
    text, found = decode_core_metadata(raw)
    assert found is touched
    assert text == raw.decode("utf-8", "replace")


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == CODE
    ]


def _package(sbom: str, name: str = "loomdep") -> dict[str, Any]:
    (found,) = [
        e
        for e in json.loads(sbom)["@graph"]
        if e["type"] == "software_Package" and e["name"] == name
    ]
    return dict(found)


@pytest.mark.parametrize("header", [b"Name: loomd\xe9p\n", b"version: 1.\xe90\n"])
def test_a_name_or_version_that_does_not_decode_is_not_stated(header: bytes) -> None:
    """U+FFFD is in no name, no version and no package URL."""
    text, touched = decode_core_metadata(b"A: \xe9\n" + header + b"\nVersion: \xe9\n")
    assert touched
    assert text == "A: \ufffd\n\nVersion: \ufffd\n"


@pytest.mark.parametrize("folder", ["loomdep-1.0.dist-info", "loomdep.egg-info"])
@pytest.mark.parametrize("pinned", ["", "==1.0"], ids=["range", "pin"])
def test_a_dependency_is_read_and_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    folder: str,
    pinned: str,
) -> None:
    """One byte used to end ``loom project`` with an uncoded error."""
    info = tmp_path / "site" / folder
    info.mkdir(parents=True)
    file = "METADATA" if folder.endswith("dist-info") else "PKG-INFO"
    (info / file).write_bytes(LATIN)
    monkeypatch.setattr(sys, "path", [str(tmp_path / "site"), *sys.path])
    project = tmp_path / "p"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        f'[project]\nname = "demo"\nversion = "1"\ndependencies = ["loomdep{pinned}"]\n'
    )
    package = _package(generate_project_sbom(project, offline=True))
    assert package["software_packageVersion"] == "1.0"
    assert package["description"] == "caf\ufffd"
    (line,) = _codes(caplog)
    assert "PACKAGE=loomdep" in line


@pytest.mark.parametrize("version", [b"UNKNOWN", b"", b" ", b"1.\xe9"], ids=repr)
def test_a_dependency_that_states_no_version_gets_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: bytes
) -> None:
    info = tmp_path / "site" / "loomdep.egg-info"
    info.mkdir(parents=True)
    (info / "PKG-INFO").write_bytes(b"Name: loomdep\nVersion: " + version + b"\n")
    monkeypatch.setattr(sys, "path", [str(tmp_path / "site"), *sys.path])
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\ndependencies = ["loomdep"]\n'
    )
    package = _package(generate_project_sbom(tmp_path, offline=True))
    assert "software_packageVersion" not in package
    assert package["software_packageUrl"] == "pkg:pypi/loomdep"
    assert "version:" not in package.get("comment", "")


def test_a_wheel_says_it_once(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    member = "loomdep-1.0.dist-info/METADATA"
    wheel = make_wheel(tmp_path, name="loomdep", extra={member: LATIN})
    package = _package(generate_wheel_sbom(wheel, offline=True))
    assert package["description"] == "caf\ufffd"
    (line,) = _codes(caplog)
    assert "loomdep-1.0-py3-none-any.whl:loomdep-1.0.dist-info/METADATA" in line


def test_an_sdist_says_it_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "loomdep-1.0.tar.gz"
    with tarfile.open(path, "w:gz") as tar:
        member = tarfile.TarInfo("loomdep-1.0/PKG-INFO")
        member.size = len(LATIN)
        tar.addfile(member, io.BytesIO(LATIN))
    package = _package(generate_project_sbom(path, offline=True))
    assert package["description"] == "caf\ufffd"
    (line,) = _codes(caplog)
    assert "loomdep-1.0.tar.gz:PKG-INFO" in line


def test_an_egg_info_beside_the_project_says_it_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "loomdep"\nversion = "1.0"\n'
    )
    info = tmp_path / "loomdep.egg-info"
    info.mkdir()
    (info / "PKG-INFO").write_bytes(LATIN)
    package = _package(generate_project_sbom(tmp_path, offline=True))
    assert package["description"] == "caf\ufffd"
    (line,) = _codes(caplog)
    assert "PKG-INFO" in line


@pytest.mark.parametrize("raw", [HEAD, HEAD + b"\ncaf\xe9\n"], ids=["utf8", "body"])
def test_no_route_says_it_of_good_headers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    raw: bytes,
) -> None:
    """A dependency, a wheel, an sdist and an egg-info beside the project."""
    for folder, file in (
        ("site/loomdep-1.0.dist-info", "METADATA"),
        ("p/demo.egg-info", "PKG-INFO"),
    ):
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / file).write_bytes(raw)
    (tmp_path / "p" / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\ndependencies = ["loomdep"]\n'
    )
    monkeypatch.setattr(sys, "path", [str(tmp_path / "site"), *sys.path])
    member = "loomdep-1.0.dist-info/METADATA"
    wheel = make_wheel(tmp_path, name="loomdep", extra={member: raw})
    sdist = tmp_path / "loomdep-1.0.tar.gz"
    with tarfile.open(sdist, "w:gz") as tar:
        info = tarfile.TarInfo("loomdep-1.0/PKG-INFO")
        info.size = len(raw)
        tar.addfile(info, io.BytesIO(raw))
    generate_wheel_sbom(wheel, offline=True)
    for target in (tmp_path / "p", sdist):
        generate_project_sbom(target, offline=True)
    assert not _codes(caplog)


@pytest.mark.parametrize("listing", ["RECORD", "installed-files.txt", "SOURCES.txt"])
def test_a_list_of_files_that_does_not_decode_ends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listing: str
) -> None:
    """Its other files are still read: the licence file of a ``RECORD``. One
    byte used to end ``loom project`` and ``loom env`` with an uncoded error."""
    record = listing == "RECORD"
    info = (
        tmp_path / "site" / ("loomdep-1.0.dist-info" if record else "loomdep.egg-info")
    )
    info.mkdir(parents=True)
    (info / ("METADATA" if record else "PKG-INFO")).write_bytes(
        HEAD + b"License-File: LICENSE\n"
    )
    (info / "LICENSE").write_text("Copyright 2020 Ann\n", encoding="utf-8")
    lines = [b"caf\xe9.py,,", b"", f"{info.name}/LICENSE,,".encode()]
    (info / listing).write_bytes(b"\n".join(lines) + b"\n")
    monkeypatch.setattr(sys, "path", [str(tmp_path / "site"), *sys.path])
    files = [str(one) for one in installed_files(distribution("loomdep"))]
    assert files == (["caf\ufffd.py", f"{info.name}/LICENSE"] if record else [])
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\ndependencies = ["loomdep"]\n'
    )
    package = _package(generate_project_sbom(tmp_path, offline=True))
    copyright_text = package.get("software_copyrightText")
    assert copyright_text == ("Copyright 2020 Ann" if record else "NOASSERTION")


def test_a_list_of_files_that_cannot_be_opened_is_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``importlib.metadata`` raises what is neither missing nor refused, such
    as a loop of links."""

    def fails(_self: PathDistribution, _name: str) -> str:
        raise OSError(errno.ELOOP, "loop")

    monkeypatch.setattr(PathDistribution, "read_text", fails)
    assert not installed_files(PathDistribution(Path("x-1.dist-info")))
