# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A claim string read again soon is not parsed again: what is remembered is
bounded, and never changes what is read.

See also: ``test_string_parse.py`` (the reading itself).
"""

from __future__ import annotations

from collections.abc import Iterator
from enum import Enum
from unittest.mock import patch

import pytest

from pitloom.core.claim import ClaimText, _string, parse_claim_string

_TEXT = "Source: a.py | Kind: package-file | Asserter: originator | Basis: declared"


@pytest.fixture(autouse=True, name="_forgotten")
def forgotten_fixture() -> Iterator[None]:
    """Each test starts with nothing remembered, and leaves nothing."""
    # pylint: disable=protected-access
    _string._remembered.cache_clear()
    yield
    _string._remembered.cache_clear()


def _parses(*texts: str) -> int:
    """How many times reading *texts*, in order, parses one."""
    with patch.object(
        _string, "SegmentReader", side_effect=_string.SegmentReader
    ) as reader:
        for text in texts:
            parse_claim_string(text, field="version")
    return int(reader.call_count)


def test_a_string_read_again_is_parsed_once() -> None:
    """Also for another field or element, and as the text of an entry."""
    with patch.object(
        _string, "SegmentReader", side_effect=_string.SegmentReader
    ) as reader:
        read = [
            parse_claim_string(_TEXT, field="version"),
            parse_claim_string(_TEXT, field="name", element="e"),
            parse_claim_string(ClaimText(_TEXT), field=""),
            parse_claim_string(_TEXT, field="version"),
        ]
    assert reader.call_count == 1
    assert [(one.claim.field, one.claim.element) for one in read] == [
        ("version", None),
        ("name", "e"),
        ("", None),
        ("version", None),
    ]
    assert read[0] == read[3]
    assert {one.claim.asserter for one in read} == {"originator"}


def test_the_characters_of_a_str_subclass_are_read() -> None:
    """Not what its ``__str__`` gives."""

    class Named(str, Enum):
        """A text with a name."""

        TEXT = _TEXT

    assert parse_claim_string(Named.TEXT, field="") == parse_claim_string(
        _TEXT, field=""
    )


def test_an_element_alone_is_the_claim_s() -> None:
    claim = parse_claim_string(_TEXT, field="", element="e").claim
    assert (claim.field, claim.element) == ("", "e")


def test_the_problems_of_a_string_are_those_of_each_reading() -> None:
    text = f"{_TEXT} | Colour: red | Basis: declared"
    first = parse_claim_string(text, field="version")
    again = parse_claim_string(text, field="name")
    assert first.problems and first.problems == again.problems


def test_only_the_last_strings_are_remembered() -> None:
    """The one read longest ago goes: memory has a bound."""
    size = _string._REMEMBERED_STRINGS  # pylint: disable=protected-access
    texts = [f"{_TEXT} | Value: {n}" for n in range(size + 1)]
    assert _parses(*texts) == size + 1
    assert _parses(texts[-1], texts[1]) == 0
    assert _parses(texts[0]) == 1


@pytest.mark.parametrize(("over", "parses"), [(0, 1), (1, 2)])
def test_a_long_string_is_not_remembered(over: int, parses: int) -> None:
    longest = _string._REMEMBERED_CHARACTERS  # pylint: disable=protected-access
    start = f"{_TEXT} | Value: "
    text = start + "x" * (longest + over - len(start))
    assert len(text) == longest + over
    assert _parses(text, text) == parses
    value = parse_claim_string(text, field="version").claim.value
    assert value == text.removeprefix(start)
