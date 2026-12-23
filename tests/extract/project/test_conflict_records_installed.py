# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the static metadata against in-tree installed metadata
(:mod:`pitloom.extract.project._installed_reconcile`) holds for a
conflict: a placeholder and a value stated empty are no candidates.

See also: tests/extract/project/test_conflict_records.py (``setup.py``
against ``setup.cfg``, the fixtures and the SBOM),
tests/extract/project/_conflict_record_support.py (the shared checks).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.field_conflict import UntypedConflict, conflict_candidates
from pitloom.core.field_origin import stated_claim_entry
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from pitloom.extract.project._installed_reconcile import reconcile_installed_metadata
from tests.extract.project._conflict_record_support import (
    HOSTILE,
    HOSTILE_LINES,
    labels,
    the_record,
)
from tests.extract.project.test_setuptools_merge import write_project

pytestmark = pytest.mark.platform


def _installed_project(root: Path, cfg: str, py: str, installed: str) -> Path:
    """A ``setup.cfg``/``setup.py`` project with an in-tree ``p.egg-info``
    whose ``PKG-INFO`` holds the *installed* header line."""
    write_project(root, f"[metadata]\nname = p\n{cfg}\n", py)
    egg_info = root / "p.egg-info"
    egg_info.mkdir()
    pkg_info = f"Metadata-Version: 2.1\nName: p\n{installed}\n"
    (egg_info / "PKG-INFO").write_bytes(pkg_info.encode())
    return root


@pytest.mark.parametrize(
    ("cfg", "installed", "kept", "source"),
    [
        ("version = 1.0.0", "Version: UNKNOWN", "1.0.0", "setup.cfg"),
        ("version = UNKNOWN", "Version: 1.0.0", "1.0.0", "PKG-INFO"),
        ("version = 1.0.0", "Version:  UNKNOWN ", "1.0.0", "setup.cfg"),
        # alone: no version (ruled 2026-12-09, Q15 a "A")
        ("version = UNKNOWN", "Version: UNKNOWN", None, None),
        ("", "Version: UNKNOWN", None, None),
    ],
    ids=["installed", "static", "spaces", "both", "installed-alone"],
)
def test_a_placeholder_version_gives_way_to_installed_metadata(
    cfg: str, installed: str, kept: str | None, source: str | None, tmp_path: Path
) -> None:
    """Static against in-tree installed metadata: the placeholder on either
    side gives way, and no conflict is held."""
    root = _installed_project(tmp_path, cfg, "", installed)
    metadata = read_project(root, quiet=True)[0]
    assert metadata.version == kept
    if source is None:
        assert "version" not in metadata.provenance
    else:
        assert metadata.provenance["version"].startswith(f"Source: {source} |")
    assert not metadata.field_conflicts


def test_a_placeholder_is_not_among_three_sources(tmp_path: Path) -> None:
    """``setup.py`` states ``UNKNOWN``, ``setup.cfg`` and ``PKG-INFO`` two
    other versions: the record is of the two real values only."""
    root = _installed_project(
        tmp_path, "version = 1.0.0", "version='UNKNOWN'", "Version: 2.0.0"
    )
    metadata = read_project(root, quiet=True)[0]
    assert metadata.version == "1.0.0"
    record = the_record(metadata.field_conflicts["version"])
    assert labels(record) == [("1.0.0", "setup.cfg"), ("2.0.0", "PKG-INFO")]


def test_a_lower_case_installed_unknown_is_a_version(tmp_path: Path) -> None:
    root = _installed_project(tmp_path, "version = 1.0.0", "", "Version: unknown")
    metadata = read_project(root, quiet=True)[0]
    record = the_record(metadata.field_conflicts["version"])
    assert labels(record) == [("1.0.0", "setup.cfg"), ("unknown", "PKG-INFO")]


def _pair(
    static_version: str | None, installed_version: str | None
) -> tuple[ProjectMetadata, ProjectMetadata]:
    """Static and installed metadata of ``pkg``, each stating its version
    (``None``: stated and empty) as a claim."""
    static = ProjectMetadata(name="pkg", version=static_version)
    static.provenance["version"] = stated_claim_entry(
        "version",
        cm.SourceRef(label="pyproject.toml", kind="manifest", location="project"),
    )
    installed = ProjectMetadata(name="pkg", version=installed_version)
    installed.provenance["version"] = stated_claim_entry(
        "version",
        cm.SourceRef(label="PKG-INFO", kind="core-metadata", container="pkg.egg-info"),
    )
    return static, installed


@pytest.mark.parametrize(
    ("static_version", "installed_version"),
    [
        ("1.0.0", "1.0.1"),
        ("1.0.0", HOSTILE_LINES),
        (HOSTILE, "1.0.1"),
    ],
    ids=["two-values", "installed-hostile", "static-hostile"],
)
def test_static_over_installed_is_a_typed_record(
    static_version: str, installed_version: str, tmp_path: Path
) -> None:
    """The static value is ``selected``, the installed one
    ``passed-over``."""
    static, installed = _pair(static_version, installed_version)
    merged = reconcile_installed_metadata(static, installed, tmp_path, quiet=True)
    assert merged.version == static_version
    record = the_record(merged.field_conflicts["version"])
    assert labels(record) == [
        (static_version, "pyproject.toml"),
        (installed_version, "PKG-INFO"),
    ]
    assert conflict_candidates(merged.field_conflicts["version"]) == [
        {
            "value": static_version,
            "role": "declared",
            "source": static.provenance["version"],
        },
        {
            "value": installed_version,
            "role": "declared",
            "source": installed.provenance["version"],
        },
    ]
    assert not static.field_conflicts


@pytest.mark.parametrize(
    ("static_version", "installed_version", "kept_from"),
    [
        (None, "1.0.1", "installed"),
        ("", "1.0.1", "installed"),
        (" ", "1.0.1", "installed"),
        ("1.0.0", None, "static"),
        ("1.0.0", "", "static"),
        ("1.0.0", "\t", "static"),
    ],
    ids=[
        "static-empty",
        "static-empty-text",
        "static-blank",
        "installed-empty",
        "installed-empty-text",
        "installed-blank",
    ],
)
def test_a_version_stated_empty_is_no_candidate(
    static_version: str | None,
    installed_version: str | None,
    kept_from: str,
    tmp_path: Path,
) -> None:
    """A version a source states empty (held as ``None`` with its claim, or
    as blank text) is absent: the other source's version stands and no
    conflict is held (step 8 Q16, ruled 2026-12-21)."""
    static, installed = _pair(static_version, installed_version)
    merged = reconcile_installed_metadata(static, installed, tmp_path, quiet=True)
    source = static if kept_from == "static" else installed
    assert merged.version == source.version
    assert merged.provenance["version"] == source.provenance["version"]
    assert not merged.field_conflicts


def test_installed_values_that_agree_record_nothing(tmp_path: Path) -> None:
    static, installed = _pair("1.0", "1.0.0")  # PEP 440
    merged = reconcile_installed_metadata(static, installed, tmp_path, quiet=True)
    assert merged.version == "1.0"
    assert not merged.field_conflicts


@pytest.mark.parametrize(
    ("static_licence", "installed_licence", "conflict", "kept"),
    [
        ("MIT", "Apache-2.0", True, "MIT"),
        ("NONE", "MIT", True, "NONE"),
        ("UNKNOWN", "Apache-2.0", False, "Apache-2.0"),
        ("UNKNOWN", "NONE", False, "NONE"),
        ("MIT", "noassertion", False, "MIT"),
        (None, "MIT", False, "MIT"),
        ("", "MIT", False, "MIT"),
        ("  ", "NOASSERTION", False, "NOASSERTION"),
        ("", "NONE", False, "NONE"),
        ("MIT", None, False, "MIT"),
        ("UNKNOWN", " ", False, "UNKNOWN"),
    ],
    ids=[
        "two-licences",
        "none-is-a-claim",
        "placeholder",
        "placeholder-under-none",
        "installed-placeholder",
        "static-empty",
        "static-empty-text",
        "static-blank-placeholder",
        "static-empty-none",
        "installed-empty",
        "placeholder-over-blank",
    ],
)
def test_a_licence_entry_with_no_claim_leaves_the_conflict_untyped(
    static_licence: str | None,
    installed_licence: str | None,
    conflict: bool,
    kept: str,
    tmp_path: Path,
) -> None:
    """A placeholder is no candidate: it gives way with no conflict. A
    licence stated empty is absent: no candidate either, and the other
    source's stands (step 8 Q16). The entries here are plain strings, as a
    library caller may set them: no claim, so no typed record
    (test_conflict_records_license.py has those of a project read)."""
    static, installed = _pair("1.0", "1.0")
    for metadata, licence in ((static, static_licence), (installed, installed_licence)):
        metadata.license_name = licence
        metadata.provenance["license"] = f"Source: {metadata.provenance['version']}"
    merged = reconcile_installed_metadata(static, installed, tmp_path, quiet=True)
    assert merged.license_name == kept
    held = merged.field_conflicts.get("license", ())
    assert [type(found) for found in held] == [UntypedConflict] * conflict
    assert [c["value"] for c in conflict_candidates(held)] == (
        [static_licence, installed_licence] * conflict
    )


def _pyproject_project(root: Path, licence: str, installed: str) -> Path:
    """A ``[project]`` table stating the licence *licence* (TOML), with an
    in-tree ``demo.egg-info`` whose ``PKG-INFO`` states ``License:``
    *installed*."""
    (root / "pyproject.toml").write_bytes(
        f'[project]\nname = "demo"\nversion = "1.0"\nlicense = {licence}\n'.encode()
    )
    egg_info = root / "demo.egg-info"
    egg_info.mkdir()
    pkg_info = (
        f"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nLicense: {installed}\n"
    )
    (egg_info / "PKG-INFO").write_bytes(pkg_info.encode())
    return root


@pytest.mark.parametrize(
    ("licence", "installed"),
    [
        ('""', "NOASSERTION"),
        ('"  "', "NOASSERTION"),
        ('{text = ""}', "NOASSERTION"),
        ('""', "NONE"),
        ('{text = ""}', "NONE"),
        ('{text = ""}', "MIT"),
    ],
    ids=[
        "empty-noassertion",
        "blank-noassertion",
        "text-noassertion",
        "empty-none",
        "text-none",
        "text-mit",
    ],
)
def test_a_licence_declared_empty_takes_the_installed_word(
    licence: str, installed: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A licence declared empty states nothing: the installed licence is
    taken, a placeholder or none word too (step 8 Q16), with no conflict
    and one coded ``INFO:`` that says so; none for a placeholder, which
    states nothing either."""
    root = _pyproject_project(tmp_path, licence, installed)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        metadata = read_project(root)[0]
        read_project(root)
    assert metadata.license_name == installed
    assert "PKG-INFO" in metadata.provenance["license"]
    assert not metadata.field_conflicts
    said = [
        record
        for record in caplog.records
        if getattr(record, "pitloom_code", None) == "metadata-no-effect/empty"
        and record.levelno == logging.INFO
    ]
    if installed == "NOASSERTION":
        assert not said
        return
    assert len(said) == 1
    assert (
        said[0]
        .getMessage()
        .endswith(
            "license: declared empty, which states nothing; used the installed "
            f"value {installed!r}"
        )
    )


@pytest.mark.parametrize("licence", ['""', '{text = ""}'], ids=["empty", "text"])
def test_an_empty_licence_and_an_installed_placeholder_say_one_line(
    licence: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Declared empty, installed ``UNKNOWN``, a licence file stating MIT:
    the file's licence is used, and the one line says the installed
    placeholder gave way to it, naming the file that states it; nothing
    says the empty value was replaced by the placeholder."""
    root = _pyproject_project(tmp_path, licence, "UNKNOWN")
    (root / "LICENSE").write_bytes(b"MIT\n")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        metadata = read_project(root)[0]
    assert (metadata.license_name or "").strip() == "MIT"
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.INFO] == [
        f"DIR={root}: license: stated as the placeholder 'UNKNOWN' in "
        "demo.egg-info/PKG-INFO, which states nothing; used MIT, read from "
        "LICENSE"
    ]


def test_a_field_not_declared_is_filled_with_no_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Only a field declared empty is said: a field not declared at all
    is filled silently, and *quiet* says nothing."""
    static = ProjectMetadata(name="pkg")
    installed = ProjectMetadata(name="pkg", version="2.0")
    installed.provenance["version"] = "Source: pkg.egg-info"
    empty, _ = _pair(None, "2.0")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        reconcile_installed_metadata(static, installed, tmp_path)
        reconcile_installed_metadata(empty, installed, tmp_path, quiet=True)
    assert not caplog.records
