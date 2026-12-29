# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A library caller's claim of the locked list, met by the lock cascade
(:func:`pitloom.extract.lock.apply_locked_dependencies`).

See also: tests/extract/lock/test_cascade.py.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin
from pitloom.core.project import ProjectMetadata
from pitloom.extract.lock import apply_locked_dependencies
from pitloom.messages import CodedValueError

pytestmark = pytest.mark.platform


def _lock_claim(name: str) -> cm.Claim:
    """The claim that the lock file *name* states the locked list."""
    return cm.Claim(
        field="locked_dependencies",
        source=cm.SourceRef(label=name, kind=cm.KIND_LOCK_FILE),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


_NO_LOCK = "source-no-lock-file"


@pytest.mark.parametrize("several", [False, True], ids=["one", "several"])
def test_a_callers_claim_is_ranked_by_its_source(several: bool) -> None:
    """The first claim of a library caller's entry names the earlier lock."""
    claims = [_lock_claim("poetry.lock"), _lock_claim("mystery-tool")]
    entry = claims_entry(*claims[: 1 + several])
    metadata = ProjectMetadata(name="pkg", provenance={"locked_dependencies": entry})
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "pylock.toml").write_text(
            'lock-version = "1.0"\ncreated-by = "test"\n'
            '[[packages]]\nname = "httpx"\nversion = "0.27.0"\n',
            encoding="utf-8",
        )
        apply_locked_dependencies(metadata, Path(tmp))
    assert metadata.locked_dependencies_origin == LockOrigin(
        "pylock.toml", "resolved_lockfile", "poetry.lock"
    )


_NO_SOURCE = cm.Claim(
    field="locked_dependencies", asserter=cm.SBOM_AUTHOR, basis=cm.DECLARED
)


@pytest.mark.parametrize(
    ("entry", "named"),
    [
        (cm.claim_text(_NO_SOURCE), _NO_LOCK),
        (claims_entry(_lock_claim("mystery-tool")), "FILE=mystery-tool.*" + _NO_LOCK),
        (cm.ClaimText("Source: pylock.toml | Basis: unknown"), "value-not-in-list"),
        ("Source: pylock.toml", "is not a claim"),
    ],
    ids=["no-source", "no-lock-file", "unreadable", "text"],
)
def test_a_callers_entry_that_names_no_lock_is_refused(entry: str, named: str) -> None:
    metadata = ProjectMetadata(name="pkg", provenance={"locked_dependencies": entry})
    with tempfile.TemporaryDirectory() as tmp:
        with pytest.raises(CodedValueError, match=named):
            apply_locked_dependencies(metadata, Path(tmp))
