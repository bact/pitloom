# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A package installed more than once in the environment ``loom env`` describes:
one line for each copy that ``pipdeptree`` does not list.

See also: tests/extract/test_env_left_out.py (a package it lists nowhere).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_env_sbom
from pitloom.core.installed_packages import installed_packages_on
from pitloom.extract.env_left_out import (
    packages_left_out,
    say_other_copies,
    unread_metadata,
)
from tests._code_records import coded
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform

symlinks = pytest.mark.skipif(not CAN_SYMLINK, reason="needs symlinks")

_CODE = "installed-metadata-ambiguous/package"


def _install(
    site: Path, folder: str, version: str, name: str = "acme", extra: bytes = b""
) -> Path:
    file = site / folder / ("PKG-INFO" if folder.endswith("egg-info") else "METADATA")
    file.parent.mkdir(parents=True)
    text = f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
    file.write_bytes(text.encode() + extra)
    return file


def _tree(version: str, name: str = "acme") -> list[dict[str, Any]]:
    return [{"package": {"key": name, "installed_version": version}}]


def _said(
    caplog: pytest.LogCaptureFixture, version: str, *sites: Path, name: str = "acme"
) -> list[str]:
    """The lines on the copies in *sites*, *version* being the one listed."""
    folders = [str(site) for site in sites]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with installed_packages_on(folders):
            say_other_copies(_tree(version, name), folders)
    assert {code for code, _ in coded(caplog)} <= {_CODE}
    return [text for _, text in coded(caplog)]


def _line(copy: Path, kept: Path, name: str = "acme") -> str:
    info = kept if kept.suffix else kept.parent
    return (
        f"FILE={copy}: metadata of another installed copy of {name}; {info.name} in "
        f"{info.parent} is described, this copy is left out"
    )


def test_each_other_copy_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Of one version too, in each spelling of the name, a site named twice
    read once; a package installed once is not said."""
    first, second, third = (tmp_path / one for one in "abc")
    kept = _install(first, "Acme.Kit-1.0.dist-info", "1.0", "Acme.Kit")
    others = [
        _install(second, "acme_kit-2.0.dist-info", "2.0", "acme_kit"),
        _install(third, "acme_kit-1.0.dist-info", "1.0", "acme-kit"),
    ]
    _install(third, "once-1.0.dist-info", "1.0", "once")
    said = _said(caplog, "1.0", first, second, third, second, name="acme-kit")
    assert said == [_line(other, kept, "acme-kit") for other in others]


def test_two_in_one_directory(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """The one of the version listed is described, whatever its place."""
    old = _install(tmp_path, "acme-1.0.dist-info", "1.0")
    kept = _install(tmp_path, "acme-2.0.dist-info", "2.0")
    assert _said(caplog, "2.0", tmp_path) == [_line(old, kept)]


@pytest.mark.parametrize(
    ("egg", "count"),
    [("acme.egg-info", 0), ("acme-1.0.egg-info", 1), ("acme-1.0-py3.8.egg-info", 1)],
)
@pytest.mark.parametrize("egg_version", ["0.9", "1.0"])
@pytest.mark.parametrize("egg_first", [False, True])
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_egg_info_of_a_source_tree_is_no_copy(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    egg: str,
    count: int,
    egg_version: str,
    egg_first: bool,
) -> None:
    """Beside the editable install made of it, also when it is of an earlier
    version; one named with a version is of an install."""
    site, source = tmp_path / "site", tmp_path / "src"
    _install(site, "acme-1.0.dist-info", "1.0")
    _install(source, egg, egg_version)
    order = (source, site) if egg_first else (site, source)
    assert len(_said(caplog, egg_version if egg_first else "1.0", *order)) == count


@pytest.mark.parametrize("one_folder", [False, True])
def test_a_folder_an_uninstall_left_is_no_copy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    one_folder: bool,
) -> None:
    """Nothing is installed there, and the details are read from the copy
    that is, though the folder is listed first."""
    real = os.listdir
    monkeypatch.setattr(os, "listdir", lambda path=".": sorted(real(path)))
    first, second = tmp_path / "a", tmp_path / ("a" if one_folder else "b")
    left = _install(first, "acme-1.0.dist-info", "1.0")
    left.unlink()
    _install(second, "acme-2.0.dist-info", "2.0")
    sites = [first] if one_folder else [first, second]
    assert _said(caplog, "2.0", *sites) == []
    with installed_packages_on([str(one) for one in sites]):
        assert unread_metadata("acme") is None


@symlinks
def test_a_link_to_the_folder_described_is_no_other_copy(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    kept = _install(tmp_path / "a", "acme-1.0.dist-info", "1.0")
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "acme-1.0.dist-info").symlink_to(kept.parent)
    assert _said(caplog, "1.0", tmp_path / "a", tmp_path / "b") == []


@pytest.mark.parametrize("damaged_first", [False, True])
def test_a_damaged_copy_of_a_listed_package_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, damaged_first: bool
) -> None:
    """The one ``pipdeptree`` can read is described; the other is a copy, not a
    package left out."""
    good, bad = tmp_path / "good", tmp_path / "bad"
    kept = _install(good, "acme-1.0.dist-info", "1.0")
    damaged = _install(bad, "acme-1.0.dist-info", "1.0", extra=b"Summary: \xe9\n")
    order = (bad, good) if damaged_first else (good, bad)
    assert _said(caplog, "1.0", *order) == [_line(damaged, kept)]
    assert not packages_left_out(_tree("1.0"), [str(one) for one in order])


def test_a_copy_whose_name_does_not_decode_is_known_by_its_folder(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    kept = _install(tmp_path / "a", "acme-1.0.dist-info", "1.0")
    other = _install(tmp_path / "b", "acme-2.0.dist-info", "2.0")
    other.write_bytes(b"Name: acm\xe9\nVersion: 2.0\n")
    said = _said(caplog, "1.0", tmp_path / "a", tmp_path / "b")
    assert said == [_line(other, kept)]


def test_the_key_of_the_list_is_read_in_any_spelling(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    kept = _install(tmp_path / "a", "acme_kit-1.0.dist-info", "1.0", "Acme_Kit")
    other = _install(tmp_path / "b", "acme_kit-2.0.dist-info", "2.0", "Acme_Kit")
    said = _said(caplog, "1.0", tmp_path / "a", tmp_path / "b", name="Acme_Kit")
    assert said == [_line(other, kept, "acme-kit")]


def test_a_copy_that_is_one_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An old install writes its ``.egg-info`` so."""
    first, second = tmp_path / "a", tmp_path / "b"
    first.mkdir()
    kept = first / "acme-1.0-py3.8.egg-info"
    kept.write_bytes(b"Metadata-Version: 1.0\nName: acme\nVersion: 1.0\n")
    other = _install(second, "acme-2.0.dist-info", "2.0")
    assert _said(caplog, "1.0", first, second) == [_line(other, kept)]


def test_the_copy_whose_details_are_read_is_the_one_described(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A folder named for another package is passed over for the details, so of
    two of one version it is the other copy."""
    first, second = tmp_path / "a", tmp_path / "b"
    other = _install(first, "other-1.0.dist-info", "1.0")
    kept = _install(second, "acme-1.0.dist-info", "1.0")
    assert _said(caplog, "1.0", first, second) == [_line(other, kept)]


def test_a_version_no_copy_states(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A version not stated: the first copy found is described."""
    first, second = tmp_path / "a", tmp_path / "b"
    kept = _install(first, "acme-1.0.dist-info", "1.0")
    other = _install(second, "acme-2.0.dist-info", "2.0")
    assert _said(caplog, "", first, second) == [_line(other, kept)]


def test_a_real_run_says_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The SBOM holds the copy the line says is described."""
    first, second = tmp_path / "a", tmp_path / "b"
    kept = _install(first, "loomacme-1.0.dist-info", "1.0", "loomacme")
    other = _install(second, "loomacme-2.0.dist-info", "2.0", "loomacme")
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    monkeypatch.delenv("CONDA_PREFIX", raising=False)
    path = [str(first), str(second), os.environ.get("PYTHONPATH", "")]
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(filter(None, path)))
    for site in (second, first):
        monkeypatch.syspath_prepend(str(site))
    assert sys.path[0] == str(first)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = json.loads(generate_env_sbom(offline=True))["@graph"]
    versions = [
        e["software_packageVersion"] for e in graph if e.get("name") == "loomacme"
    ]
    assert versions == ["1.0"]
    said = [text for code, text in coded(caplog) if code == _CODE]
    assert _line(other, kept, "loomacme") in said
