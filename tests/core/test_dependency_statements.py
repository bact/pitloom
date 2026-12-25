# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which claims a requirement of a list read from two files has.

See also: tests/assemble/test_dep_version_conflict_written.py (the SBOM).
"""

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.dependency_statements import (
    claims_of_requirement,
    requirement_claims,
)
from pitloom.core.field_origin import FieldOrigin, origin_source, stated_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata, merge_project_metadata

_PY, _CFG = (
    stated_claim("dependencies", origin_source(FieldOrigin(file, "requires")))
    for file in ("setup.py", "setup.cfg")
)
_BOTH = claims_entry(_PY, _CFG)
_HELD = requirement_claims(
    [(_PY, ["Foo_Bar>=1", "foo-bar >=1", "both"]), (_CFG, ["Both", "not a ( name"])]
)


@pytest.mark.parametrize(
    ("requirement", "listing", "expected"),
    [
        ("foo.bar>=1", _BOTH, (_PY,)),
        ("both", _BOTH, (_PY, _CFG)),
        ("not a ( name", _BOTH, (_CFG,)),
        ("foo-bar>=2", _BOTH, ()),
        ("foo-bar>=1", claims_entry(_PY), (_PY,)),
        ("foo-bar>=1", claims_entry(_CFG), ()),
        ("both", claims_entry(_PY), ()),
        ("foo-bar>=1", "Source: setup.py", ()),
    ],
    ids=[
        "respelt",
        "in-both",
        "not-pep-508",
        "not-listed",
        "its-file-named",
        "another-file-named",
        "one-of-two-named",
        "no-claim",
    ],
)
def test_the_claims_of_a_requirement(
    requirement: str, listing: str, expected: tuple[cm.Claim, ...]
) -> None:
    assert claims_of_requirement(_HELD, requirement, listing) == expected


@pytest.mark.parametrize("declared", [True, False])
def test_a_merge_takes_the_claims_with_the_list_they_are_of(declared: bool) -> None:
    """A list declared empty is kept, and with it that no claim is held."""
    primary = ProjectMetadata(name="p")
    if declared:
        primary.provenance["dependencies"] = claims_entry(_PY)
    secondary = ProjectMetadata(
        name="s",
        dependencies=["both"],
        dependency_claims=_HELD,
        provenance={"dependencies": _BOTH},
    )
    merged = merge_project_metadata(primary, secondary)
    assert merged.dependencies == ([] if declared else ["both"])
    assert merged.dependency_claims == ({} if declared else _HELD)
