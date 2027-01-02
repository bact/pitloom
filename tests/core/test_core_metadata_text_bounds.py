# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Core Metadata and a ``RECORD`` made to be slow or too long to read.

See also: ``test_core_metadata_text.py`` (what is read and said).
"""

from __future__ import annotations

import os
import sys
import time
import zipfile
from collections.abc import Callable
from importlib.metadata import PathDistribution, distribution
from pathlib import Path
from typing import IO, Any

import pytest

from pitloom.core import wheel_dist_info
from pitloom.core.core_metadata_text import (
    CoreMetadataText,
    decode_core_metadata,
    distribution_metadata_text,
    distribution_name,
    installed_files,
)

pytestmark = pytest.mark.platform

HEAD = b"Metadata-Version: 2.1\nName: loomdep\nVersion: 1.0\n"


@pytest.mark.parametrize(
    "raw",
    [HEAD + b"\xff" * 200_000, HEAD + b"Summary: s\n" + b" x\n" * 1_500_000],
    ids=["undecodable", "folded"],
)
def test_reading_takes_time_in_step_with_the_size(raw: bytes) -> None:
    """In the square of it, minutes."""
    start = time.monotonic()
    assert decode_core_metadata(raw).text
    assert time.monotonic() - start < 30


def _backport() -> type[PathDistribution]:
    """The class as the ``importlib_metadata`` backport has it."""

    def read_text(_self: object, _name: str) -> str:
        raise AssertionError("read whole")

    read_text.__module__ = "importlib_metadata"
    read_text.__qualname__ = "PathDistribution.read_text"
    return type("PathDistribution", (PathDistribution,), {"read_text": read_text})


@pytest.mark.parametrize(
    "kind", [PathDistribution, _backport()], ids=["python", "backport"]
)
@pytest.mark.parametrize("file", ["METADATA", "PKG-INFO", ""])
@pytest.mark.parametrize("end", [b"\n", b"\r\n", b"\r"], ids=["lf", "crlf", "cr"])
def test_the_headers_alone_of_an_installed_package_are_read(
    tmp_path: Path, file: str, end: bytes, kind: type[PathDistribution]
) -> None:
    """Not the description after them, even one that is not UTF-8."""
    folder = tmp_path / "loomdep-1.0.info"
    path = folder / file
    path.parent.mkdir(exist_ok=True)
    head = HEAD + b"License: a\n  b\n"
    path.write_bytes((head + b"\ncaf\xe9\n").replace(b"\n", end))
    dist = kind(folder)
    assert distribution_metadata_text(dist) == CoreMetadataText(head.decode())
    assert distribution_name(dist) == "loomdep"


class _Zipp:
    """A path in an archive as the backport has it, from ``zipp``."""

    def __init__(self, path: zipfile.Path) -> None:
        self._path = path

    def __truediv__(self, name: str) -> _Zipp:
        return _Zipp(self._path / name)

    def open(self, mode: str) -> IO[bytes]:
        """The member, as bytes."""
        assert mode == "rb"
        return self._path.open("rb")


_Zipp.__module__ = "zipp"


@pytest.mark.parametrize("wrap", [lambda path: path, _Zipp], ids=["python", "zipp"])
@pytest.mark.parametrize("over", [0, 1], ids=["in", "over"])
@pytest.mark.parametrize("file", ["METADATA", "PKG-INFO"])
def test_the_headers_alone_of_a_package_in_an_archive_are_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file: str,
    over: int,
    wrap: Callable[[zipfile.Path], Any],
) -> None:
    """Not its description, which is more than the cap here."""
    monkeypatch.setattr(wheel_dist_info, "MAX_METADATA_BYTES", len(HEAD) - over)
    with zipfile.ZipFile(tmp_path / "z.zip", "w") as archive:
        archive.writestr(f"d/{file}", HEAD + b"\ncaf\xe9\n" * 99)
    with zipfile.ZipFile(tmp_path / "z.zip") as archive:
        dist = PathDistribution(wrap(zipfile.Path(archive, "d/")))
        text = "" if over else HEAD.decode()
        assert distribution_metadata_text(dist) == CoreMetadataText(text)
        assert distribution_name(dist) == "loomdep"


def test_a_finder_s_own_text_is_taken(tmp_path: Path) -> None:
    class _Own(PathDistribution):
        def read_text(self, filename: str | os.PathLike[str]) -> str:
            return f"Name: own\n\n{filename}"

    (tmp_path / "METADATA").write_bytes(HEAD)
    assert distribution_name(_Own(tmp_path)) == "own"


@pytest.mark.parametrize("over", [0, 1])
def test_headers_over_the_cap_give_the_name_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, over: int
) -> None:
    raw = HEAD + b"Summary: s\n"
    (tmp_path / "METADATA").write_bytes(raw)
    monkeypatch.setattr(wheel_dist_info, "MAX_METADATA_BYTES", len(raw) - over)
    dist = PathDistribution(tmp_path)
    text = "" if over else raw.decode()
    assert distribution_metadata_text(dist) == CoreMetadataText(text)
    assert distribution_name(dist) == "loomdep"


OWN = "loomdep-1.0.dist-info/METADATA,,"
LICENCE = "loomdep-1.0.dist-info/licenses/LICENSE,,"


@pytest.mark.parametrize(
    ("record", "partial"),
    [
        (f"{'a' * 300},,\n{OWN}\n".encode(), False),
        # Each name is one a file can have; the path is not.
        (f"{'ab/' * 2_000}c,,\n{OWN}\n".encode(), False),
        (f"{'a' * 140_000},,\n{OWN}\n".encode(), False),
        (f"a.py,,\n\n{OWN}\n".encode(), False),
        (f"a,b.py,,\n{OWN}\n".encode(), False),
        (f"a.py,,abc\n{OWN}\n".encode(), False),
        (f"a.py,,{'9' * 5000}\n{OWN}\n".encode(), False),
        (f'{OWN}\n"open,,\n{OWN}\n'.encode() + b"f.py,,\n" * 25_000, True),
        (f'{OWN}\n"open,,\n'.encode() + b"f.py,,\n" * 25_000, False),
        (f"{OWN}\nloomdep-1.0.dist-info/A, B,,\n".encode(), True),
        (f"{OWN}\n".encode("utf-16-le"), True),
        (f"\ufeff{OWN}\n".encode("utf-16-le"), True),
        (f"caf\xe9.py,,\n{OWN}\n".encode("latin-1"), False),
        (f"{OWN}\ncaf\xe9.py,,abc\n".encode("latin-1"), False),
        (b"caf\xe9.py,,\n", True),
        (f"{OWN}\nloomdep-1.0.dist-info/caf\xe9,,\n".encode("latin-1"), True),
        (b"a.py,,\n", False),
        (f'{OWN}\n"{LICENCE}\n'.encode() + b"f.py,,\n" * 25_000, True),
        (f'{OWN}\n"open,,\n{LICENCE}\n'.encode(), True),
        (f'{OWN}\n"{LICENCE}\n'.encode(), True),
        (f'{OWN}\n"open,,\nf.py,,\n'.encode(), False),
        (f'{OWN}\n"a,b.py",,\n"{LICENCE[:-2]}",,\n'.encode(), False),
        (f"{OWN}\n{OWN[:-2]},old,sha256=a,3\n".encode(), True),
        (f'{OWN}\n{OWN}"3\n'.encode(), False),
        (f'{OWN}\n"open.py,,\n{LICENCE}\n",x.py",,\n'.encode(), True),
        (f'{OWN}\n"open.py,,\n{LICENCE}\nz.py,h"\n'.encode(), True),
        (f'{OWN}\n"{LICENCE}\na.py,h"\n'.encode(), True),
        (f'{OWN}\n"open.py,,\na.py,h"\n'.encode(), False),
    ],
    ids=(
        "name whole field blank comma size digits quote quote-other comma-own utf-16 "
        "utf-16-bom latin latin-size only-latin latin-own no-own quote-own "
        "quote-short quote-last quote-short-other quote-closed comma-there "
        "quote-size quote-later quote-later-end quote-own-later quote-other-later"
    ).split(),
)
def test_a_record_that_is_damaged_does_not_end_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, record: bytes, partial: bool
) -> None:
    """The files of its good rows are read; *partial* when one under the
    ``.dist-info`` may not be. Each used to end the run, or was silent."""
    info = tmp_path / "loomdep-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_bytes(HEAD)
    (info / "RECORD").write_bytes(record)
    monkeypatch.setattr(sys, "path", [str(tmp_path)])
    found, said = installed_files(distribution("loomdep"))
    assert said is partial
    listed = sorted({str(one) for one in found} - {"a.py"})
    assert listed == ([OWN[:-2]] if OWN.encode() in record else [])


@pytest.mark.skipif(os.name == "nt", reason="no such file name")
def test_a_name_of_two_lines_is_no_damage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    info = tmp_path / "loomdep-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_bytes(HEAD)
    (info / "a\nb").write_bytes(b"")
    (info / "RECORD").write_bytes(f'{OWN}\n"{info.name}/a\nb",,\n'.encode())
    monkeypatch.setattr(sys, "path", [str(tmp_path)])
    assert not installed_files(distribution("loomdep"))[1]
