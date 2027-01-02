# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Words beside the text, the notice or the name of the licence stated, in its own
file: a notice of bundled code changes nothing, and words that restrict leave it open.

See also: test_license_parts_and_pages.py and test_license_names_with_versions.py.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from pitloom.extract._license_commons_clause import names_commons_clause
from pitloom.extract._license_creative_commons import with_creative_commons_ids
from pitloom.extract._license_file_name import pick_license_names
from pitloom.extract._license_notice import is_plain_notice
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_texts_held import beside_whole_texts
from pitloom.extract._license_words_beside import tells_licence_beside
from tests._root_licence import APACHE_TEXT, LGPL3_TEXT, MIT_TEXT, ROUTES, Sources, said

pytestmark = pytest.mark.platform

_APACHE_NOTICE = b"""
Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""
_PART = b"\n\nThe file demo/part.py has this notice:\n"
_NAMED = b"The code is licensed under the MIT License.\n\n"
_BAN = b"You may not use this software for any commercial purpose at all, in any way."
_NC = b"The model weights are licensed under CC BY-NC 4.0, as their authors ask for."
_GPL = b"The command line tool is under the GNU General Public License, version 3, too."
_OTHERS = (
    b"LICENSE.core (Apache 2.0) applies to all files, except for the models and"
    b" for the folder enterprise/, which has the Acme Enterprise License."
)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("licence", "files", "is_concluded"),
    [
        ("MIT", {"LICENSE": MIT_TEXT + _PART + _APACHE_NOTICE}, True),
        ("MIT", {"LICENSE": MIT_TEXT + _PART + _APACHE_NOTICE + _BAN}, False),
        ("MIT", {"LICENSE": _NAMED + b"Have fun with it, and tell us. " * 2}, True),
        ("MIT", {"LICENSE": _NAMED + _BAN}, False),
        ("MIT", {"LICENSE": _NAMED + _NC}, False),
        ("MIT", {"LICENSE": _NAMED + _GPL}, False),
        ("Apache-2.0", {"LICENSE": _APACHE_NOTICE}, True),
        ("Apache-2.0", {"LICENSE": _APACHE_NOTICE + _BAN}, False),
        ("Apache-2.0", {"LICENSE": _OTHERS, "LICENSE.core": APACHE_TEXT}, False),
    ],
    ids="bundled bundled-ban name ban nc gpl notice notice-ban except".split(),
)
def test_words_beside_the_licence_in_its_file(
    tmp_path: Path,
    route: str,
    licence: str,
    files: dict[str, bytes],
    is_concluded: bool,
) -> None:
    sources = Sources(
        f'license = "{licence}"\n', f"License-Expression: {licence}\n", files
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == ([licence] if is_concluded else [])
    assert licence in found.declared


@pytest.mark.parametrize("licence", ["LGPL-3.0-only", "LGPL-3.0-or-later"])
def test_the_text_of_either_variant_is_left_out(licence: str) -> None:
    text = LGPL3_TEXT.decode("utf-8")
    rest = ask_detector(
        lambda d: beside_whole_texts(d, f"Ask.\n\n{text}", [licence]), declared=True
    )
    assert rest is not None
    assert rest.startswith("Ask.") and len(rest) < len(text) / 2


@pytest.mark.parametrize("route", ROUTES)
def test_a_file_that_only_names_a_licence_and_restricts(
    tmp_path: Path, route: str
) -> None:
    """With no licence stated beside it, none is read from it."""
    found = said(ROUTES[route](tmp_path, Sources(files={"LICENSE": _NAMED + _BAN})))
    assert "MIT" not in (*found.declared, *found.concluded)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Found in LICENSE.core.", True),
        ("LICENSE.core applies to all files except for the models.", False),
        ("There is no warranty. See LICENSE.core.", True),
    ],
)
def test_a_pointer_in_a_sentence_that_denies(text: str, expected: bool) -> None:
    assert tells_licence_beside(text, ["Apache-2.0"], ["LICENSE.core"]) is expected


@pytest.mark.parametrize(
    ("licence", "text", "expected"),
    [
        ("EPL-1.0", "Licensed under the Eclipse Public License 1.0, see epl-v10", True),
        ("EPL-1.0", "Licensed under the EPL, as described in epl-v20.", False),
        (
            "Apache-2.0 OR BSD-3-Clause",
            "Under the Apache License, Version 2.0 or the BSD license. You may"
            " not use this file except in compliance with one of these two licenses.",
            True,
        ),
        (
            "Apache-2.0 WITH LLVM-exception",
            "Apache-2.0 WITH LLVM-exception: waive the conditions, but only in their"
            " entirety and only with respect to the Combined Software.",
            True,
        ),
        (
            "GPL-3.0-or-later",
            "GPL-3.0-or-later. It does not permit incorporating your program into"
            " proprietary programs.",
            True,
        ),
        ("MIT", "MIT License. Not for proprietary programs.", False),
        (
            "MIT",
            "MIT License. You must not claim that you wrote it. This notice may not be"
            " removed or altered.",
            True,
        ),
        ("MIT", "MIT License. It may not be altered.", False),
        (
            "Apache-2.0",
            "Apache-2.0. You may not use this file except in compliance with the"
            " Apache license.",
            True,
        ),
    ],
    ids=(
        "epl-10 epl-20 one-of-two llvm gpl-end proprietary origin altered apache"
    ).split(),
)
def test_words_of_the_licence_itself(licence: str, text: str, expected: bool) -> None:
    assert tells_licence_beside(text, [licence], []) is expected


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        ("by-sa/3.0/us/", "CC-BY-SA-3.0"),
        ("by-sa/4.0/deed.pt-br", "CC-BY-SA-4.0"),
        ("by-sa/3.0/deed.en_US", "CC-BY-SA-3.0"),
        ("by/3.0/igo/legalcode", "CC-BY-3.0"),
        ("by/4.0/", "CC-BY-4.0"),
        ("by/4.0/legalcode.txt", "CC-BY-4.0"),
    ],
)
def test_the_page_of_a_country_or_in_a_language(page: str, expected: str) -> None:
    text = f"See https://creativecommons.org/licenses/{page} for it"
    assert with_creative_commons_ids(text) == f"See {expected} for it"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Copyright (c) 2020 H2O.ai, Inc - All Rights Reserved", True),
        ("Copyright 2021 iterative.ai", True),
        ("Copyright 2021 Ann. See acme.com for the terms", False),
    ],
)
def test_a_holder_with_the_name_of_a_host(line: str, expected: bool) -> None:
    assert is_plain_notice(line) is expected


def test_files_on_how_to_take_part_hold_no_licence() -> None:
    names = ["LICENSE", "CONTRIBUTING.rst", "HISTORY.md"]
    assert pick_license_names(names, names) == ["LICENSE"]


@pytest.mark.parametrize("unit", ["&__;", "<!---->", "<b>", "&#", "<a ", "_"])
def test_the_clause_is_looked_for_in_linear_time(unit: str) -> None:
    started = time.monotonic()
    text = f"creative{unit * 12}commons{unit * 12}x " * 400
    assert not names_commons_clause(text)
    assert time.monotonic() - started < 2


@pytest.mark.parametrize("unit", ["&nbsp;", "<!---->", "<b>", "&", "<", "_", "\n# "])
def test_what_may_part_the_words_of_the_clause(unit: str) -> None:
    assert names_commons_clause(f"Commons{unit * 2}Clause")
