# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.assemble.spdx3._deps_license_files: an installed
dependency's licence files, read when its Core Metadata names no licence.

See also: test_dependency_licences.py (what the SBOM says of them),
test_deps_enrichment_originator_license.py (the same files read
for copyright notices) and test_license_detection_corpus.py (the licence
texts used here).
"""

from __future__ import annotations

import functools
import logging
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from typing import Any

import pytest
from licenseid import LicenseDetector

from pitloom.assemble.spdx3 import _deps_license_files as files_mod
from pitloom.assemble.spdx3._deps_license_files import (
    dist_licences,
    dist_license_files,
)
from pitloom.assemble.spdx3.deps_originator import dependency_licence_origin
from pitloom.assemble.spdx3.provenance import INSTALLED_DEPENDENCY_SOURCE
from pitloom.core import claim as cm
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract import _license_text_match
from pitloom.extract._core_metadata_license import (
    core_metadata_licences,
    core_metadata_license_with_source,
)
from pitloom.extract._dependency_licences import (
    DependencyLicence,
    read_dependency_licences,
)
from pitloom.logging_config import CODE_ATTR
from tests.fixtures.real_world import requests_license_bytes

from .conftest import _FakeDistribution, _FakeMetadata, _FakePackagePath

# Installed-file paths, licence-file reads and the database's home directory
# are the operating system's.
pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).resolve().parent.parent / "fixtures" / "license-texts"
_MIT = (_TEXTS / "attrs-26.1.0-LICENSE").read_text(encoding="utf-8")
_LGPL3 = (_TEXTS / "fickling-0.1.13-LICENSE").read_text(encoding="utf-8")
_SEVERAL = (_TEXTS / "numpy-2.5.5-LICENSE").read_text(encoding="utf-8")
_APACHE = requests_license_bytes().decode("utf-8")
_APACHE_NOTICE = (
    (_TEXTS / "python-dateutil-4.0.0-LICENSE")
    .read_text(encoding="utf-8")
    .split("\n\nThe above", 1)[0]
)  # the Apache 2.0 notice behind its copyright
_DI = "dep-1.0.dist-info"
_APACHE_CLASSIFIER = "License :: OSI Approved :: Apache Software License"
_MIT_CLASSIFIER = "License :: OSI Approved :: MIT License"
_BSD_CLASSIFIER = "License :: OSI Approved :: BSD License"
_LGPL3_PLUS = (
    "License :: OSI Approved :: GNU Lesser General Public License v3 or later (LGPLv3+)"
)


def _dist(root: Path, files: dict[str, str]) -> _FakeDistribution:
    return _FakeDistribution(
        root, [_FakePackagePath(root, path, text) for path, text in files.items()]
    )


@pytest.mark.parametrize(
    ("files", "license_files", "expected"),
    [
        # PEP 639: under licenses/, by its exact path, nested too.
        (
            [f"{_DI}/licenses/LICENSE", f"{_DI}/licenses/sub/COPYING"],
            ["sub/COPYING", "LICENSE"],
            [f"{_DI}/licenses/sub/COPYING", f"{_DI}/licenses/LICENSE"],
        ),
        # Older back-ends: at the dist-info root.
        ([f"{_DI}/LICENSE.txt"], ["LICENSE.txt"], [f"{_DI}/LICENSE.txt"]),
        # A same-named file elsewhere is not the listed one.
        (
            ["dep/vendor/LICENSE", f"{_DI}/licenses/x/LICENSE"],
            ["LICENSE"],
            [],
        ),
        # Listed twice, or missing: once, or not at all.
        (
            [f"{_DI}/licenses/LICENSE"],
            ["LICENSE", "LICENSE", "NOPE"],
            [f"{_DI}/licenses/LICENSE"],
        ),
        # No header: the dist-info root's licence files, by name.
        (
            [f"{_DI}/METADATA", f"{_DI}/COPYING", f"{_DI}/LICENSE", f"{_DI}/x/LICENSE"],
            [],
            [f"{_DI}/LICENSE", f"{_DI}/COPYING"],
        ),
        (["dep/__init__.py"], [], []),
        # Listed and at both places: under licenses/ first.
        (
            [f"{_DI}/LICENSE", f"{_DI}/licenses/LICENSE"],
            ["LICENSE"],
            [f"{_DI}/licenses/LICENSE"],
        ),
        # Two .dist-info trees in RECORD: the first by name.
        (
            ["z-1.dist-info/LICENSE", "a-1.dist-info/LICENSE"],
            [],
            ["a-1.dist-info/LICENSE"],
        ),
    ],
    ids=[
        "pep639",
        "root",
        "not-basename",
        "once",
        "unlisted",
        "no-dist-info",
        "licenses-first",
        "two-dist-info",
    ],
)
def test_dist_license_files(
    tmp_path: Path, files: list[str], license_files: list[str], expected: list[str]
) -> None:
    dist = _dist(tmp_path, dict.fromkeys(files, "x"))
    assert [str(p) for p in dist_license_files(dist, license_files)] == expected


def test_no_record_lists_no_file(tmp_path: Path) -> None:
    """A distribution without ``RECORD`` (``files`` is ``None``) lists
    none."""
    assert not dist_license_files(_FakeDistribution(tmp_path, None), ["LICENSE"])


class _NulPackagePath:
    """A ``RECORD`` entry holding a NUL: no file can have its name."""

    def __init__(self, root: Path, path: str):
        self._path, self._root = path, root

    def __str__(self) -> str:
        return self._path

    def locate(self) -> Path:
        return self._root / self._path


def test_a_nul_in_license_file_names_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ``License-File`` value holding a NUL names no file, even when a
    ``RECORD`` entry spells it: not read (``os.stat`` would raise
    ``ValueError``)."""
    value = "LIC\x00ENSE"
    entry = _NulPackagePath(tmp_path, f"{_DI}/licenses/{value}")
    dist = _FakeDistribution(tmp_path, [entry])  # type: ignore[list-item]
    assert not dist_license_files(dist, [value])
    _patch_dist(monkeypatch, dist)
    meta = _FakeMetadata({}, license_files=[value])
    assert not dist_licences("dep", meta, None, "s").files


def _patch_dist(monkeypatch: pytest.MonkeyPatch, dist: Any) -> list[str]:
    asked: list[str] = []

    def fake(name: str) -> Any:
        asked.append(name)
        return dist

    monkeypatch.setattr(files_mod, "get_pkg_distribution", fake)
    return asked


_LICENSE = f"{_DI}/licenses/LICENSE"


@pytest.mark.parametrize(
    ("stated", "classifiers", "read"),
    [
        # A classifier's own name, no version: the file says which.
        ("Apache Software License", [_APACHE_CLASSIFIER], True),
        (None, [], True),
        ("", [], True),
        ("  ", [], True),
        ("UNKNOWN", [], True),
        ("NOASSERTION", [], True),
        (_LGPL3, [_LGPL3_PLUS], True),
        # Several licences (python-dateutil): the files are statements too.
        ("Dual License", [_BSD_CLASSIFIER, _APACHE_CLASSIFIER], True),
        (None, [_MIT_CLASSIFIER, _BSD_CLASSIFIER], True),
        # Each names an SPDX licence: nothing is left for a file to tell.
        (None, [_MIT_CLASSIFIER, _LGPL3_PLUS], False),
        ("Dual License", [_MIT_CLASSIFIER, _LGPL3_PLUS], False),
        # A field that names part of the list, and a family beside it.
        ("MIT", [_MIT_CLASSIFIER, _BSD_CLASSIFIER], True),
        ("MIT", [_MIT_CLASSIFIER, _LGPL3_PLUS], False),
        ("MIT OR Apache-2.0", [_MIT_CLASSIFIER, _APACHE_CLASSIFIER], False),
        ("MIT", [_BSD_CLASSIFIER], False),
    ],
    ids=["name", "absent", "empty", "blank", "unknown", "noassertion", "body", "dual"]
    + ["one-a-family", "each-named", "dual-each-named"]
    + ["part-and-family", "part-each-named", "whole-list", "one-classifier"],
)
def test_the_files_are_read_when_the_metadata_names_no_licence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stated: str | None,
    classifiers: list[str],
    read: bool,
) -> None:
    """Each file listed is a statement of its own, in order; not one that is
    empty."""
    files = {_LICENSE: _MIT, f"{_DI}/licenses/NONE": "", f"{_DI}/licenses/B": _SEVERAL}
    _patch_dist(monkeypatch, _dist(tmp_path, files))
    listed = [path.rsplit("/", 1)[1] for path in files]
    meta = _FakeMetadata({}, license_files=listed, classifiers=classifiers)
    found = dist_licences("dep", meta, stated, "s").files
    assert found == (
        tuple(
            StatedLicence(
                files[path],
                cm.SourceRef(label=path, kind=cm.KIND_PACKAGE_FILE),
                is_file=True,
                package="dep",
                record="s",
            )
            for path in (_LICENSE, f"{_DI}/licenses/B")
        )
        if read
        else ()
    )


@pytest.mark.parametrize(
    ("header", "number"),
    [("MIT", 0), ("UNKNOWN", 1), ("UNKNOWN ", 1), (" ", 1), ("Dual", 1), (None, 1)],
    ids=repr,
)
def test_an_expression_header_needs_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, header: str | None, number: int
) -> None:
    """The expression replaces the classifiers, a family among them; what is
    no expression in its place replaces nothing."""
    _patch_dist(monkeypatch, _dist(tmp_path, {_LICENSE: _MIT}))
    meta = _FakeMetadata(
        {} if header is None else {"License-Expression": header},
        license_files=["LICENSE"],
        classifiers=[_MIT_CLASSIFIER, _BSD_CLASSIFIER],
    )
    assert len(dist_licences("dep", meta, "MIT", "s").files) == number


@pytest.mark.parametrize("stated", ["MIT", "Apache-2.0 OR MIT", "NONE"])
def test_a_named_licence_reads_no_file(
    monkeypatch: pytest.MonkeyPatch, stated: str
) -> None:
    """Metadata that names a licence, or states none, is the answer."""
    asked = _patch_dist(monkeypatch, None)
    assert not dist_licences("dep", _FakeMetadata({}), stated, "s").files
    assert not asked


def test_a_missing_distribution_gives_none(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(name: str) -> Any:
        raise PackageNotFoundError(name)

    monkeypatch.setattr(files_mod, "get_pkg_distribution", missing)
    assert not dist_licences("dep", _FakeMetadata({}), None, "s").files


@pytest.mark.parametrize(
    ("classifiers", "level"),
    [([_APACHE_CLASSIFIER], logging.INFO), ([], logging.WARNING)],
    ids=["stated", "nothing"],
)
def test_a_missing_database_is_said_as_for_a_project(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    classifiers: list[str],
    level: int,
) -> None:
    """With no database the file gives no licence, said as for a project
    (``license-db-missing``): ``INFO:`` beside a stated licence, so only the
    file's reading is lost; else ``WARNING:``."""
    _patch_dist(monkeypatch, _dist(tmp_path, {f"{_DI}/LICENSE": _MIT}))
    real = functools.partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    monkeypatch.setattr(_license_text_match, "LicenseDetector", real)
    meta = _FakeMetadata({}, classifiers=classifiers)
    origin = dependency_licence_origin(INSTALLED_DEPENDENCY_SOURCE, "dep")
    record = DependencyLicence(
        *core_metadata_license_with_source(meta, origin),
        core_metadata_licences(meta, origin),
    )
    files = dist_licences("dep", meta, record.value, INSTALLED_DEPENDENCY_SOURCE).files
    assert files
    with caplog.at_level(logging.INFO):
        found = read_dependency_licences("dep", record, files)
    assert [licence.value for licence in found.declared] == [
        c.rsplit(" :: ", 1)[1] for c in classifiers
    ]
    assert [(r.levelno, getattr(r, CODE_ATTR, None)) for r in caplog.records] == [
        (level, "license-db-missing")
    ]


@pytest.mark.parametrize(
    ("stated", "level"),
    [
        ("MIT", logging.INFO),
        ("NONE", logging.INFO),
        ("UNKNOWN", logging.WARNING),
        (None, logging.WARNING),
    ],
    ids=repr,
)
def test_a_missing_database_beside_a_stated_licence_whose_files_are_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    stated: str | None,
    level: int,
) -> None:
    """The files are read beside what the metadata states: ``LICENSE`` leads to
    a folder, so its files are read to see what they name."""
    names = {"LICENSE": "See the LICENSES folder.", "LICENSES/MIT.txt": _MIT}
    files = {f"{_DI}/licenses/{name}": text for name, text in names.items()}
    _patch_dist(monkeypatch, _dist(tmp_path, files))
    real = functools.partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    monkeypatch.setattr(_license_text_match, "LicenseDetector", real)
    meta = _FakeMetadata({}, license_files=list(names))
    with caplog.at_level(logging.INFO):
        assert dist_licences("dep", meta, stated, "s", beside_stated=True).files
    assert {getattr(r, CODE_ATTR, None) for r in caplog.records} == {
        "license-db-missing"
    }
    assert max(r.levelno for r in caplog.records) == level
