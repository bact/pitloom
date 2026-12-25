# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core Metadata that is not UTF-8, on each route that reads one."""

from __future__ import annotations

import email
import io
import json
import sys
import tarfile
from importlib.metadata import PathDistribution, distribution
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.core_metadata_text import (
    CoreMetadataText,
    decode_core_metadata,
    distribution_metadata_text,
    installed_files,
)
from tests._wheel_fixtures import make_wheel

pytestmark = pytest.mark.platform

#: What Python says when a package's metadata has no ``Version``.
NO_VERSION = "ignore:Implicit None on return values:DeprecationWarning"
CODE = "text-malformed/not-utf8"
NO_HEADERS = "text-malformed/no-headers"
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
        (b"\xff\xfe\x00", False),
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
    read = decode_core_metadata(raw)
    assert read.replaced is touched
    assert not read.unstated
    assert read.text == raw.decode("utf-8", "replace")


def test_a_header_ends_where_the_email_parser_ends_it() -> None:
    """A line of white space continues a folded header, and a form feed or
    U+2028 ends no line."""
    folded = b"License: MIT\n        \n        text\n"
    read = decode_core_metadata(HEAD + folded + b"Author: Jos\xe9\n")
    assert read.replaced
    raw = (
        HEAD.replace(b"1.0", b"1.\xe9")
        + "Summary: a\u2028Name: x".encode()
        + b"\xe9\x0c\nAuthor: B\n"
    )
    read = decode_core_metadata(folded + raw)
    headers = email.message_from_string(read.text)
    assert read.unstated == ("version",)
    assert headers.get_all("Name") == ["loomdep"]
    assert "Version" not in headers
    assert (headers["Author"], headers["License"]) == (
        "B",
        "MIT\n        \n        text",
    )


@pytest.mark.parametrize("end", [b"\n", b"\r\n", b"\r"], ids=["lf", "crlf", "cr"])
@pytest.mark.parametrize("fold", [b" ", b"\t"], ids=["space", "tab"])
def test_a_folded_version_goes_with_its_line(end: bytes, fold: bytes) -> None:
    folded = fold + b"1.\xe9"
    raw = end.join([b"Name: a", b"Version:", folded, b"Author: B", b"", b"x"])
    read = decode_core_metadata(raw)
    assert read.unstated == ("version",)
    assert read.text == end.join([b"Name: a", b"Author: B", b"", b"x"]).decode()


@pytest.mark.parametrize(
    ("raw", "replaced", "unstated"),
    [
        (HEAD + b"Description: a\nChanges\nVersion: 0.9 by Jos\xe9\n", False, ()),
        (HEAD + b"Description: a\nJos\xe9 wrote it: all\n", False, ()),
        (HEAD + b"Auth\xe9r: x\n", True, ()),
        (HEAD + b"Version: 2.\xe9\n", True, ()),
        (b"Name: a\nVersion: 1.\xe9\nVersion: 2\n", True, ("version",)),
        (b"Name: a\rVersion: 1.\xe9\n\nVersion: 2.\xe9\n", True, ("version",)),
        (b"Version: 1.\xe9\nName: \xe9\n", True, ("name", "version")),
        (b"  \xe9\n" + HEAD, False, ()),
        (HEAD.replace(b"1.0", b"1.\xef\xbf\xbd"), False, ("version",)),
        (HEAD + "Summary: \ufffd\n".encode(), False, ()),
    ],
    ids=(
        "after-headers prose lost second first bare-cr both indented-first before own"
    ).split(),
)
def test_only_what_the_email_parser_reads_is_judged(
    raw: bytes, replaced: bool, unstated: tuple[str, ...]
) -> None:
    """Its headers end at a line that is none, and the first of a name is
    the one that states it."""
    read = decode_core_metadata(raw)
    assert (read.replaced, read.unstated) == (replaced, unstated)
    headers = email.message_from_string(read.text)
    for part in ("name", "version"):
        assert (headers.get(part) is None) is (part in unstated)
        assert "\ufffd" not in (headers.get(part) or "")


@pytest.mark.parametrize(
    ("raw", "none"),
    [
        (b"", False),
        (HEAD, False),
        (b"\xef\xbb\xbf" + HEAD, False),
        (b"\xef\xbb\xbf" + LATIN, False),
        (b"Name: \xe9\n", False),
        (b"no header\n", True),
        (b"no header\nVersion: 1.\xe9\n", True),
        (b"\n" + HEAD, True),
        (HEAD.decode().encode("utf-16"), True),
    ],
    ids=(
        "empty good bom bom-latin only-name text text-version blank-first utf16"
    ).split(),
)
def test_text_without_a_header_is_told_from_no_text(raw: bytes, none: bool) -> None:
    read = decode_core_metadata(raw)
    assert read.no_headers is none
    assert not read.text.startswith("\ufeff")


@pytest.mark.parametrize(
    ("files", "text"),
    [
        ({"METADATA": b"Name: a\n", "PKG-INFO": b"Name: b\n"}, "Name: a\n"),
        ({"METADATA": b"", "PKG-INFO": b"Name: b\n"}, "Name: b\n"),
        ({}, ""),
    ],
    ids=["metadata", "pkg-info", "none"],
)
def test_the_first_file_with_text_is_the_metadata(
    tmp_path: Path, files: dict[str, bytes], text: str
) -> None:
    folder = tmp_path / "a-1.0.dist-info"
    folder.mkdir()
    for name, content in files.items():
        (folder / name).write_bytes(content)
    read = distribution_metadata_text(PathDistribution(folder))
    assert read == CoreMetadataText(text)


def _codes(caplog: pytest.LogCaptureFixture, code: str = CODE) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == code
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
    read = decode_core_metadata(b"A: \xe9\n" + header + b"\nVersion: \xe9\n")
    assert read.replaced
    assert read.unstated == (header.partition(b":")[0].decode().lower(),)
    assert read.text == "A: \ufffd\n\nVersion: \ufffd\n"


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


def _three_routes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raw: bytes
) -> list[dict[str, Any]]:
    """The package *raw* describes: a wheel, an sdist and a dependency."""
    info = tmp_path / "site" / "loomdep-1.0.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_bytes(raw)
    monkeypatch.setattr(sys, "path", [str(info.parent), *sys.path])
    project = tmp_path / "p"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\ndependencies = ["loomdep"]\n'
    )
    member = "loomdep-1.0.dist-info/METADATA"
    wheel = make_wheel(tmp_path, name="loomdep", extra={member: raw})
    sdist = tmp_path / "loomdep-1.0.tar.gz"
    with tarfile.open(sdist, "w:gz") as tar:
        entry = tarfile.TarInfo("loomdep-1.0/PKG-INFO")
        entry.size = len(raw)
        tar.addfile(entry, io.BytesIO(raw))
    sboms = [
        generate_wheel_sbom(wheel, offline=True),
        generate_project_sbom(sdist, offline=True),
        generate_project_sbom(project, offline=True),
    ]
    return [
        next(
            e
            for e in json.loads(sbom)["@graph"]
            if e["type"] == "software_Package" and e["name"] != "demo"
        )
        for sbom in sboms
    ]


def test_a_version_after_a_folded_licence_is_judged_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The fold holds a line of white space, as meson-python writes it."""
    raw = b"Name: loomdep\nLicense: MIT\n        \n        text\nVersion: 1.\xe9\n"
    for package in _three_routes(tmp_path, monkeypatch, raw):
        assert "software_packageVersion" not in package
        assert "\ufffd" not in package.get("software_packageUrl", "")
    assert len(_codes(caplog)) == 3


@pytest.mark.filterwarnings(NO_VERSION)
def test_a_byte_order_mark_costs_nothing_on_any_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    raw = b"\xef\xbb\xbf" + HEAD + b"Summary: s\n"
    packages = _three_routes(tmp_path, monkeypatch, raw)
    for package in packages:
        assert package["software_packageUrl"] == "pkg:pypi/loomdep@1.0"
        assert package["description"] == "s"
    assert "loomdep-1.0.tar.gz" in packages[1]["comment"]
    assert not _codes(caplog) + _codes(caplog, NO_HEADERS)


@pytest.mark.filterwarnings(NO_VERSION)
@pytest.mark.parametrize("raw", [b"garbage\n", b"\n" + HEAD, b"\xff\xfeN\x00"])
def test_metadata_without_a_header_is_said_on_every_route(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    raw: bytes,
) -> None:
    _three_routes(tmp_path, monkeypatch, raw)
    lines = _codes(caplog, NO_HEADERS)
    assert [line.partition("=")[0] for line in lines] == ["FILE", "FILE", "PACKAGE"]
    assert not _codes(caplog)


def test_a_name_that_is_not_stated_is_said_on_every_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    raw = b"Name: loomd\xe9p\nVersion: 1.\xe9\n"
    wheel, sdist, _ = _three_routes(tmp_path, monkeypatch, raw)
    assert (wheel["name"], sdist["name"]) == ("unknown", "unknown")
    assert "software_packageUrl" not in wheel | sdist
    assert "\ufffd" not in wheel["comment"] + sdist["comment"]
    lines = _codes(caplog)
    assert len(lines) == 3
    assert all("name and version taken as not stated" in line for line in lines)


@pytest.mark.parametrize(
    ("raw", "unstated"),
    [
        (HEAD.replace(b"1.0", b"1.\xef\xbf\xbd"), "version"),
        (HEAD.replace(b"dep", b"d\xef\xbf\xbdp"), "name"),
    ],
    ids=["version", "name"],
)
def test_what_an_earlier_tool_replaced_is_not_stated_either(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    raw: bytes,
    unstated: str,
) -> None:
    for package in _three_routes(tmp_path, monkeypatch, raw):
        assert "\ufffd" not in json.dumps(package, ensure_ascii=False)
    lines = _codes(caplog)
    assert len(lines) == 3
    assert all(f"{unstated} holds U+FFFD; taken as" in line for line in lines)


def test_a_version_python_raises_for_is_read_here(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Python announces a ``KeyError`` where it gives ``None`` now."""
    get_version = "pitloom.assemble.spdx3.deps_installed.get_package_version"
    monkeypatch.setattr(get_version, Mock(side_effect=KeyError("Version")))
    *_, package = _three_routes(tmp_path, monkeypatch, HEAD)
    assert package["software_packageVersion"] == "1.0"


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
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    listing: str,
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
    # As text, one is longer than a file name may be, one than csv reads.
    lines = [
        b"caf\xe9.py,,",
        b"\xe9" * 100 + b",,",
        b"\xe9" * 140_000 + b",,",
        b"",
        f"{info.name}/LICENSE,,".encode(),
    ]
    (info / listing).write_bytes(b"\n".join(lines) + b"\n")
    monkeypatch.setattr(sys, "path", [str(tmp_path / "site"), *sys.path])
    found, lost = installed_files(distribution("loomdep"))
    assert [str(one) for one in found] == ([f"{info.name}/LICENSE"] if record else [])
    long = ["\ufffd" * 100, "\ufffd" * 140_000]
    assert lost == (["caf\ufffd.py", *long] if record else [])
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\ndependencies = ["loomdep"]\n'
    )
    package = _package(generate_project_sbom(tmp_path, offline=True))
    copyright_text = package.get("software_copyrightText")
    assert copyright_text == ("Copyright 2020 Ann" if record else "NOASSERTION")
    assert not _codes(caplog)


@pytest.mark.parametrize("header", [b"", b"License-File: LICENS\xc3\x89\n"])
def test_a_licence_file_the_record_does_not_name_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    header: bytes,
) -> None:
    """Found by name or by its header, whichever reads the ``RECORD``."""
    info = tmp_path / "site" / "loomdep-1.0.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_bytes(HEAD + header)
    (info / "RECORD").write_bytes(b"loomdep-1.0.dist-info/LICENS\xc9,,\n")
    monkeypatch.setattr(sys, "path", [str(info.parent), *sys.path])
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\ndependencies = ["loomdep"]\n'
    )
    for _ in range(2):  # said of each SBOM
        caplog.clear()
        generate_project_sbom(tmp_path, offline=True)
        (line,) = _codes(caplog)
        assert "PACKAGE=loomdep: installed RECORD" in line
