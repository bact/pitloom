# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of a dependency list joined with its extras
(:func:`pitloom.extract.project._optional_dependencies.add_optional_dependencies`):
one claim per file read one way, its keys a location; another file, or
another way, a claim of its own.

See also: tests/extract/project/test_dependencies_origin.py.
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import dataclasses

import pytest

from pitloom.core import claim as cm
from pitloom.core.field_origin import FieldOrigin, stated_claim
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claim_entry, claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import _optional_dependencies as optional
from pitloom.extract.project._optional_dependencies import (
    ExtrasClaim,
    add_optional_dependencies,
    extras_table,
)


def _base(label: str, kind: cm.SourceKind = cm.KIND_MANIFEST) -> ProjectMetadata:
    metadata = ProjectMetadata(name="demo")
    metadata.record_dependencies_origin(FieldOrigin(label, "base"), kind)
    return metadata


def _claims(metadata: ProjectMetadata) -> tuple[cm.Claim, ...]:
    found = metadata.stated_dependencies_claims()
    assert found is not None
    return found


def test_one_file_joins_its_keys() -> None:
    metadata = _base("pyproject.toml")
    add_optional_dependencies(
        metadata, {}, declared=True, own=extras_table("pyproject.toml", "x")
    )
    (claim,) = _claims(metadata)
    assert claim.source == cm.SourceRef(
        label="pyproject.toml", kind=cm.KIND_MANIFEST, location=("base", "x")
    )
    assert metadata.dependencies_origin == FieldOrigin("pyproject.toml", "base, x")


@pytest.mark.parametrize(
    ("label", "kind"),
    [("setup.cfg", cm.KIND_MANIFEST), ("pyproject.toml", cm.KIND_BUILD_BACKEND)],
    ids=["another-file", "another-kind"],
)
def test_another_source_is_a_claim_of_its_own(label: str, kind: cm.SourceKind) -> None:
    metadata = _base(label, kind)
    add_optional_dependencies(
        metadata, {}, declared=True, own=extras_table("pyproject.toml", "x")
    )
    first, second = _claims(metadata)
    assert (first.source.label if first.source else None) == label
    assert second.source == cm.SourceRef(
        label="pyproject.toml", kind=cm.KIND_MANIFEST, location="x"
    )


def test_another_way_of_reading_is_a_claim_of_its_own() -> None:
    """A ``setup.py`` keyword is parsed: it is not joined with a key read."""
    metadata = _base("setup.py")
    parsed = stated_claim(
        "dependencies",
        cm.SourceRef(label="setup.py", kind=cm.KIND_MANIFEST, location="extras"),
    )
    parsed = dataclasses.replace(parsed, method=cm.PARSED)
    add_optional_dependencies(
        metadata,
        {},
        declared=True,
        own=extras_table("setup.py", "extras"),
        read=ExtrasClaim(parsed),
    )
    assert _claims(metadata)[1] == parsed


def test_a_base_with_no_location_takes_the_extras_key() -> None:
    metadata = ProjectMetadata(name="demo")
    base = cm.SourceRef(label="pyproject.toml", kind=cm.KIND_MANIFEST)
    metadata.provenance["dependencies"] = claim_entry(
        stated_claim("dependencies", base)
    )
    add_optional_dependencies(
        metadata, {}, declared=True, own=extras_table("pyproject.toml", "x")
    )
    (claim,) = _claims(metadata)
    assert claim.source is not None and claim.source.location == "x"


def test_every_claim_of_the_base_entry_is_kept() -> None:
    metadata = ProjectMetadata(name="demo")
    base = [
        stated_claim("dependencies", cm.SourceRef(label=label, kind=cm.KIND_MANIFEST))
        for label in ("setup.py", "setup.cfg")
    ]
    metadata.provenance["dependencies"] = claims_entry(*base)
    add_optional_dependencies(
        metadata, {}, declared=True, own=extras_table("pyproject.toml", "x")
    )
    assert [c.source.label for c in _claims(metadata) if c.source] == [
        "setup.py",
        "setup.cfg",
        "pyproject.toml",
    ]


@pytest.mark.parametrize("prior", [None, ""], ids=["absent", "empty"])
def test_no_base_entry_leaves_the_extras_claim_alone(prior: str | None) -> None:
    metadata = ProjectMetadata(name="demo")
    if prior is not None:
        metadata.provenance["dependencies"] = prior
    add_optional_dependencies(
        metadata, {}, declared=True, own=extras_table("pyproject.toml", "x")
    )
    assert len(_claims(metadata)) == 1


@pytest.mark.parametrize(
    "prior",
    ["Source: pyproject.toml | Field: base", cm.ClaimText("Basis: unknown")],
    ids=["text", "unreadable-claim"],
)
def test_a_base_entry_with_no_claim_is_an_internal_error(prior: str) -> None:
    """Every reader records a claim before it joins the extras."""
    metadata = ProjectMetadata(name="demo", provenance={"dependencies": prior})
    with pytest.raises(InternalError, match="keeps no claim"):
        add_optional_dependencies(
            metadata, {}, declared=True, own=extras_table("pyproject.toml", "x")
        )


def test_a_claim_with_no_source_is_an_internal_error() -> None:
    with pytest.raises(InternalError, match="no source"):
        optional._source(cm.Claim(field="dependencies"))


def test_claims_stand_only_for_the_entry_recorded_with_them() -> None:
    metadata = _base("pyproject.toml")
    assert _claims(metadata)
    metadata.provenance["dependencies"] = "Source: by hand"
    assert metadata.stated_dependencies_claims() is None
