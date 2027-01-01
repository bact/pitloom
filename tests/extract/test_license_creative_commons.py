# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each spelling of a Creative Commons licence names that one, and no other of the
family, as a value and in a licence file."""

from __future__ import annotations

import pytest

from pitloom.extract._license_creative_commons import with_creative_commons_ids
from pitloom.extract._license_own_words import tells_licence_beside
from pitloom.extract._license_value_names import names_one_of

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
        ("CC0 1.0", "CC0 1.0"),
    ],
)
def test_the_id_of_a_name(text: str, expected: str) -> None:
    assert with_creative_commons_ids(text) == expected
