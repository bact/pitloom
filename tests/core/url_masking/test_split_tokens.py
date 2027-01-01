# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How much of a text :mod:`pitloom.core.url_masking._split_tokens` looks at.

See also: test_url_masking_loose.py (which split tokens are masked).
"""

from __future__ import annotations

import re

import pytest

from pitloom.core.url_masking import _split_tokens
from pitloom.core.url_masking._split_tokens import mask_split_tokens

#: Made-up tokens of the fewest characters a shape has, and the next fewest.
_SHORTEST = ("xoxo-1-2-3-a", "xoxs-1-2-3-a", "xoxb-1-1-Madeup9x")


@pytest.mark.parametrize("space", ["\t", "\r\n", r"\t"], ids=["tab", "crlf", "escape"])
def test_a_text_is_looked_at_up_to_the_last_place_a_token_is_split_at(
    space: str,
) -> None:
    # pylint: disable-next=protected-access
    split_re: re.Pattern[str] = _split_tokens._SPLIT_RE
    found = split_re.match("ghp_" + f"ab{space}" * 100)
    assert found is not None
    assert found[0] == "ghp_" + f"ab{space}" * 3 + "ab"


@pytest.mark.parametrize("token", _SHORTEST)
def test_the_shortest_tokens_are_masked_wherever_they_are_split(token: str) -> None:
    for at in range(1, len(token)):
        text = f"a {token[:at]}\t{token[at:]}"
        assert mask_split_tokens(text) == f"a {token[:5]}***"


def test_one_character_less_is_no_token() -> None:
    for token in _SHORTEST:
        text = f"{token[:9]}\t{token[9:-1]}"
        assert mask_split_tokens(text) == text


def test_a_token_split_at_a_fourth_place_is_not_joined() -> None:
    """Three places are the most that it is read over."""
    parts = ("ghp_Madeup9x", "Madeup9x", "Madeup9x", "Madeup9x", "Made")
    joined = "\t".join((*parts[:3], parts[3] + parts[4]))
    assert mask_split_tokens(joined) == "ghp_***"
    for text in ("\t".join(parts), f"gh\t{joined[2:]}"):
        assert mask_split_tokens(text) == text
