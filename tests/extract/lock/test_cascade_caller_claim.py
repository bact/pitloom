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
from unittest.mock import create_autospec

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import parse_provenance_value
from pitloom.extract.lock import apply_locked_dependencies, cascade

pytestmark = pytest.mark.platform


def _lock_claim(name: str) -> cm.Claim:
    """The claim that the lock file *name* states the locked list."""
    return cm.Claim(
        field="locked_dependencies",
        source=cm.SourceRef(label=name, kind=cm.KIND_LOCK_FILE),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


@pytest.mark.parametrize("several", [False, True], ids=["one", "several"])
def test_a_callers_claim_is_ranked_by_its_source(
    several: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first claim of a library caller's typed entry names the earlier
    lock; its text is not parsed."""
    parser = create_autospec(
        parse_provenance_value, side_effect=AssertionError("text parsed")
    )
    monkeypatch.setattr(cascade, "parse_provenance_value", parser)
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


@pytest.mark.parametrize(
    ("entry", "named"),
    [
        (claims_entry(held=[cm.Claim(field="locked_dependencies")]), "None"),
        (cm.ClaimText("Source: mystery-tool | Basis: unknown"), "mystery-tool"),
        (ClaimEntry.of(()), "None"),
    ],
    ids=["no-source", "unreadable", "no-claims"],
)
def test_a_callers_claim_that_names_no_lock_is_not_passed_over(
    entry: str, named: str
) -> None:
    metadata = ProjectMetadata(name="pkg", provenance={"locked_dependencies": entry})
    with tempfile.TemporaryDirectory() as tmp:
        with pytest.raises(InternalError, match=f"of the cascade: {named}"):
            apply_locked_dependencies(metadata, Path(tmp))
