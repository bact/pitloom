# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the conflict records of the packages a project's lock pins at
several versions
(:attr:`pitloom.assemble.spdx3._dep_groups.ProjectDependencies.locked_conflicts`).

See also: test_dep_version_record.py (the record of a version),
test_dep_version_conflict_written.py (both as written),
tests/core/test_locked_conflict.py (the several-versions record),
test_deps_locked_versions.py (the ``lock-entry-conflict`` line).
"""

from __future__ import annotations

import pytest

from pitloom.assemble.spdx3._dep_groups import project_dependencies
from pitloom.assemble.spdx3._document_locked_deps import _dedup_and_locked_versions
from pitloom.core import claim as cm
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin, lock_claim
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.project import ProjectMetadata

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
        SeveralVersions("bar", ("1.0", "2.0")),
    )
    (record,) = _held(_metadata(LockOrigin("poetry.lock", "resolved_lockfile")))
    assert record.field == "locked_dependency"
    assert [c.claim.value for c in record.candidates] == ["1.0", "2.0"]
    assert not cm.conflict_problems(record)


def test_the_lock_readers_records_come_first() -> None:
    origin = LockOrigin(
        "pylock.toml",
        "resolved_lockfile",
        several_versions=(SeveralVersions("cfgv", ("1", "2")),),
    )
    held = _held(_metadata(origin))
    assert [r.candidates[0].claim.value for r in held] == ["1", "1.0"]


@pytest.mark.parametrize("form", ["old", "several", "none"])
def test_an_entry_that_keeps_no_one_claim_holds_no_record(form: str) -> None:
    """Today's string, or an entry of two claims, or none: no claim to make
    the candidates from, so there is no record; its ``WARNING:`` is said."""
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
