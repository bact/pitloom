# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A GNU licence stated by its name, in full or short: its version, and whether a
later one may be used, are read, so they are never guessed beside its text.

See also: test_license_variant_above_routes.py (the notice above a text).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.extract._license_declared import names_another_licence
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_words import respelled
from tests._installed_dependency import demo_project, install, package_id
from tests._root_licence import (
    LGPL3_TEXT,
    LGPL_TEXT,
    ROUTES,
    Said,
    Sources,
    graph_of_sbom,
    said,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_NAMES = {
    "GPL-2.0": ("GPL", "GNU GPL", "GNU General Public License"),
    "GPL-3.0": ("GPL", "GNU General Public Licence", "The GNU General Public License"),
    "LGPL-2.1": ("LGPL", "GNU Lesser GPL", "GNU Lesser General Public License"),
    "LGPL-3.0": ("LGPL", "Library GPL", "Lesser General Public License"),
    "AGPL-3.0": ("AGPL", "GNU Affero GPL", "GNU Affero General Public License"),
    "GFDL-1.3": ("GFDL", "GNU FDL", "GNU Free Documentation License"),
}
_WAYS = {
    "": ("{name} v{number}", "{name}, version {number}", "{name} (version {number})"),
    "-only": ("{name} version {number} only", "{name} (v{number} only)"),
    "-or-later": (
        "{name} v{number} or later",
        "{name} v{number}+",
        "{name}, version {number} or later",
        "{name}, Version {number}, or later",
        "{name} version {number} or any later version",
        "{name} version {number} or (at your option) any later version",
        "{name} version {number} or newer",
        "{name} version {number} or any higher version",
        "{name} (version {number} or later)",
    ),
}


def _statement(value: str) -> LicenseStatement:
    found = read_statement(value, StatementSource("license"))
    assert found is not None
    return found


def _read(value: str) -> str | None:
    """The licence of *value*, as written or respelled."""
    found: LicenseStatement | None = _statement(value)
    assert found is not None
    if found.expression is None:
        found = respelled(found)
    return None if found is None else found.expression


@pytest.mark.parametrize("variant", _WAYS)
@pytest.mark.parametrize("bare", _NAMES)
def test_a_name_and_its_variant(bare: str, variant: str) -> None:
    number = bare.partition("-")[2].removesuffix(".0")
    written = [
        way.format(name=name, number=number)
        for name in _NAMES[bare]
        for way in _WAYS[variant]
    ]
    assert {one: _read(one) for one in written} == dict.fromkeys(
        written, bare + variant
    )


@pytest.mark.parametrize(
    ("value", "licence"),
    [
        ("GNU General Public License (GPL) version 3 or later", "GPL-3.0-or-later"),
        ("GNU Free Documentation License (GFDL) v1.3 only", "GFDL-1.3-only"),
        ("Licensed under the GNU GPL version 3 or later", "GPL-3.0-or-later"),
        ("released under the terms of the GPL v2 or later", "GPL-2.0-or-later"),
        ("GPL v3 or later (see COPYING)", "GPL-3.0-or-later"),
        ("GNU Lesser GPL v3+, see the file LICENSE.txt", "LGPL-3.0-or-later"),
        ("GPLv2 or later. See the LICENSE file.", "GPL-2.0-or-later"),
        ("GNU FDL 1.3 or later (see LICENSE for more details)", "GFDL-1.3-or-later"),
        ("GNU General Public License v3 or greater", "GPL-3.0-or-later"),
        ("GPL v3 or later, see me for other terms", None),
        ("GPL v2 or later (see FLOSS-EXCEPTION)", None),
        ("GPL v2, see LICENSE-EXCEPTION", None),
        ("GPL v3, see AGPL-3.0", None),
        (
            "Licensed under the GNU General Public License, version 3 or later, "
            "non-commercial use only",
            None,
        ),
        ("GNU GPL v3 or later (non-commercial use only)", None),
        ("MIT or higher", None),
        ("GPL v3 or later for students, see LICENSE", None),
        ("Not licensed under the GPL v3", None),
        ("MIT (see LICENSE)", None),
        ("GNU General Public License", None),
        ("GNU General Public License (see LICENSE)", None),
        ("GNU General Public License version 3, not for sale", None),
        ("GNU General Public License, version 2 with an exception", None),
        ("GNU General Public License (LGPL) version 3", None),
        ("Acme General Public License version 3 or later", None),
    ],
)
def test_what_is_more_or_less_than_a_name(value: str, licence: str | None) -> None:
    assert _read(value) == licence


_LATER = "GNU Lesser General Public License, version {} or later"


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("value", "text", "concluded"),
    [
        (_LATER.format("3"), LGPL3_TEXT, "LGPL-3.0-or-later"),
        (_LATER.format("2.1"), LGPL_TEXT, "LGPL-2.1-or-later"),
        (_LATER.format("2.1"), LGPL3_TEXT, None),
    ],
    ids=["3", "2.1", "differs"],
)
def test_a_later_version_is_not_lost_beside_the_text(
    tmp_path: Path, route: str, value: str, text: bytes, concluded: str | None
) -> None:
    sources = Sources(
        f'license = {{text = "{value}"}}\n', f"License: {value}\n", {"LICENSE": text}
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == ([] if concluded is None else [concluded])


@pytest.mark.parametrize("route", ["directory", "wheel"])
@pytest.mark.parametrize(
    ("value", "text", "conflicts"),
    [
        (_LATER.format("2.1"), LGPL3_TEXT, True),
        ("GNU Lesser GPL v2.1, see COPYING", LGPL3_TEXT, True),
        (_LATER.format("3"), LGPL3_TEXT, False),
    ],
    ids=["full", "short", "same"],
)
def test_a_name_with_no_version_does_not_settle_two(
    tmp_path: Path, route: str, value: str, text: bytes, conflicts: bool
) -> None:
    """The classifier of the licence, beside a value and a text of two versions."""
    name = (
        "License :: OSI Approved :: GNU Library or Lesser General Public License (LGPL)"
    )
    sources = Sources(
        f'license = {{text = "{value}"}}\nclassifiers = ["{name}"]\n',
        f"License: {value}\nClassifier: {name}\n",
        {"LICENSE": text},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert any(value in sides for sides in found.conflicts) is conflicts
    assert (value in found.declared) is conflicts


@pytest.mark.parametrize(
    ("beside", "another"),
    [("GPL-2.0-only", True), ("GPL-3.0", False), ("LGPL-2.1-only", False)],
)
def test_only_the_same_licence_tells_of_the_version(beside: str, another: bool) -> None:
    value = _statement("GNU General Public License v3 or later")
    declared = [_statement("GNU General Public License"), _statement(beside)]
    assert names_another_licence(value, declared) is another


def test_a_dependency_by_its_header(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    value = _LATER.format("3")
    files = {"licenses/LICENSE": LGPL3_TEXT}
    monkeypatch.syspath_prepend(
        str(install(tmp_path / "site", f"License: {value}\n", files))
    )
    graph = graph_of_sbom(generate_project_sbom(demo_project(tmp_path), offline=True))
    found: Said = said(graph, package_id(graph))
    assert found.concluded == ["LGPL-3.0-or-later"]
