# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.extract.project._field_agreement`.

See also: test_installed_reconcile.py and test_setuptools_merge_license.py,
its two callers' tests.
"""

from __future__ import annotations

import pytest

from pitloom.core.field_conflict import (
    ConflictCandidate,
    UntypedConflict,
    conflict_candidates,
)
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project._field_agreement import (
    add_conflict,
    conflict_text,
    disagree,
    gives_way,
    values_agree,
)


@pytest.mark.parametrize(
    ("value", "text"),
    [("1.0", "1.0"), (None, ""), ("", ""), (5, "5"), (["a"], "['a']")],
    ids=["string", "none", "empty", "int", "list"],
)
def test_conflict_text(value: object, text: str) -> None:
    """A string as it is, ``None`` as the empty string it compares as."""
    assert conflict_text(value) == text


@pytest.mark.parametrize(
    ("field", "a", "b", "agree"),
    [
        ("version", "1.0", "1.0.0", True),  # PEP 440, not SemVer
        ("version", "2.0", "1.0", False),
        ("license_name", "MIT License", "MIT", True),
        ("license_name", "UNKNOWN", "noassertion", True),  # one placeholder
        ("license_name", "UNKNOWN", "Apache-2.0", False),  # disagree's rule
        ("license_name", "NONE", "MIT", False),  # NONE is a statement
        ("license_name", "MIT", "Apache-2.0", False),
        ("license_name", None, "MIT", False),
        ("license_name", None, " ", True),
    ],
)
def test_values_agree(field: str, a: str | None, b: str | None, agree: bool) -> None:
    assert values_agree(field, a, b) is agree


@pytest.mark.parametrize(
    ("field", "a", "b", "conflict"),
    [
        ("name", "demo", "other", True),
        ("name", "demo", "Demo", False),  # PEP 503: one name
        ("name", "UNKNOWN", "demo", False),  # a placeholder never conflicts
        ("name", "demo", "UNKNOWN", False),  # either side
        ("name", " UNKNOWN ", "demo", False),  # stripped
        ("name", "UNKNOWN", "UNKNOWN", False),
        ("name", "unknown", "demo", True),  # exact upper case only
        ("version", "UNKNOWN", "1.0", False),
        ("license_name", "NOASSERTION", "MIT", False),
        ("license_name", "UNKNOWN", "NONE", False),
        ("license_name", "NONE", "MIT", True),  # none is a claim
        ("version", None, "1.0", False),  # absent: no candidate
        ("version", "1.0", " ", False),
    ],
)
def test_disagree(field: str, a: str | None, b: str | None, conflict: bool) -> None:
    """value-strength.md, rule 2 (ruled 2026-12-22, "UNKNOWN never
    conflicts"), and conflict.md, item 4."""
    assert disagree(field, a, b) is conflict


@pytest.mark.parametrize(
    ("field", "held", "other", "way"),
    [
        ("name", "UNKNOWN", "demo", True),
        ("name", "demo2", "demo", False),  # only the held side not one
        ("name", "UNKNOWN", "UNKNOWN", False),  # only the other side one
        ("name", "UNKNOWN", None, False),  # the other absent
        ("name", "UNKNOWN", "  ", False),
        ("name", None, "demo", False),  # the held absent
        ("version", "UNKNOWN", "1.0", True),
        ("license_name", "NOASSERTION", "NONE", True),  # none is a claim
        ("license_name", "UNKNOWN", "noassertion", False),
    ],
)
def test_gives_way(field: str, held: str | None, other: str | None, way: bool) -> None:
    """A placeholder gives way to a real or none value, not to another
    placeholder or an absent one."""
    assert gives_way(field, held, other) is way


@pytest.mark.parametrize(
    ("name", "license_id"),
    [
        ("GNU Free Documentation License v1.3", "GFDL-1.3"),
        (
            "GNU General Public License v2.0 w/Bison exception",
            "GPL-2.0-with-bison-exception",
        ),
        ("wxWindows Library License", "wxWindows"),
    ],
    ids=["assumed-only", "exception", "deprecated-ambiguous"],
)
def test_a_deprecated_id_agrees_with_its_list_name(name: str, license_id: str) -> None:
    """LicenseID reads a deprecated id's List name as the id."""
    assert values_agree("license_name", name, license_id)
    assert values_agree("license_name", license_id.lower(), name.upper())
    assert not values_agree("license_name", name, "MIT")


@pytest.mark.parametrize("version", ["GPL-2.0", "LGPL-2.1"])
def test_an_only_list_name_is_the_only_id_not_the_bare_one(version: str) -> None:
    """A deprecated bare id shares its List name with its ``-only``
    successor (``GNU General Public License v2.0 only``): the name is the
    ``-only`` id, which differs from the bare id as the two ids differ."""
    name = {
        "GPL-2.0": "GNU General Public License v2.0 only",
        "LGPL-2.1": "GNU Lesser General Public License v2.1 only",
    }[version]
    assert values_agree("license_name", name, f"{version}-only")
    assert not values_agree("license_name", name, version)
    assert not values_agree("license_name", f"{version}-only", version)


def _conflict(*sides: tuple[str, str]) -> UntypedConflict:
    candidates: list[ConflictCandidate] = [
        {"value": value, "role": "declared", "source": source}
        for value, source in sides
    ]
    return UntypedConflict(tuple(candidates))


def test_add_conflict_keeps_earlier_and_records_each_once() -> None:
    """A second producer adds after the first; a candidate both name is
    written once; the tuple a shallow copy shares is not changed."""
    first = _conflict(("MIT", "a"), ("Apache-2.0", "b"))
    second = _conflict(("MIT", "a"), ("BSD", "c"))
    original = ProjectMetadata(name="p", field_conflicts={"license": (first,)})
    copy = original.replace_with_fresh_containers()
    add_conflict(copy, "license", second)
    add_conflict(copy, "license", second)  # one held already: not twice
    assert copy.field_conflicts["license"] == (first, second)
    assert conflict_candidates(copy.field_conflicts["license"]) == [
        *first.candidates,
        second.candidates[1],
    ]
    assert original.field_conflicts["license"] == (first,)
    add_conflict(copy, "version", first)  # a key with none held
    assert copy.field_conflicts["version"] == (first,)
    assert "version" not in original.field_conflicts
