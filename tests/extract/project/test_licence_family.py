# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.extract.project._licence_family`: two sources of
a project's licence of which one names only a family of licences.

See also: test_installed_reconcile_license.py and test_conflict_records.py
(two sources that do conflict).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.claim.entry import ReadEntry
from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project._installed_reconcile import reconcile_installed_metadata
from pitloom.extract.project.setuptools import read_setuptools
from pitloom.logging_config import CODE_ATTR
from tests._claim_entries import CALL_KEYWORD, claim_entry
from tests.extract.conftest import licence_pair
from tests.extract.project.test_setuptools_merge import write_project

pytestmark = pytest.mark.platform

_CLASSIFIER = "['License :: OSI Approved :: BSD License']"


def _codes(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str | None]]:
    """Level and code of each line at ``INFO:`` or above."""
    return [
        (record.levelname, getattr(record, CODE_ATTR, None))
        for record in caplog.records
        if record.levelno >= logging.INFO
    ]


def _claimed(metadata: ProjectMetadata) -> tuple[str, list[str | None]]:
    """The first line of the licence entry of *metadata*, and the licence each
    of its claims is of: the entry's own (``None``: the licence of the project), then
    those beside it."""
    entry = metadata.provenance["license"]
    assert isinstance(entry, ReadEntry)
    own = entry.claim.value or metadata.license_name
    return str(entry).partition("\n")[0], [
        own,
        *(claim.value for claim in entry.claims[1:]),
    ]


@pytest.mark.parametrize(
    ("static_value", "installed_value", "source"),
    [
        ("BSD License", "BSD-3-Clause", "pkg.egg-info"),
        ("BSD-3-Clause", "BSD License", "pyproject.toml"),
    ],
    ids=["static-family", "installed-family"],
)
def test_the_member_stands_beside_installed_metadata(
    static_value: str,
    installed_value: str,
    source: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Whichever source names the family, the member is the licence, by its
    own source, with no conflict and one ``INFO:`` for two reads."""
    static, installed = licence_pair(static_value, installed_value)
    with caplog.at_level(logging.INFO):
        merged = reconcile_installed_metadata(static, installed, tmp_path)
        reconcile_installed_metadata(static, installed, tmp_path)
    assert merged.license_name == "BSD-3-Clause"
    assert _claimed(merged) == (
        claim_entry(f"{source} | Kind: manifest"),
        ["BSD-3-Clause", "BSD License"],
    )
    assert not merged.field_conflicts
    assert _codes(caplog) == [("INFO", "license-ambiguous/family")]
    assert static.license_name == static_value  # the input is not changed
    again = reconcile_installed_metadata(merged, installed, tmp_path)
    assert _claimed(again) == _claimed(merged)  # no claim twice


def test_a_library_callers_entry_stands_as_given(tmp_path: Path) -> None:
    """It keeps no claim for the family's to stand beside."""
    static, installed = licence_pair("BSD License", "BSD-3-Clause")
    installed.provenance["license"] = "Source: a wiki"
    merged = reconcile_installed_metadata(static, installed, tmp_path)
    assert merged.license_name == "BSD-3-Clause"
    assert merged.provenance["license"] == "Source: a wiki"


def test_a_third_licence_keeps_every_source_in_the_conflict(tmp_path: Path) -> None:
    """``setup.cfg`` states a licence outside the family ``setup.py`` names:
    the installed member settles nothing, and the record lists all three."""
    write_project(
        tmp_path, "[metadata]\nname = p\nlicense = MIT\n", "license='BSD License'"
    )
    static, _ = read_setuptools(tmp_path)
    _, installed = licence_pair("BSD License", "BSD-3-Clause")
    merged = reconcile_installed_metadata(static, installed, tmp_path, quiet=True)
    held = conflict_candidates(merged.field_conflicts["license"])
    assert merged.license_name == "BSD License"
    assert [c["value"] for c in held] == ["BSD License", "MIT", "BSD-3-Clause"]


def test_a_family_read_third_is_no_side_of_a_conflict(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two members conflict; the family the kept one is of says nothing new."""
    cfg = "[metadata]\nname = p\nlicense = BSD-2-Clause\n"
    write_project(tmp_path, cfg, "license='BSD-3-Clause'")
    _, installed = licence_pair("BSD-3-Clause", "BSD License")
    with caplog.at_level(logging.INFO):
        static, _ = read_setuptools(tmp_path)
        merged = reconcile_installed_metadata(static, installed, tmp_path)
    held = conflict_candidates(merged.field_conflicts["license"])
    assert merged.license_name == "BSD-3-Clause"
    assert [c["value"] for c in held] == ["BSD-3-Clause", "BSD-2-Clause"]
    assert _codes(caplog) == [
        ("WARNING", "metadata-conflict"),
        ("INFO", "license-ambiguous/family"),
    ]


def test_quiet_says_nothing(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    static, installed = licence_pair("BSD License", "BSD-3-Clause")
    with caplog.at_level(logging.INFO):
        merged = reconcile_installed_metadata(static, installed, tmp_path, quiet=True)
    assert merged.license_name == "BSD-3-Clause"
    assert _codes(caplog) == []


def test_a_licence_outside_the_family_is_a_conflict(tmp_path: Path) -> None:
    static, installed = licence_pair("BSD License", "MIT")
    merged = reconcile_installed_metadata(static, installed, tmp_path, quiet=True)
    assert merged.license_name == "BSD License"
    held = conflict_candidates(merged.field_conflicts["license"])
    assert [c["value"] for c in held] == ["BSD License", "MIT"]


@pytest.mark.parametrize(
    ("cfg", "py", "entry"),
    [
        (
            "license = BSD-3-Clause",
            f"classifiers={_CLASSIFIER}",
            claim_entry("setup.cfg | Kind: manifest", "metadata.license"),
        ),
        (
            "license = BSD License",
            "license='BSD-3-Clause'",
            claim_entry("setup.py | Kind: manifest", "license", how=CALL_KEYWORD),
        ),
        (
            "license = BSD-3-Clause",
            "license='BSD License'",
            claim_entry("setup.cfg | Kind: manifest", "metadata.license"),
        ),
    ],
    ids=["classifier", "cfg-family", "py-family"],
)
def test_the_member_stands_in_setup_files(
    cfg: str, py: str, entry: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``setup.py`` overrides ``setup.cfg``, but not a licence with the
    name of its family."""
    write_project(tmp_path, f"[metadata]\nname = p\n{cfg}\n", py)
    with caplog.at_level(logging.INFO):
        metadata, _ = read_setuptools(tmp_path)
    assert metadata.license_name == "BSD-3-Clause"
    assert not metadata.field_conflicts
    assert _codes(caplog) == [("INFO", "license-ambiguous/family")]
    assert _claimed(metadata) == (entry, ["BSD-3-Clause", "BSD License"])
