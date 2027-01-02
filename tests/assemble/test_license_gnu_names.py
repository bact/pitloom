# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A GNU licence stated by its name, in full or short: its version, and whether a
later one may be used, are read, so they are never guessed beside its text.

See also: test_license_variant_above_routes.py (the notice above a text).
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.config import PitloomConfig
from pitloom.extract._license_gnu_names import (
    _abbreviated,
    is_variant_unread,
    respelled,
    says_later,
)
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_value_beside import names_another_licence
from tests._installed_dependency import demo_project, install, package_id
from tests._root_licence import (
    LGPL3_TEXT,
    LGPL_TEXT,
    ROUTES,
    Said,
    Sources,
    graph_of_sbom,
    said,
    write_project,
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
        ("GPL v3 or later, see LICENSE", "GPL-3.0-or-later"),
        ("GPL v3 or later; see the file LICENSE", "GPL-3.0-or-later"),
        ("GNU GPL v3 or later see licence", "GPL-3.0-or-later"),
        ("GPL v3 only License (see LICENSE)", "GPL-3.0-only"),
        ("GNU General Public License v3 or greater", "GPL-3.0-or-later"),
        ("GNU General Public License v3 +", "GPL-3.0-or-later"),
        ("GNU GPL, version 3 or a later version", "GPL-3.0-or-later"),
        ("GPL v2 or later versions", "GPL-2.0-or-later"),
        ("GNU AGPL v3 and later", "AGPL-3.0-or-later"),
        ("GPL v3 plus", "GPL-3.0-or-later"),
        ("gplv3-plus", "GPL-3.0-or-later"),
        ("gpl-3-plus", "GPL-3.0-or-later"),
        ("lgpl-2.1-plus", "LGPL-2.1-or-later"),
        ("GPLv3plus", "GPL-3.0-or-later"),
        ("GPL v3 (+)", "GPL-3.0-or-later"),
        ("gplv2orlater", "GPL-2.0-or-later"),
        ("gpl-3-plus-acme", None),
        ("GPL v3 or posterior", "GPL-3.0-or-later"),
        ("GNU General Public License v3 (GPLv3) or later", "GPL-3.0-or-later"),
        ("GNU General Public License v3 (GPLv3+)", "GPL-3.0-or-later"),
        ("GNU General Public License (GPLv3+)", "GPL-3.0-or-later"),
        ("GNU Lesser General Public License v2.1 (LGPLv2.1)", "LGPL-2.1"),
        ("GPL, v. 3 or later", "GPL-3.0-or-later"),
        ("GPL ver. 3 or later", "GPL-3.0-or-later"),
        ("GNU/GPL v3 or later", "GPL-3.0-or-later"),
        ("GPL v3 plus Acme terms", None),
        ("GPL v2 (GPLv3) or later", None),
        ("GPL v3 (LGPLv3) or later", None),
        ("GPL v2 and later MIT", None),
        ("GPL (>= 2)", "GPL-2.0-or-later"),
        ("General Public License version >= 3", "GPL-3.0-or-later"),
        ("GNU Lesser GPL \u2265 v2.1", "LGPL-2.1-or-later"),
        ("GPL (>= 2) or Acme", None),
        ("GNU General Public License v3 later", None),
        ("any later version of the GNU General Public License v3", None),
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


@pytest.mark.parametrize("route", ["directory", "hook", "wheel"])
@pytest.mark.parametrize(
    ("value", "concluded"),
    [
        ("GNU Lesser General Public License v3 later", []),
        ("any later version of the GNU Lesser GPL v3", []),
        ("GNU LGPL v3 or later, non-commercial use only", []),
        ("GNU LGPL v3 or above for Acme", []),
        ("LGPLv3 or later, non-commercial use only", []),
        ("any later version of the LGPLv3", []),
        ("GNU LGPLv3+ (non-commercial)", []),
        ("GNU LGPL v3 and up", []),
        ("GNU LGPL 3 or-greater", []),
        ("GNU LGPL v3 or any version after", []),
        ("GNU LGPL starting with version 3", []),
        ("GNU LGPL v3 (+)", ["LGPL-3.0-or-later"]),
        ("GNU LGPL v3 plus", ["LGPL-3.0-or-later"]),
        ("Proprietary, not LGPL v3 or later", []),
        ("not under the GNU LGPL v3 or later", []),
        ("GNU LGPL v3 onwards", []),
        ("GNU LGPL v3; copyright 2020 onwards Acme", ["LGPL-3.0-only"]),
        ("GNU Lesser Public License v3 or later", ["LGPL-3.0-or-later"]),
        ("GNU LGPL v3+ License", ["LGPL-3.0-or-later"]),
        ("GNU LGPL v3 or any later version of the license", ["LGPL-3.0-or-later"]),
        ("at least GNU LGPL v3", []),
        ("GNU LGPL (> 2)", []),
        ("GNU LGPL v3 or any subsequent version", []),
        ("GNU LGPL, not just v3 but later versions", []),
        ("GNU LGPL v3 only, never later", ["LGPL-3.0-only"]),
        # says that no later one may be used
        ("GNU LGPL v3, not any later LGPL version", ["LGPL-3.0-only"]),
        ("GNU LGPL v3, no later version", ["LGPL-3.0-only"]),
        ("GNU LGPL v3 and not any later version", ["LGPL-3.0-only"]),
        # speaks of no GNU licence
        ("Acme 3 or later", ["LGPL-3.0-only"]),
    ],
)
def test_a_later_version_in_words_not_read_leaves_the_licence_open(
    tmp_path: Path, route: str, value: str, concluded: list[str]
) -> None:
    """Never that version *only*, which the convention would give."""
    sources = Sources(
        f'license = {{text = "{value}"}}\n',
        f"License: {value}\n",
        {"LICENSE": LGPL3_TEXT},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == concluded


@pytest.mark.parametrize(
    ("value", "concluded"),
    [
        ("GNU LGPL v3, no later version", []),
        ("LGPLv3 for Acme only", []),
        ("GNU LGPL v3, see the site", ["LGPL-3.0-or-later"]),
    ],
)
def test_the_convention_or_later_is_not_used_beside_words_against_it(
    tmp_path: Path, value: str, concluded: list[str]
) -> None:
    table = f'license = {{text = "{value}"}}\n'
    write_project(tmp_path, Sources(table, "", {"LICENSE": LGPL3_TEXT}))
    config = PitloomConfig(license_variant="or-later")
    sbom = generate_project_sbom(tmp_path, pitloom_config=config)
    assert said(graph_of_sbom(sbom)).concluded == concluded


def test_a_free_documentation_licence_in_words_not_read() -> None:
    value = _statement("GNU Free Documentation License v1.3 or later, for Acme")
    assert is_variant_unread([value], "GFDL-1.3-only")
    assert not is_variant_unread([value], "GFDL-1.3-or-later")
    read = _statement("GNU Free Documentation License v1.3 or later")
    assert not is_variant_unread([read], "GFDL-1.3-only")


def test_a_licence_that_is_denied_with_its_later_versions() -> None:
    value = _statement("not GPL v3 or later")
    assert is_variant_unread([value], "GPL-3.0-only")
    assert is_variant_unread([value], "GPL-3.0-or-later")


@pytest.mark.parametrize(
    "words",
    [
        "not only GPL v3 but later",
        "GNU GPL, not just GPL v3 but any later version",
        "GPL not just GNU GPL v3 but newer",
    ],
)
def test_not_only_one_version_denies_no_licence(words: str) -> None:
    value = _statement(words)
    assert is_variant_unread([value], "GPL-3.0-only")
    assert not is_variant_unread([value], "GPL-3.0-or-later")


@pytest.mark.parametrize(
    ("value", "is_denied"),
    [
        ("not GPL v3", True),
        ("This is not under the GPL v3", True),
        ("GPL v3, not LGPL", False),
        ("not only GPL v3", False),
    ],
)
def test_a_name_that_is_denied(value: str, is_denied: bool) -> None:
    assert is_variant_unread([_statement(value)], "GPL-3.0-only") is is_denied


def test_an_exception_is_no_conflict_with_another_classifier(tmp_path: Path) -> None:
    text = "GNU General Public License, version 2 with Classpath exception"
    osi = "License :: OSI Approved ::"
    names = f'"{osi} GNU General Public License (GPL)", "{osi} MIT License"'
    table = f'license = {{text = "{text}"}}\nclassifiers = [{names}]\n'
    found = said(ROUTES["directory"](tmp_path, Sources(table, "", {})))
    assert (found.concluded, found.conflicts) == ([], [])
    assert "MIT" in found.declared


@pytest.mark.parametrize("route", ["directory", "wheel"])
@pytest.mark.parametrize(
    ("value", "tag"),
    [
        ("version 2 or later", "GPL-2.0-only"),
        ("version 3 or later", "GPL-3.0-or-later WITH GCC-exception-3.1"),
        ("version 3 or later", "GPL-3.0-only OR MIT"),
    ],
    ids=["variant", "exception", "choice"],
)
def test_a_name_does_not_settle_what_a_file_says(
    tmp_path: Path, route: str, value: str, tag: str
) -> None:
    value = f"GNU General Public License, {value}"
    name = "License :: OSI Approved :: GNU General Public License (GPL)"
    sources = Sources(
        f'license = {{text = "{value}"}}\nclassifiers = ["{name}"]\n',
        f"License: {value}\nClassifier: {name}\n",
        {"LICENSE": f"SPDX-License-Identifier: {tag}\n".encode()},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == []
    assert any(value in sides for sides in found.conflicts)


def test_a_variant_that_is_stated_beside_words_not_read(tmp_path: Path) -> None:
    value = "GNU LGPL v3 or later, see the site"
    sources = Sources(
        f'license = {{text = "{value}"}}\n',
        "",
        {
            "LICENSE": LGPL3_TEXT,
            "COPYING": b"SPDX-License-Identifier: LGPL-3.0-or-later\n",
        },
    )
    found = said(ROUTES["directory"](tmp_path, sources))
    assert found.concluded == ["LGPL-3.0-or-later"]


def test_the_patterns_take_no_time_of_a_long_value() -> None:
    parts = [
        "gpl ",
        "gpl, ",
        "gpl v3 ",
        "gpl or ",
        "gpl >= ",
        "gpl (v",
        "no a ",
        "3 ",
        "not ",
    ]
    start = time.monotonic()
    for part in [*parts, " ", ",", "gnu "]:
        text = part * 20_000
        assert not says_later(text + "x") or ">=" in part
        assert _abbreviated("gpl" + text)
    assert time.monotonic() - start < 20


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


@pytest.mark.parametrize("route", ["directory", "wheel"])
@pytest.mark.parametrize("of_text", ["GPL-2.0-only", "GPL-3.0-only"])
def test_a_name_does_not_settle_an_exception(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, of_text: str
) -> None:
    """The exception that the value states is not lost for the classifier."""
    name = "License :: OSI Approved :: GNU General Public License (GPL)"
    value = "GNU General Public License, version 2 with Classpath exception"
    text = ask_detector(lambda d: d.db.get_search_text(of_text))
    assert text
    sources = Sources(
        f'license = {{text = "{value}"}}\nclassifiers = ["{name}"]\n',
        f"License: {value}\nClassifier: {name}\n",
        {"LICENSE": text.encode()},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert value in found.declared and found.concluded == []
    assert any(value in sides for sides in found.conflicts)
    assert [r for r in caplog.records if r.levelname == "WARNING"]


@pytest.mark.parametrize(
    ("value", "beside", "another"),
    [
        ("GNU GPL v3 with GCC exception", "GPL-3.0-only", True),
        ("GNU GPL v3 WITH Classpath-exception-2.0", "GPL-3.0-only", True),
        (
            "GNU GPL v3 WITH Classpath-exception-2.0",
            "GPL-3.0-only WITH Classpath-exception-2.0",
            False,
        ),
        (
            "GNU GPL v2 WITH Classpath-exception-2.0",
            "GPL-3.0-only WITH Classpath-exception-2.0",
            True,
        ),
    ],
)
def test_an_exception_beside_a_name(value: str, beside: str, another: bool) -> None:
    declared = [_statement("GNU General Public License"), _statement(beside)]
    assert names_another_licence(_statement(value), declared) is another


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
