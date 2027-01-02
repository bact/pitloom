# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A long dependency list is resolved and grouped in time linear in its length.

See also: tests/_linear_time.py (the measure), tests/assemble/test_dep_name.py
and tests/assemble/test_dep_locked_several.py (what the groups hold).
"""

from __future__ import annotations

import pytest

from pitloom.assemble.spdx3._dep_groups import Declared, group_dependencies
from pitloom.assemble.spdx3._dep_installed_version import held_to_the_project
from pitloom.assemble.spdx3._dep_misnamed import MisnamedFolders
from pitloom.assemble.spdx3.deps_installed import VERSION_FROM_PIN
from tests._linear_time import assert_linear_time


def _lines(size: int) -> str:
    """Pins of as many packages, about *size* characters."""
    return "\n".join(f"pkg-{i}==1.0" for i in range(size // 13))


def _pins(text: str) -> list[Declared]:
    return [
        Declared(line, line.partition("==")[0], "1.0", VERSION_FROM_PIN, None)
        for line in text.splitlines()
    ]


def test_pins_of_many_packages_are_held_to_the_project_in_linear_time() -> None:
    def run(text: str) -> None:
        pins = _pins(text)
        assert held_to_the_project(pins, {}) == tuple(pins)

    assert_linear_time(run, _lines, 2_000)


def test_the_folders_of_many_packages_are_settled_in_linear_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without the look in the environment, which is one per package."""
    monkeypatch.setattr(MisnamedFolders, "_fits", lambda *_: ())

    def run(text: str) -> None:
        pins = _pins(text)
        assert MisnamedFolders(["demo"]).settle(pins) == tuple(pins)

    assert_linear_time(run, _lines, 2_000)


def test_many_releases_of_one_package_are_grouped_in_linear_time() -> None:
    def run(text: str) -> None:
        pins = text.splitlines()
        assert len(group_dependencies(pins, "demo").groups) == len(pins)

    assert_linear_time(
        run, lambda n: "\n".join(f"pkg==1.{i}" for i in range(n // 9)), 4_000
    )


def test_the_strings_of_one_release_are_one_group_named_by_the_first() -> None:
    """In the order the list has them, whatever stands between them."""
    groups = group_dependencies(
        ["Loom_A==1.0", "loom-b==1", "loom-a==2.0", "loom.a==1.0.0", "loom-b===x"],
        "demo",
    ).groups
    assert [(one.name, one.version, len(one.declared)) for one in groups] == [
        ("Loom_A", "1.0", 2),
        ("loom-b", "1", 1),
        ("loom-a", "2.0", 1),
        ("loom-b", "x", 1),
    ]
