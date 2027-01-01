# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests of the variant a notice above a whole GPL, LGPL or AGPL text states.

See also: test_license_statement_licenseid.py (LicenseID's own reading) and
tests/assemble/test_license_variant_above_routes.py (each route).
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest
from licenseid import LicenseDetector, get_default_db_path

from pitloom.extract._license_statement import ID, StatementSource, read_statement
from pitloom.extract._license_variant_above import variant_above
from tests._linear_time import assert_linear_time

pytestmark = pytest.mark.platform

_NAMES = {
    "GPL-2.0": "General Public License",
    "GPL-3.0": "General Public License",
    "LGPL-2.0": "Library General Public License",
    "LGPL-2.1": "Lesser General Public License",
    "LGPL-3.0": "Lesser General Public License",
    "AGPL-3.0": "Affero General Public License",
}
_COPYRIGHT = "Copyright (C) 2020 Ann Example\n\n"
_TITLE = "GNU GENERAL PUBLIC LICENSE\n   Version 2, June 1991\n\n Copyright"
_LATER, _ONLY = "GPL-2.0-or-later", "GPL-2.0-only"


_OR_LATER = "either version {} of the License, or\n(at your option) any later version."


@pytest.mark.parametrize(
    ("above", "below", "stated"),
    [
        ("Under GPLv2+.", "Demo itself is under version 2 only.", None),
        ("Under GPLv2+.", "This program is under GPL-2.0-only.", None),
        ("Under GPLv2+.", "Under version 2 of the License only.", None),
        ("Under GPLv2+.", "Demo is under version 2 of the GPL only.", None),
        ("Under GPLv2+.", "Demo is only under the GPLv2.", None),
        ("Under GPLv2+.", "Under version 2, not any later version.", None),
        ("Under GPLv2+.", "Demo is under GPL v. 2 only.", None),
        ("Under GPLv2+.", "Under version 2, and no later version.", None),
        ("Under GPLv2+.", "Under version 2\n\nonly", None),
        (
            "Under GPLv2+.",
            "Only under the terms of the GNU General Public License, version 2.",
            None,
        ),
        ("Under GPLv2+.", "Under version 3 only.", _LATER),
        ("Under GPLv2+.", "Only Ann may say so. See version 2 of it.", _LATER),
        ("Under GPL-2.0-only.", "This program is under GPLv2+.", _ONLY),
    ],
)
def test_only_said_below_the_text_leaves_it_open(
    above: str, below: str, stated: str | None
) -> None:
    """The text shows a notice of a later version, and none that says ``only``."""
    text = f"{above}\n\n{_TITLE}\n\n{below}\n"
    assert variant_above(text, "GPL-2.0") == stated


def _version(licence: str) -> str:
    return licence.partition("-")[2].removesuffix(".0")


def _notice(licence: str, end: str) -> str:
    """The notice the text of *licence* tells an author to write."""
    return (
        f"{_COPYRIGHT}This program is free software; you can redistribute it and/or\n"
        f"modify it under the terms of the GNU {_NAMES[licence]} as\npublished by the "
        f"Free Software Foundation; {end.format(_version(licence))}\n\n"
        "This program is distributed in the hope that it will be useful,\n"
        "but WITHOUT ANY WARRANTY.\n\n"
    )


def _whole(licence: str) -> str:
    """The text of *licence*: its title, the words of its terms as LicenseID's
    database holds them, and how to apply it."""
    if not Path(get_default_db_path()).exists():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    details = LicenseDetector().db.get_license_details(f"{licence}-only")
    # a column of the database that LicenseID does not declare
    terms = cast("dict[str, object]", details).get("core_text")
    assert isinstance(terms, str) and terms
    title = f"GNU {_NAMES[licence].upper()}\nVersion {_version(licence)}, June 2007\n\n"
    apply = f"How to Apply These Terms\n\n{_notice(licence, _OR_LATER)}"
    return f"{title}{terms}\n\nEND OF TERMS AND CONDITIONS\n\n{apply}"


@pytest.mark.parametrize("licence", sorted(_NAMES))
def test_the_notice_above_a_whole_text_states_its_variant(licence: str) -> None:
    text = _whole(licence)
    later = _notice(licence, _OR_LATER)
    only = _notice(licence, "version {} of the License only.")
    for above, variant in (
        ("", None),
        (_COPYRIGHT, None),
        (_notice(licence, "version {} of the License."), None),
        (later, "or-later"),
        (only, "only"),
    ):
        read = read_statement(above + text, StatementSource("LICENSE", "LICENSE"))
        assert read is not None and read.outcome == "id", above
        assert read.expression == (f"{licence}-{variant}" if variant else licence)
        assert read.variant_stated is (variant is not None)
        ids = {f"{licence}-only", f"{licence}-or-later"}
        assert set(read.same_text) == ids - {read.expression}


@pytest.mark.parametrize(
    ("above", "stated"),
    [
        ("Under the GNU GPL, version 2 or any later version.", _LATER),
        ("Under the GNU GPL version 2.0 or (at your option) a later version.", _LATER),
        ("Under GPLv2+.", _LATER),
        ("Under GPL-2.0-or-later.", _LATER),
        ("Under the GNU General Public Licence v2 or newer.", _LATER),
        ("# Under the GNU GPL, version 2 or\n# any later version.\n#\n", _LATER),
        ("Under GPL-2.0-only.", _ONLY),
        ("License: GPLv2+", _LATER),
        ("This tool is licensed under the GPLv2+.", _LATER),
        ("Released under the terms of the GPL v2 or later.", _LATER),
        ("Demo is released under the terms of the GPL v2 or later.", None),
        ("Under the GPL, version 2 only, as published by the FSF.", _ONLY),
        ("Under GPLv2+.\n\nThe GNU General Public License is below.", _LATER),
        ("Under GPLv2+.\nA copy of the GNU GPL is included below.", _LATER),
        ("Under GPLv2+.\nThe full text of the GPL version 2 follows:", _LATER),
        ("Under GPLv2+.\nA copy of the GNU GPL is included for foo below.", None),
        ("Under GPLv2+.\n\nThis program is under the GPL, version 2 or later", _LATER),
        # More is said of the variant than a notice says.
        ("This file is under the GPL v2, or a later version if Ann agrees.", None),
        ("Under the GPL, version 2 or later up to version 3.", None),
        ("Under the GPL, version 2 or 3 only.", None),
        ("Never under the GPL, version 2 or later.", None),
        ("License: GPL\nRequires: Python 2 or later", None),
        ("GPL, for GTK 2 or later.", None),
        # Beside a sentence on another licence or version, or on another work.
        ("Under GPLv2+.\nYou should have received a copy of the GNU AGPL.", None),
        ("Under GPLv2+.\nA copy of the GNU GPL version 3 is included below.", None),
        ("Under GPLv2+.\nhttps://www.gnu.org/licenses/lgpl-2.0.html", None),
        ("Under GPLv2+.\nSee <https://www.gnu.org/licenses/gpl-3.0.html>", None),
        ("Under GPLv2+.\nSee <https://www.gnu.org/licenses/gpl-2.0.html>", _LATER),
        (
            "Under GPLv2+.\n\nlibfoo is distributed in the hope that it will be "
            "useful, but WITHOUT ANY WARRANTY.",
            None,
        ),
        ("Under GPLv2+.\nhttps://www.gnu.org/licenses/3.0", None),
        # In a comment, or after a byte order mark.
        ("# Copyright (C) 2020 Ann Example\n#\n# Under GPLv2+.", _LATER),
        ("// Copyright (C) 2020 Ann Example\n// Under GPLv2+.", _LATER),
        ("/*\n * Copyright (C) 2020 Ann Example\n * Under GPLv2+.\n */", _LATER),
        ("-- Copyright (C) 2020 Ann Example\n-- Under GPLv2+.", _LATER),
        ("\ufeffUnder GPLv2+.", _LATER),
        ("\ufeff# Copyright (C) 2020 Ann Example\n# Under GPLv2+.", _LATER),
        # Quoted, doubted or a box to tick.
        ('"Under GPLv2+."', None),
        ("Under GPLv2+ (?)", None),
        ("( ) GPLv2+", None),
        ("(_) GPLv2+", None),
        ("\u2610 GPLv2+", None),
        # A name alone may be that of a part, of a licence or of an example.
        ("libfoo 1.3:\nThis library is under GPLv2+.", None),
        ("MPL-2.0\n\nGPLv2+", None),
        ("Example 1.1\n\nUnder GPLv2+.", None),
        # Of another work, a part or a time, or with an exception.
        ("Demo bundles libfoo.\n\nlibfoo is under GPLv2+.", None),
        ("libfoo (in vendor/libfoo)\n\nThis library is under GPLv2+.", None),
        ("Under the GPL, version 2.\n\nlibfoo:\nThis library is under GPLv2+.", None),
        ("Demo links with foo, which is under GPLv2+.", None),
        ("The documentation is under GPLv2+.", None),
        ("src/ - GPLv2+", None),
        ("Under GPLv2+.\n\nAs a special exception, you may do more.", None),
        # No variant: nothing said, or an "only" of something else.
        ("Under the GPL, version 2.", None),
        ("GPL version 2 only applies to the code.", None),
        ("Python 2 or later.", None),
        ("Python 3 or later. Under the GPL, version 2.", None),
        # A sentence not known.
        ("When built with x, this program is under GPLv2+.", None),
        ("Add this notice to each file:\n\nThis program is under GPLv2+.", None),
        ("Under GPLv2+. Later versions are not permitted.", None),
        ("The GUI of this program is under GPLv2+.", None),
        ("The server is under GPLv2+.", None),
        ("Part of demo is under GPLv2+.", None),
        ("Nothing in this package is GPLv2+.", None),
        ("Demo is MIT.\n\nLicensed under GPLv2+.", None),
        ("It holds foo\n\nLicensed under GPLv2+, with foo.", None),
        # A heading, copyright lines and the paragraphs of a notice.
        ("Demo\nLicensed under GPLv2+", None),
        ("Demo version 1.3\nLicensed under GPLv2+", None),
        ("Demo - makes many things\nLicensed under GPLv2+", None),
        ("Demo - the server part\nLicensed under GPLv2+", None),
        ("# Demo v1.3.2\nLicensed under GPLv2+", None),
        ("My Own Demo Tool\nLicensed under GPLv2+", None),
        ("Demo, version 2 only\nLicensed under GPLv2+", None),
        ("Sample notice\nLicensed under GPLv2+", None),
        ("Demo is a tool\nLicensed under GPLv2+", None),
        ("Copyright (C) 1999 Free Software Foundation, Inc.\nUnder GPLv2+", _LATER),
        (
            "License: GPLv2 or later\nLicense URI: https://gnu.org/licenses/gpl.html",
            _LATER,
        ),
        ("Under the GPL version 2 or later (GPLv2+).", _LATER),
        ("Under GPLv2+.\nIf not, see <https://www.gnu.org/licenses/>.", _LATER),
        ("Under GPLv2+.\n51 Franklin St, Boston, MA 02110-1301 USA", _LATER),
        # A line goes on in the next one, where no full stop ends it.
        ("Under GPLv2+.\nIf not, see https://gnu.org/licenses\nFoo is not", None),
        ("Under GPLv2+.\nBoston, MA 02110-1301 USA\nFoo is under MIT", None),
        ("Under GPLv2+.\nhttps://h.example/licence", None),
        # A name may be one of a part; a line may be a condition.
        ("Server is under GPLv2+.", None),
        ("The server\nLicensed under GPLv2+.", None),
        ("Built with foo\nLicensed under GPLv2+.", None),
        ("Since version 1.3\nLicensed under GPLv2+.", None),
        ("Demo version 3\nLicensed under GPLv2+.", None),
        ("libfoo: ISC\nThis program is under GPLv2+.", None),
        ("Licensed under GPLv2+\n\nWithout any warranty", None),
        ("Licensed under GPLv2+\n\nAll rights reserved", _LATER),
        # Signs and letters that no form has.
        ("Licensed under GPLv2+ \u0e22\u0e01\u0e40\u0e27\u0e49\u0e19", None),
        ("- [ ] Under GPLv2+", None),
        ("~~Under GPLv2+~~", None),
        ("Under GPLv2+.\n\u0e22\u0e01\u0e40\u0e27\u0e49\u0e19 foo", None),
        ("Under GPLv2 only (GPLv2+).", None),
        ("Under the LGPL/GPL v2+.", None),
        ("Everything but foo is under GPLv2+.", None),
        ("Demo never is under GPLv2+.", None),
        (f"Under GPLv2+.\n\n{_TITLE}\n\nFoo is not.", None),
        ("Copyright (C) 1999 Free Software Foundation, Inc.", None),
        # Another licence, version, or a part of the work.
        ("Under the GPL, version 3 or later.", None),
        ("Under the GNU LGPL, version 2 or later.", None),
        ("Under the AGPL or the GPL, version 2 or later.", None),
        ("Files in lib are under the GPL, version 2 or later.", None),
        ("Under the GPL, version 2, not version 2 or later.", None),
        # Two that differ.
        ("Under GPLv2+.\n\nThe docs are under GPLv2 only.", None),
        ("Under GPLv2+.\n\nThe tests are under GPLv3+.", None),
        ("Under GPLv2+ or GPLv3 only.", None),
    ],
)
def test_what_a_notice_states(above: str, stated: str | None) -> None:
    assert variant_above(f"{above}\n\n{_TITLE}", "GPL-2.0") == stated


@pytest.mark.parametrize(
    ("text", "licence"),
    [
        (f"{_TITLE}\n\nUnder GPLv2+.", "GPL-2.0"),
        ("Under GPLv2+.\n\nA text with no title", "GPL-2.0"),
        (f"Under GPLv2+.\n\n{_TITLE}", "MIT"),
        (f"Under GPLv2+.\n\n{_TITLE}", "GPL-2.0-with-classpath-exception"),
        (f"A text: you may distribute verbatim copies. GPLv2+.\n\n{_TITLE}", "GPL-2.0"),
        (f"Under GPLv9+.\n\n{_TITLE}", "GPL-9.0"),
    ],
    ids=[
        "below",
        "no-title",
        "another-family",
        "exception",
        "in-a-text",
        "no-such-version",
    ],
)
def test_no_notice_above_a_text_of_the_family(text: str, licence: str) -> None:
    assert variant_above(text, licence) is None


@pytest.mark.parametrize(
    "shape",
    [
        "1.",
        "this program is ",
        "under gplv2+ ",
        "gnu general public license ",
        "gpl 2 of the ",
        "2 ",
        "\n",
        ". ",
        "\n#",
        "(  ",
        "<https://",
        "a",
    ],
)
def test_the_time_is_linear(shape: str) -> None:
    assert_linear_time(
        lambda text: variant_above(text, "GPL-2.0"),
        lambda size: shape * (size // len(shape)) + _TITLE,
        short=20_000,
    )


def test_another_version_of_a_short_name_is_seen() -> None:
    title = _TITLE.replace("GENERAL", "LESSER GENERAL").replace(
        "Version 2", "Version 3"
    )
    for beside, stated in (
        ("See https://www.gnu.org/licenses/lgpl-3.0.html", "LGPL-3.0-or-later"),
        ("See https://www.gnu.org/licenses/lgpl-2.1.html", None),
        ("A copy of the LGPLv2.1 is included below.", None),
    ):
        text = f"Under LGPLv3+.\n{beside}\n\n{title}"
        assert variant_above(text, "LGPL-3.0") == stated, beside
    text = f"Under LGPLv3+.\n\n{title}\n\nDemo is under LGPLv3 only."
    assert variant_above(text, "LGPL-3.0") is None


@pytest.mark.parametrize("licence", sorted(_NAMES))
@pytest.mark.parametrize(
    "versions",
    [
        "version {} only.",
        "version {} only of the License.",
        "only version {} of the License.",
        "version {} of the License, and no later version.",
        "version {} of the License (and only that version).",
        "version {} of the GNU General Public License only.",
    ],
)
def test_the_versions_a_notice_says_are_no_changed_term(
    licence: str, versions: str
) -> None:
    """Above a whole text, or at its end in place of the notice there."""
    text, notice = _whole(licence), _notice(licence, versions)
    below = text.replace(_notice(licence, _OR_LATER), notice)
    assert below != text
    for one in (notice + text, below):
        found = read_statement(one, StatementSource("LICENSE", "LICENSE"))
        assert found is not None
        assert found.outcome == ID
