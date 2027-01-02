# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each spelling of a Creative Commons licence names that one, and no other of the
family, as a value and in a licence file."""

from __future__ import annotations

import pytest

from pitloom.extract._license_creative_commons import with_creative_commons_ids
from pitloom.extract._license_statement import StatementSource, read_statement
from pitloom.extract._license_value_beside import says_more
from pitloom.extract._license_value_names import names_one_of
from pitloom.extract._license_words_beside import tells_licence_beside

_CC = "Creative Commons"
#: By licence: spellings of its name.
_SPELLINGS = {
    "CC-BY-4.0": ["CC BY 4.0", "cc by", f"{_CC} Attribution 4.0 International"],
    "CC-BY-SA-4.0": [
        "CC BY-SA 4.0",
        "CC-BY-SA",
        f"{_CC} BY-SA v4.0",
        f"{_CC} Attribution-ShareAlike 4.0",
        f"{_CC} Attribution Share-Alike 4.0",
    ],
    "CC-BY-NC-4.0": ["CC BY NC", f"{_CC} Attribution-NonCommercial 4.0"],
    "CC-BY-ND-4.0": ["CC BY-ND 4.0", f"{_CC} Attribution-NoDerivs 4.0"],
    "CC-BY-NC-SA-4.0": [
        "CC BY-NC-SA 4.0",
        f"{_CC} Attribution-NonCommercial-ShareAlike",
    ],
    "CC-BY-NC-ND-4.0": [
        "CC BY-NC-ND 4.0",
        f"{_CC} Attribution-NonCommercial-NoDerivs 4.0",
        f"{_CC} Attribution Non-Commercial No Derivatives 4.0",
    ],
}


@pytest.mark.parametrize("licence", _SPELLINGS)
def test_a_spelling_names_one_licence_of_the_family(licence: str) -> None:
    for own, spellings in _SPELLINGS.items():
        for name in spellings:
            is_own = own == licence
            assert names_one_of(name, [licence]) is is_own, name
            text = f"Licensed under {name}. Ask Ann."
            assert tells_licence_beside(text, [licence], []) is is_own, name


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"{_CC} Attribution-NoDerivs 3.0 Unported, all.", "CC-BY-ND-3.0, all."),
        ("CC BY-SA 2.5 Generic", "CC-BY-SA-2.5"),
        ("CC BY 4.0 and CC BY-SA", "CC-BY-4.0 and CC-BY-SA"),
        ("a copy (cc) by Ann", "a copy (cc) by Ann"),
        ("CC BY-Acme", "CC-BY-Acme"),
        ("CC0 1.0", "CC0-1.0"),
        ("CC0-1.0 and /cc0/", "CC0-1.0 and /cc0/"),
        ("a CC0 Public Domain Dedication", "a CC0-1.0"),
        ("<http://creativecommons.org/publicdomain/zero/1.0/>", "<CC0-1.0>"),
        ("CC BY 4", "CC-BY-4.0"),
        ("CC BY-SA 4.0 Deed", "CC-BY-SA-4.0"),
        (f"{_CC} Attribution 4.0 International Public License", "CC-BY-4.0 License"),
        (f"{_CC} License Attribution-ShareAlike (CC BY-SA) 4.0", "CC-BY-SA-4.0"),
        ("Attribution-ShareAlike, by Ann", "CC-BY-SA, by Ann"),
        ("Attribution to Ann", "Attribution to Ann"),
        ("MIT No Attribution 4.0", "MIT No Attribution 4.0"),
        (f"{_CC} CC0 1.0 Universal", "CC0-1.0"),
        (f"{_CC} Attribution-No Derivative Works 3.0", "CC-BY-ND-3.0"),
        (
            " * Creative\n *     Commons\n * Attribution-\n * ShareAlike 4.0",
            " * CC-BY-SA-4.0",
        ),
    ],
)
def test_the_id_of_a_name(text: str, expected: str) -> None:
    assert with_creative_commons_ids(text) == expected


@pytest.mark.parametrize("licence", _SPELLINGS)
def test_a_package_value_says_more_than_another_of_the_family(licence: str) -> None:
    declared = read_statement(licence, StatementSource("License-Expression"))
    assert declared is not None
    for own, spellings in _SPELLINGS.items():
        for name in spellings:
            value = read_statement(name, StatementSource("license"))
            assert value is not None
            # one that is read as its id is compared as an id
            if value.expression is None:
                assert says_more(value, [declared]) is (own != licence), name


def test_another_version_of_the_same_name_says_more() -> None:
    declared = read_statement("CC-BY-4.0", StatementSource("License-Expression"))
    value = read_statement(f"{_CC} Attribution 3.0", StatementSource("license"))
    assert declared is not None and value is not None
    assert says_more(value, [declared])
