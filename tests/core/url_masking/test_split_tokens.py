# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How much of a text :mod:`pitloom.core.url_masking._split_tokens` looks at.

See also: test_url_masking_loose.py (which split tokens are masked).
"""

from __future__ import annotations

import pytest

from pitloom.core.url_masking import _split_tokens
from pitloom.core.url_masking._split_tokens import mask_split_tokens

#: Made-up tokens of the fewest characters a shape has, and the next fewest.
_SHORTEST = ("xoxo-1-2-3-a", "xoxs-1-2-3-a", "xoxb-1-1-Madeup9x")


_SPACES = pytest.mark.parametrize(
    "space", ["\t", "\r", r"\t", r"\\u000a"], ids=["tab", "cr", "escape", "escape-2"]
)


@_SPACES
def test_a_text_is_looked_at_up_to_the_last_place_a_token_is_split_at(
    space: str,
) -> None:
    # pylint: disable-next=protected-access
    splits, end = _split_tokens._body("ghp_" + f"ab{space}" * 100, 4)
    step = len(space) + 2
    assert splits == [(n * step - len(space) + 4, n * step + 4) for n in (1, 2, 3)]
    assert end == 4 + 3 * step + 2


def test_no_more_line_breaks_are_looked_at_than_asked() -> None:
    # pylint: disable-next=protected-access
    assert _split_tokens._breaks("\t" * 1000, 0, 4) == (32, 32)


@_SPACES
@pytest.mark.parametrize("number", [1, 31, 32, 33, 64, 363, 364])
def test_a_token_is_read_over_many_line_breaks(space: str, number: int) -> None:
    """Of the 400 characters after the prefix, 36 are the token's own."""
    text = f"ghp_Madeup9x{space * number}{'aB3c' * 7}"
    assert mask_split_tokens(f"a {text} b") == "a ghp_*** b"
    if number == 364:
        longer = text.replace(space, space * 2, 1)
        assert mask_split_tokens(longer) == longer


@pytest.mark.parametrize(
    "text",
    [
        "xoxb-1\t-1-\tMadeup9x",
        "sk-proj-\t" + "aB1" * 24 + "ab" + "T3BlbkFJ" + "aB1" * 24 + "ab",
        "glpat-Ab3\t" + "Ab3" * 6 + ".01.zz",
    ],
    ids=["first-part-too-short", "long", "dots"],
)
def test_the_whole_of_a_split_token_is_masked(text: str) -> None:
    prefix = text[: text.rindex("-", 0, 9) + 1] if text[0] != "x" else "xoxb-"
    assert mask_split_tokens(text) == f"{prefix}***"


@_SPACES
@pytest.mark.parametrize("number", [1, 2, 40, 380])
def test_a_token_after_the_start_of_another_is_masked_too(
    space: str, number: int
) -> None:
    """Its first characters may complete the one before it."""
    after = f"ghp_Madeup9x{space}{'aB3c' * 7}"
    for start in ("xoxb-1-1-aaaaa", "xoxb-1-1-aaaaaa", f"glpat-{'Ab3' * 6}"):
        text = f"{start}{space * number}{after}"
        shown = f"{start[: start.index('-') + 1]}***ghp_***"
        assert mask_split_tokens(text) == shown
        split = text.replace("ghp_", f"gh{space}p_")
        assert mask_split_tokens(split) == shown
        assert mask_split_tokens(f"{text} {text}") == f"{shown} {shown}"


@pytest.mark.parametrize(
    ("before", "shown"),
    [
        (f"glpat-{'Ab3' * 7}-.xoxo-1-\t2-3-a-.", "glpat-***"),
        ("glpat-\nxoxb-1-1-aaaaa\n", "glpat-***"),
    ],
    ids=["within", "a-line-each"],
)
def test_a_token_past_the_end_is_masked_after_one_that_is_not(
    before: str, shown: str
) -> None:
    text = f"{before}ghp_Madeup9x\t{'aB3c' * 7}"
    assert mask_split_tokens(f"{text} b") == f"{shown}ghp_*** b"


@pytest.mark.parametrize("rest", ["", ".z"], ids=["same-end", "before-the-end"])
def test_a_token_within_another_is_not_shown_apart(rest: str) -> None:
    within = "ghp_Madeup9x\t" + "aB3c" * 7
    text = f"glpat-{'Ab3' * 7}-.{within}{rest}\t b"
    assert mask_split_tokens(text) == "glpat-***\t b"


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
