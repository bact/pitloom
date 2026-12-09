# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the claim form of a dependency package's provenance
(:mod:`pitloom.assemble.spdx3._dep_claims`): the edge on the package, the
version by where it came from, the explicit-pin rule, and entries of
today's form a library caller set.

See also: tests/assemble/test_deps_claim_form.py (the SBOM a project
gives).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.assemble.spdx3._dep_claims import dependency_entries, is_lock_listing
from pitloom.assemble.spdx3._dep_groups import Declared, DependencyGroup
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin, lock_provenance

_MANIFEST = claims_entry(
    cm.Claim(
        field="dependencies",
        source=cm.SourceRef(
            label="pyproject.toml",
            kind=cm.KIND_MANIFEST,
            location=("project.dependencies", "project.optional-dependencies"),
        ),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
)
_UV = lock_provenance(LockOrigin("uv.lock", "resolved_lockfile", "poetry.lock"))
_PINS = lock_provenance(LockOrigin("requirements.txt", "pinned_requirements"))


def _group(*ways: str | None, name: str = "idna") -> DependencyGroup:
    declared = tuple(
        Declared(f"{name}>=1", name, "3.10", way, None)  # type: ignore[arg-type]
        for way in ways
    )
    return DependencyGroup(name, "3.10", declared)


def _claims(entry: str) -> tuple[cm.Claim, ...]:
    assert isinstance(entry, ClaimEntry)
    return entry.claims


def test_a_declared_package_copies_the_list_claim() -> None:
    entries = dependency_entries(_group("lock"), _MANIFEST, _UV, conflict=False)
    assert entries["dependencies"] is _MANIFEST


def test_a_lock_only_package_names_its_record() -> None:
    entries = dependency_entries(_group("pin"), _UV, "unused", conflict=False)
    (edge,) = _claims(entries["dependencies"])
    assert (edge.package, edge.note, edge.field) == (
        "idna",
        "supersedes poetry.lock",
        "dependencies",
    )
    (version,) = _claims(entries["version"])
    assert version.source == cm.SourceRef(
        label="uv.lock", kind=cm.KIND_LOCK_FILE, location="version"
    )
    assert (version.package, version.note, version.rule) == ("idna", None, None)


def test_a_pin_file_names_no_version_key() -> None:
    entries = dependency_entries(_group("pin"), _PINS, "unused", conflict=False)
    (version,) = _claims(entries["version"])
    assert version.source == cm.SourceRef(
        label="requirements.txt", kind=cm.KIND_PIN_FILE
    )


@pytest.mark.parametrize(("conflict", "rule"), [(False, None), (True, "explicit-pin")])
def test_a_version_from_the_lock(conflict: bool, rule: str | None) -> None:
    entries = dependency_entries(_group("lock"), _MANIFEST, _UV, conflict=conflict)
    (version,) = _claims(entries["version"])
    assert (version.source.kind if version.source else None) == cm.KIND_LOCK_FILE
    assert (version.package, version.rule) == ("idna", rule)


@pytest.mark.parametrize(("conflict", "rule"), [(False, None), (True, "explicit-pin")])
def test_an_exact_pin_is_parsed_from_the_list(conflict: bool, rule: str | None) -> None:
    entries = dependency_entries(_group("pin"), _MANIFEST, _UV, conflict=conflict)
    (version,) = _claims(entries["version"])
    assert (version.method, version.rule, version.package) == (cm.PARSED, rule, None)
    assert version.source == _claims(_MANIFEST)[0].source


def test_a_pin_wins_over_a_lock_in_one_group() -> None:
    entries = dependency_entries(_group("lock", "pin"), _MANIFEST, _UV, conflict=False)
    assert _claims(entries["version"])[0].method == cm.PARSED


def test_a_pin_of_a_list_of_two_files_has_no_entry() -> None:
    """Which file holds the pin is not known: no entry, as before."""
    two = claims_entry(
        *_claims(_MANIFEST),
        cm.Claim(
            field="dependencies",
            source=cm.SourceRef(label="setup.cfg", kind=cm.KIND_MANIFEST),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
        ),
    )
    assert "version" not in dependency_entries(_group("pin"), two, _UV, conflict=False)


def test_a_version_from_the_environment_keeps_the_note() -> None:
    entries = dependency_entries(_group("environment"), _MANIFEST, _UV, conflict=False)
    assert entries["version"] == (
        "Version resolved: Build-time environment (importlib.metadata)"
    )


def test_no_version_no_entry() -> None:
    assert dependency_entries(_group(None), _MANIFEST, _UV, conflict=False) == {
        "dependencies": _MANIFEST
    }


@pytest.mark.parametrize("way", ["pin", "lock"])
def test_entries_a_caller_set_in_todays_form(way: str) -> None:
    """A library caller's strings are copied: no claims to take from."""
    entries = dependency_entries(
        _group(way), "Source: my list", "Source: lock file", conflict=False
    )
    assert entries["dependencies"] == "Source: my list"
    expected = {"pin": None, "lock": "Version resolved: Project lock file"}[way]
    assert entries.get("version") == expected


@pytest.mark.parametrize(
    ("entry", "expected"),
    [(_UV, True), (_PINS, True), (_MANIFEST, False), ("Source: uv.lock", False)],
)
def test_is_lock_listing(entry: str, expected: bool) -> None:
    assert is_lock_listing(entry) is expected


def test_a_claim_with_no_source_is_an_internal_error() -> None:
    entry = ClaimEntry("x")
    entry.claims = (cm.Claim(field="dependencies"),)
    with pytest.raises(InternalError):
        is_lock_listing(entry)


@pytest.mark.parametrize("name", ["a|b", "a\nb", "a\x1bb"])
def test_attacker_text_in_a_package_name_stays_one_value(name: str) -> None:
    """A package name read from a lock goes through the claim writer: no
    pipe or line break adds a key or a line."""
    entries = dependency_entries(_group("pin", name=name), _UV, "", conflict=False)
    text = entries["dependencies"]
    assert "\n" not in text and "\x1b" not in text
    assert not cm.parse_claim_string(text, field="dependencies").problems
