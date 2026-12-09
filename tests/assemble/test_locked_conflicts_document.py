# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the conflict records a document's dependency lists hold and
do not write: a dependency's version against the lock (typed, as read from
a real project) and each package pinned at several versions
(:attr:`pitloom.assemble.spdx3._dep_groups.ProjectDependencies.locked_conflicts`).

See also: test_dep_version_conflict.py (the version record),
tests/core/test_locked_conflict.py (the several-versions record),
test_deps_locked_versions.py (the ``lock-entry-conflict`` line).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.assemble.spdx3._dep_groups import project_dependencies
from pitloom.assemble.spdx3._document_locked_deps import _dedup_and_locked_versions
from pitloom.core import claim as cm
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin, lock_claim
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project

pytestmark = pytest.mark.platform  # files

_LOCKED = ["bar==1.0", "bar==2.0", "bar==1.0.0", "requests==2.31.0"]


def _held(metadata: ProjectMetadata) -> tuple[cm.ConflictRecord, ...]:
    _, versions, several = _dedup_and_locked_versions(metadata.locked_dependencies)
    return project_dependencies(metadata, [], versions, several).locked_conflicts


def _metadata(origin: LockOrigin | None = None) -> ProjectMetadata:
    metadata = ProjectMetadata(name="main", version="1.0.0")
    if origin is not None:
        metadata.record_lock_origin(origin)
    metadata.locked_dependencies = list(_LOCKED)
    return metadata


def test_a_package_at_several_versions_in_the_list_is_held() -> None:
    assert _dedup_and_locked_versions(_LOCKED)[2] == (
        SeveralVersions("bar", ("bar==1.0", "bar==2.0")),
    )
    (record,) = _held(_metadata(LockOrigin("poetry.lock", "resolved_lockfile")))
    assert record.field == "locked_dependency"
    assert [c.value for c in record.candidates] == ["bar==1.0", "bar==2.0"]
    assert not cm.conflict_problems(record)


def test_the_lock_readers_records_come_first() -> None:
    origin = LockOrigin(
        "pylock.toml",
        "resolved_lockfile",
        several_versions=(SeveralVersions("cfgv", ("cfgv==1", "cfgv==2")),),
    )
    held = _held(_metadata(origin))
    assert [r.candidates[0].value for r in held] == ["cfgv==1", "bar==1.0"]


@pytest.mark.parametrize("form", ["old", "several", "none"])
def test_an_entry_that_keeps_no_one_claim_holds_no_record(form: str) -> None:
    """Today's string, or an entry of two claims, or none: no claim to make
    the candidates from, so nothing is held (the line is said as today)."""
    metadata = _metadata()
    claim = lock_claim(LockOrigin("pylock.toml", "resolved_lockfile"))
    other = lock_claim(LockOrigin("uv.lock", "resolved_lockfile"))
    if form == "old":
        metadata.provenance["locked_dependencies"] = (
            "Source: poetry.lock | Method: resolved_lockfile"
        )
    elif form == "several":
        metadata.provenance["locked_dependencies"] = claims_entry(claim, other)
    assert _held(metadata) == ()


def test_a_real_projects_version_conflicts_are_typed(tmp_path: Path) -> None:
    """The C3 records of a project read from disk: a pin over the lock, the
    lock over two ranges (one record of three candidates)."""
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\nname = "app"\nversion = "1.0"\n'
        b'dependencies = ["six==1.15.0", "idna>=4", "idna[x]>=5"]\n'
    )
    (tmp_path / "pylock.toml").write_bytes(
        b'lock-version = "1.0"\ncreated-by = "hand"\n'
        b'[[packages]]\nname = "six"\nversion = "1.16.0"\n'
        b'[[packages]]\nname = "idna"\nversion = "3.6"\n'
    )
    metadata = read_project(tmp_path)[0]
    _, versions, several = _dedup_and_locked_versions(metadata.locked_dependencies)
    groups = project_dependencies(metadata, [], versions, several)
    found = {
        group.name: [d.conflict for d in group.declared]
        for group in groups.direct.groups
    }
    (six,) = found["six"]
    assert isinstance(six, cm.ConflictRecord)
    assert [c.status for c in six.candidates] == [cm.SELECTED, cm.PASSED_OVER]
    assert not cm.conflict_problems(six)
    assert all(isinstance(c, cm.ConflictRecord) for c in found["idna"])
    assert groups.locked_conflicts == ()
