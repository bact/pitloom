# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency whose ``RECORD`` or ``METADATA`` cannot be read as it is: a
damaged member of a ZIP archive on ``sys.path``, or a file that is not UTF-8
beside a licence link to nothing. Each ended the run.

See also: tests/core/test_core_metadata_text.py and
tests/assemble/test_licence_source_outcomes_links.py.
"""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from tests._code_records import coded
from tests._installed_dependency import (
    INFO,
    ROUTES,
    demo_project,
    install,
    package_id,
)
from tests._license_links import CAP, GONE, line, over_cap, said
from tests._root_licence import MIT_TEXT, graph_of_sbom
from tests._symlink import CAN_SYMLINK
from tests._zip_on_path import zip_on_path

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]


def _damaged(site: Path, archive: Path, member: str, compression: int) -> str:
    """*site* as a ZIP *archive*, the first byte of *member*'s data changed: a
    checksum that does not match, or data that cannot be decompressed."""
    with zipfile.ZipFile(archive, "w", compression) as packed:
        for path in sorted(p for p in site.rglob("*") if p.is_file()):
            packed.write(path, path.relative_to(site).as_posix())
        info = packed.getinfo(member)
    data = bytearray(archive.read_bytes())
    data[info.header_offset + 30 + len(info.filename)] ^= 0xFF
    archive.write_bytes(data)
    with zipfile.ZipFile(archive) as packed, pytest.raises(Exception):  # noqa: B017
        packed.read(member)
    return str(archive)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    "compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED], ids=["crc", "zlib"]
)
@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("RECORD", "text-malformed/record"),
        ("METADATA", "text-malformed/no-headers"),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_damaged_member_of_a_zip_archive_is_said_once(
    route: str,
    compression: int,
    name: str,
    code: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    site = install(tmp_path / "s", "", {})
    packed = _damaged(site, tmp_path / "z.zip", f"{INFO}/{name}", compression)
    with zip_on_path(monkeypatch, packed):
        graph = ROUTES[route](tmp_path)
    assert package_id(graph)
    assert [found for found, _ in coded(caplog)] == [code]


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
@pytest.mark.parametrize("route", ROUTES)
def test_a_licence_link_to_nothing_beside_metadata_that_is_not_utf8(
    route: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    site = install(tmp_path / "s", "", {"LICENSE": MIT_TEXT})
    metadata = site / INFO / "METADATA"
    metadata.write_bytes(metadata.read_bytes() + b"Summary: caf\xe9\n")
    (site / INFO / "LICENSE").unlink()
    os.symlink("gone", site / INFO / "LICENSE")
    monkeypatch.syspath_prepend(str(site))
    ROUTES[route](tmp_path)
    assert said(caplog) == [line(f"{INFO}/LICENSE", GONE)]
    codes = sorted(code or "" for code, _ in coded(caplog))
    assert codes == ["file-unreadable", "text-malformed/not-utf8"]


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return sorted(code or "" for code, _ in coded(caplog))


@pytest.mark.parametrize("cut", [0, 100], ids=["zlib", "seek"])
@pytest.mark.parametrize("name", ["RECORD", "METADATA"])
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_damaged_member_of_a_dependency_without_a_pin(
    name: str,
    cut: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Its version is asked of the installed metadata: none can be read."""
    site = install(tmp_path / "s", "", {})
    member = f"{INFO}/{name}"
    packed = _damaged(site, tmp_path / "z.zip", member, zipfile.ZIP_DEFLATED)
    Path(packed).write_bytes(Path(packed).read_bytes()[cut:])
    project = demo_project(tmp_path)
    manifest = project / "pyproject.toml"
    manifest.write_bytes(manifest.read_bytes().replace(b"loomdep==1.0", b"loomdep"))
    with zip_on_path(monkeypatch, packed):
        graph = graph_of_sbom(generate_project_sbom(project, offline=True))
    own = package_id(graph)
    (package,) = [e for e in graph if e.get("spdxId") == own]
    version = package.get("software_packageVersion")
    assert version == ("1.0" if name == "RECORD" and not cut else None)
    assert _codes(caplog)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("cut", [1, 40, 100])
def test_a_zip_archive_whose_start_is_cut_off(
    route: str,
    cut: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Its members are where no data is: a seek fails with an ``OSError``, or
    the checksum does not match."""
    site = install(tmp_path / "s", "", {})
    archive = Path(_damaged(site, tmp_path / "z.zip", f"{INFO}/RECORD", 0))
    archive.write_bytes(archive.read_bytes()[cut:])
    with zip_on_path(monkeypatch, str(archive)):
        assert package_id(ROUTES[route](tmp_path))
    assert set(_codes(caplog)) <= {"text-malformed/record", "text-malformed/no-headers"}
    assert len(_codes(caplog)) == len(set(_codes(caplog))) > 0


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("name", "code"),
    [("RECORD", "text-malformed/record"), ("METADATA", "text-malformed/no-headers")],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_file_that_is_a_link_to_itself_is_said_once(
    route: str,
    name: str,
    code: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    site = install(tmp_path / "s", "", {})
    (site / INFO / name).unlink()
    os.symlink(name, site / INFO / name)
    monkeypatch.syspath_prepend(str(site))
    assert package_id(ROUTES[route](tmp_path))
    assert _codes(caplog) == [code]


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
def test_links_past_the_cap_name_a_package_whose_name_is_not_utf8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    site = install(tmp_path / "s", "", {})
    metadata = site / INFO / "METADATA"
    metadata.write_bytes(b"Name: loomd\xe9p\nVersion: 1.0\n")
    for number in range(CAP + 1):
        os.symlink("gone", site / INFO / f"LICENSE-{number:02}")
    monkeypatch.syspath_prepend(str(site))
    ROUTES["library"](tmp_path)
    (told,) = over_cap(caplog)
    assert told.startswith("PACKAGE=loomdep ")
