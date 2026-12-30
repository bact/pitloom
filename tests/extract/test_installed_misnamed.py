# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which installed folders are named for another package than their metadata
states, and the line of each that ``loom env`` says.

See also: tests/assemble/test_dep_misnamed.py (a project's dependency).
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest

from pitloom.assemble import generate_env_sbom
from pitloom.extract.installed_misnamed import misnamed_in, say_misnamed
from tests._code_records import coded
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform

_CODE = "installed-metadata-unusable/name"


def _install(site: Path, folder: str, name: str, version: str = "1.0") -> Path:
    info = site / folder
    file = "PKG-INFO" if folder.endswith(".egg-info") else "METADATA"
    info.mkdir(parents=True)
    text = f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
    (info / file).write_bytes(text.encode())
    return info


@pytest.mark.parametrize(
    ("folder", "name", "found"),
    [
        ("acme-1.0.dist-info", "other", ("acme", "1.0")),
        ("acme-1.0-py3.8.egg-info", "other", ("acme", "1.0")),
        ("acme-1.0+a.b_1.dist-info", "other", ("acme", "1.0+a.b_1")),
        ("acme.egg-info", "other", ("acme", None)),
        ("acme_kit-1.0.dist-info", "Acme.Kit", None),
        ("two_words-1.0.dist-info", "two words", None),
        ("acme-v1.0.dist-info", "acme", None),
        ("acme-kit-1.0.dist-info", "acme-kit", None),
        ("acme-1.0.dist-info", "UNKNOWN", None),
        ("acme-1.0.dist-info", "", None),
        ("~cme-1.0.dist-info", "other", None),
    ],
)
def test_which_folders_are(
    tmp_path: Path, folder: str, name: str, found: tuple[str, str | None] | None
) -> None:
    """Compared as PEP 503 names; the version in the folder's name, if any."""
    _install(tmp_path, folder, name)
    said = [(one.named, one.named_version) for one in misnamed_in([str(tmp_path)])]
    assert said == ([] if found is None else [found])


def test_an_entry_that_is_one_file(tmp_path: Path) -> None:
    """An old install writes the ``.egg-info`` as a file."""
    entry = tmp_path / "acme-1.0.egg-info"
    entry.write_bytes(b"Name: other\nVersion: 1.0.0\n")
    (one,) = misnamed_in([str(tmp_path)])
    assert (one.path, one.label) == (str(entry), "acme-1.0.egg-info")
    assert str(one.version) == "1.0"


@pytest.mark.parametrize(
    ("folder", "version", "same"),
    [
        ("acme-1.0", "1.0.0  ", True),
        ("acme-1.0", "1.0+local", False),
        ("acme-1.0", "2.0", False),
        ("acme-1.0", "", False),
        ("acme-1.x", "1.x", False),
        ("acme-1_2.0", "1!2.0", True),
        ("acme-1_2.0", "2!2.0", False),
        ("acme-1_2", "1!2", True),
        ("acme-1.0_1", "1.0.post1", True),
        ("acme-1_2.0", "1!2.0.0", True),
        ("acme-1_2.0_1", "1!2.0-1", True),
        ("acme-1.0_ab.1", "1.0+ab.1", True),
    ],
)
def test_one_version_is_compared_by_pep_440(
    tmp_path: Path, folder: str, version: str, same: bool
) -> None:
    _install(tmp_path, f"{folder}.dist-info", "other", version)
    (one,) = misnamed_in([str(tmp_path)])
    assert (one.version is not None) is same


def test_each_is_said_once_by_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    second = _install(tmp_path / "b", "acme-1.0.dist-info", "other", "2.0")
    first = _install(tmp_path / "a", "acme-1.0.dist-info", "bad\nX: y", "")
    _install(tmp_path / "a", "good-1.0.dist-info", "good")
    folders = [str(tmp_path / one) for one in ("b", "a", "b")]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        say_misnamed(folders)
    ending = "; which of the two is installed is not known"
    assert coded(caplog) == [
        (
            _CODE,
            f"DIR={first}: named for acme 1.0, its metadata states bad (no "
            f"version){ending}",
        ),
        (
            _CODE,
            f"DIR={second}: named for acme 1.0, its metadata states other 2.0{ending}",
        ),
    ]


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs symlinks")
def test_a_directory_reached_twice_is_read_once(tmp_path: Path) -> None:
    _install(tmp_path / "a", "acme-1.0.dist-info", "other")
    (tmp_path / "b").symlink_to(tmp_path / "a", target_is_directory=True)
    assert len(misnamed_in([str(tmp_path / "a"), str(tmp_path / "b")])) == 1


def test_loom_env_keeps_what_pipdeptree_lists_and_says_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    info = _install(tmp_path / "site", "loom_a-1.0.dist-info", "loom-b", "2.0")
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "site"))
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    monkeypatch.delenv("CONDA_PREFIX", raising=False)
    monkeypatch.setattr(sys, "path", [*sys.path, str(tmp_path / "site")])
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = json.loads(generate_env_sbom(offline=True))["@graph"]
    versions = {
        one["name"]: one.get("software_packageVersion")
        for one in graph
        if one["type"] == "software_Package"
    }
    assert versions["loom-b"] == "2.0"
    assert "loom-a" not in versions
    said = [text for code, text in coded(caplog) if code == _CODE]
    assert len(said) == 1 and said[0].startswith(f"DIR={info}: named for loom_a")
