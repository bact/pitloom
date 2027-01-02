# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The listed name of a licence in a text is read as its id, but in a link or a path."""

from __future__ import annotations

import pytest

from pitloom.extract._license_own_name import with_own_names


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The MIT License.", "The MIT."),
        ("the mit\n * licence", "the MIT"),
        ("https://mit-license.org/", "https://mit-license.org/"),
        ("https://acme.example/mit-license", "https://acme.example/mit-license"),
        ("licenses/MIT License/a", "licenses/MIT License/a"),
        ("see MIT-LICENSE.txt", "see MIT-LICENSE.txt"),
        ("MIT No Attribution, MIT License", "MIT-0, MIT"),
        ("Apache License 2.0", "Apache License 2.0"),
    ],
)
def test_the_listed_name_is_read_as_the_id(text: str, expected: str) -> None:
    assert with_own_names(text, ["MIT OR MIT-0"]) == expected
