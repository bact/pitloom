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

from tests._code_records import coded
from tests._installed_dependency import INFO, ROUTES, install, package_id
from tests._license_links import GONE, line, said
from tests._root_licence import MIT_TEXT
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
