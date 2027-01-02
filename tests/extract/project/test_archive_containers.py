# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An archive's name in its SBOM, the ``Container`` of its claims: the
canonical name its own metadata gives (PEP 427 for a wheel, PEP 625 for
an sdist), else the kind word, never the file name as given; a renamed
archive gives the same SBOM, byte for byte, with one ``INFO:`` line.

See also: tests/core/test_wheel_canonical_name.py (the wheel's name),
tests/extract/scanner/test_scanner_source_outcome.py (a model's source
outcome).
"""

from __future__ import annotations

import io
import logging
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.wheel_canonical_name import (
    SDIST_KIND,
    canonical_sdist_name,
    same_sdist_name,
)
from pitloom.extract._sdist_container import sdist_container
from pitloom.extract._wheel_container import (
    WheelContainer,
    say_name,
    wheel_container,
)

pytestmark = pytest.mark.platform

_FULL = ProvenanceConfig(format="both", detail="full")
# A fixed creation time: the clock may not stamp the two SBOMs compared.
_PINNED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")


@pytest.mark.parametrize(
    ("name", "version", "expected"),
    [
        ("My.Pkg", "1.0.0", "my_pkg-1.0.0.tar.gz"),
        ("pkg", "01.2", "pkg-1.2.tar.gz"),
        (None, "1.0", None),
        ("pkg", None, None),
        ("bad name", "1.0", None),
        ("pkg", "not a version", None),
        ("pkg", "1.0+\u017f", None),
    ],
    ids=[
        "normalised",
        "version-normalised",
        "no-name",
        "no-version",
        "bad-name",
        "bad-version",
        "version-not-ascii",
    ],
)
def test_canonical_sdist_name(
    name: str | None, version: str | None, expected: str | None
) -> None:
    assert canonical_sdist_name(name, version) == expected


_PKG_INFO = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"


@pytest.mark.parametrize(
    ("raw", "pyproject", "expected"),
    [
        (_PKG_INFO, None, "demo-1.0.tar.gz"),
        (
            b"Metadata-Version: 2.1\nName: demo\n",
            {"project": {"version": "2.0"}},
            "demo-2.0.tar.gz",
        ),
        (None, {"project": {"name": "demo", "version": "3.0"}}, "demo-3.0.tar.gz"),
        (None, {"project": {"name": "demo", "version": 3}}, SDIST_KIND),
        (None, {"project": "x"}, SDIST_KIND),
        (None, None, SDIST_KIND),
        (b"Metadata-Version: 2.1\nName: UNKNOWN\nVersion: 1.0\n", None, SDIST_KIND),
        (
            b"Metadata-Version: 2.1\nName: demo\nVersion: UNKNOWN\n",
            {"project": {"version": "2.0"}},
            "demo-2.0.tar.gz",
        ),
    ],
    ids=[
        "pkg-info",
        "manifest-fills-version",
        "manifest-only",
        "version-not-text",
        "project-not-table",
        "nothing",
        "placeholder-name",
        "placeholder-version",
    ],
)
def test_sdist_container(raw: object, pyproject: Any, expected: str) -> None:
    assert sdist_container(raw, pyproject, expected) == expected


def test_a_renamed_sdist_is_said_once(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        for _ in range(2):
            assert sdist_container(_PKG_INFO, None, "x.tar.gz") == "demo-1.0.tar.gz"
    lines = [r.getMessage() for r in caplog.records if r.levelno == logging.INFO]
    assert lines == [
        "ARCHIVE='x.tar.gz': not the file name its metadata gives; the SBOM "
        "names the sdist demo-1.0.tar.gz"
    ]


def _wheel(path: Path, tag: str = "py3-none-any") -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for name, text in {
            "demo/__init__.py": "",
            "demo-1.0.dist-info/METADATA": "Metadata-Version: 2.1\nName: demo\n"
            "Version: 1.0\nAuthor: Ann\nSummary: d\n",
            "demo-1.0.dist-info/WHEEL": f"Wheel-Version: 1.0\nTag: {tag}\n",
            "demo-1.0.dist-info/LICENSE": "Copyright (c) 2026 Ann\n",
        }.items():
            zf.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), text)
    return path


@pytest.mark.parametrize(
    ("tag", "expected"),
    [("py3-none-any", "demo-1.0-py3-none-any.whl"), ("bad tag", "wheel")],
    ids=["canonical", "kind-word"],
)
def test_wheel_container(tmp_path: Path, tag: str, expected: str) -> None:
    path = _wheel(tmp_path / expected, tag)
    with zipfile.ZipFile(path) as zf:
        members = [(i.filename, i) for i in zf.infolist()]
        assert wheel_container(zf, members, path.name).name == expected


def test_a_renamed_wheel_gives_the_same_sbom(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    first = generate_wheel_sbom(
        _wheel(tmp_path / "demo-1.0-py3-none-any.whl"),
        offline=True,
        provenance=_FULL,
        creation_metadata=_PINNED,
    )
    with caplog.at_level(logging.INFO):
        renamed = generate_wheel_sbom(
            _wheel(tmp_path / "renamed.whl"),
            offline=True,
            provenance=_FULL,
            creation_metadata=_PINNED,
        )
    assert renamed == first
    assert "Container: demo-1.0-py3-none-any.whl" in first
    assert "renamed.whl" not in renamed
    assert "names the wheel demo-1.0-py3-none-any.whl" in caplog.text


def _sdist(path: Path) -> Path:
    files = {
        "PKG-INFO": "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nSummary: d\n",
        "LICENSE": "Copyright (c) 2026 Ann\n",
    }
    with tarfile.open(path, "w:gz") as archive:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"demo-1.0/{name}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return path


def test_a_renamed_sdist_gives_the_same_sbom(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sdist = _sdist(tmp_path / "demo-1.0.tar.gz")
    first = generate_project_sbom(
        sdist,
        offline=True,
        provenance=_FULL,
        creation_metadata=_PINNED,
    )
    with caplog.at_level(logging.INFO):
        renamed = generate_project_sbom(
            sdist.rename(tmp_path / "other.tar.gz"),
            offline=True,
            provenance=_FULL,
            creation_metadata=_PINNED,
        )
    assert renamed == first
    assert "Container: demo-1.0.tar.gz" in first
    assert "other.tar.gz" not in renamed
    assert "names the sdist demo-1.0.tar.gz" in caplog.text


@pytest.mark.parametrize(
    ("given", "same"),
    [
        ("demo-1.0.tar.gz", True),
        ("Demo-1.0.tar.gz", True),
        ("demo-01.0.zip", True),
        ("demo-1.0.tgz", True),
        ("demo-1.0.tar.xz", True),
        ("demo-1.0.TGZ", True),
        ("demo-1.0.Tar.Gz", True),
        ("demo-1.0.ZIP", True),
        ("other-1.0.tar.gz", False),
        ("demo-2.0.tar.gz", False),
        ("demo.tar.gz", False),
        ("demo-x.tar.gz", False),
        ("demo-1.0.whl", False),
        ("d\u0435mo-1.0.tar.gz", False),
    ],
    ids=[
        "equal",
        "case",
        "zip-version",
        "tgz",
        "tar-xz",
        "TGZ",
        "Tar.Gz",
        "ZIP",
        "name",
        "version",
        "no-version",
        "bad-version",
        "no-suffix",
        "not-ascii",
    ],
)
def test_same_sdist_name(given: str, same: bool) -> None:
    assert same_sdist_name(given, "demo-1.0.tar.gz") is same


def _info(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == logging.INFO]


def test_an_sdist_name_spelt_otherwise_is_not_said(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        for given in ("Demo-1.0.zip", "demo-1.0.TGZ", "demo-01.0.tar.gz"):
            suffix = given.lower().partition(".0")[2]
            assert sdist_container(_PKG_INFO, None, given) == f"demo-1.0{suffix}"
    assert not _info(caplog)


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]


def test_an_sdist_name_over_the_cap_is_the_kind_word_said_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Over the cap, and over the 500 characters a line names in full.
    version = "1" + ".0" * 160
    raw = f"Metadata-Version: 2.1\nName: {'a' * 200}\nVersion: {version}\n".encode()
    with caplog.at_level(logging.INFO):
        for _ in range(2):
            assert sdist_container(raw, None, "x.tar.gz") == SDIST_KIND
    (line,) = _warnings(caplog)
    assert line.startswith("SDIST=aaa")
    assert "255-character sdist-name cap; the SBOM names it sdist" in line
    assert version not in line  # the name is cut
    assert not _info(caplog)


def test_a_wheel_name_over_the_cap_is_the_kind_word_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "long.whl"
    name = "a" * 150
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(f"{name}-1.0.dist-info/METADATA", f"Name: {name}\nVersion: 1.0\n")
        zf.writestr(f"{name}-1.0.dist-info/WHEEL", f"Tag: py3-none-{'x' * 100}\n")
    with zipfile.ZipFile(path) as zf:
        members = [(i.filename, i) for i in zf.infolist()]
        container = wheel_container(zf, members, path.name)
    assert container.name == "wheel"
    assert container.over_cap is not None
    with caplog.at_level(logging.INFO):
        say_name(path.name, container, "the SBOM names it")
        say_name(path.name, container, "the source outcome names it")
    (line,) = _warnings(caplog)
    assert "255-character wheel-name cap; the SBOM names it wheel" in line
    assert not _info(caplog)


def test_a_renamed_wheel_is_said_once_by_both_readers(
    caplog: pytest.LogCaptureFixture,
) -> None:
    container = WheelContainer("demo-1.0-py3-none-any.whl")
    with caplog.at_level(logging.INFO):
        say_name("x.whl", container, "the SBOM names it")
        say_name("x.whl", container, "the source outcome names it")
    assert _info(caplog) == [
        "ARCHIVE='x.whl': not the file name its metadata gives; the SBOM names "
        "the wheel demo-1.0-py3-none-any.whl"
    ]


@pytest.mark.parametrize(
    ("given", "container"),
    [
        (
            "demo-1.0-py3.py2-none-any.whl",
            WheelContainer("demo-1.0-py2.py3-none-any.whl"),
        ),
        ("x.whl", WheelContainer("wheel")),
        (
            "other-1.0-py3-none-any.whl",
            WheelContainer("demo-1.0-py3-none-any.whl", other_dist_info=True),
        ),
    ],
    ids=["tag-order", "kind-word", "said-as-dist-info-conflict"],
)
def test_a_wheel_name_that_is_the_same_is_not_said(
    given: str, container: WheelContainer, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        say_name(given, container, "the SBOM names it")
    assert not _info(caplog)
