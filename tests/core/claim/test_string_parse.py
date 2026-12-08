# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for what :func:`~pitloom.core.claim._string.parse_claim_string`
cannot read: each problem, the segment it names, what is kept, and its
time on a long input.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._string`, ``test_string.py`` (the
writer and the round trip).
"""

from __future__ import annotations

import time

import pytest

from pitloom.core.claim._records import ChangeSteps, SourceRef
from pitloom.core.claim._string import (
    PROBLEM_BAD_SEPARATOR,
    PROBLEM_BAD_VALUE,
    PROBLEM_EMPTY,
    PROBLEM_NO_KEY,
    PROBLEM_NO_SOURCE,
    PROBLEM_NUMBERING,
    PROBLEM_REPEATED_KEY,
    PROBLEM_UNKNOWN_KEY,
    StringProblem,
    parse_claim_string,
)


def _problems(text: str) -> list[tuple[str, int]]:
    return [(p.code, p.segment) for p in parse_claim_string(text, field="f").problems]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", [(PROBLEM_EMPTY, 0)]),
        ("Basis: declared|Note: x", [(PROBLEM_BAD_SEPARATOR, 1)]),
        ("Basis: declared |Note: x", [(PROBLEM_BAD_SEPARATOR, 1)]),
        ("Basis: declared| Note: x", [(PROBLEM_BAD_SEPARATOR, 1)]),
        ("Basis: declared | | Note: x", [(PROBLEM_BAD_SEPARATOR, 2)]),
        ("Basis: declared | free text", [(PROBLEM_NO_KEY, 2)]),
        ("Basis:declared", [(PROBLEM_NO_KEY, 1)]),
        (" Basis: declared", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("basis: declared", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Field: x", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Evidence: measured", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Resolution: x", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Resolution-0: x", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Resolution-01: x", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Resolution-: x", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Resolution-1a: x", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Resolution-1234567: x", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Resolution-" + chr(0xB2) + ": x", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Note-1: x", [(PROBLEM_UNKNOWN_KEY, 1)]),
        ("Basis: declared | Basis: measured", [(PROBLEM_REPEATED_KEY, 2)]),
        ("Expansion-1: a | Expansion-1: b", [(PROBLEM_REPEATED_KEY, 2)]),
        ("Basis: known", [(PROBLEM_BAD_VALUE, 1)]),
        ("Asserter: Originator", [(PROBLEM_BAD_VALUE, 1)]),
        ("Method: readd", [(PROBLEM_BAD_VALUE, 1)]),
        ("Source: s | Kind: disk", [(PROBLEM_BAD_VALUE, 2)]),
        ("Change: form, guessed", [(PROBLEM_BAD_VALUE, 1)]),
        ("Change: ", [(PROBLEM_BAD_VALUE, 1)]),
        ("Change: cut, cut", [(PROBLEM_BAD_VALUE, 1)]),
        ("Change: form, , cut", [(PROBLEM_BAD_VALUE, 1)]),
        ("Note: n | Location: l", [(PROBLEM_NO_SOURCE, 2)]),
        ("Container: c | Kind: card", [(PROBLEM_NO_SOURCE, 1), (PROBLEM_NO_SOURCE, 2)]),
        ("Resolution-2: b", [(PROBLEM_NUMBERING, 1)]),
        ("Resolution-1: a | Resolution-3: c", [(PROBLEM_NUMBERING, 2)]),
    ],
    ids=[
        "empty",
        "no-spaces",
        "no-right",
        "no-left",
        "empty-segment",
        "no-key",
        "no-space",
        "lead-space",
        "lower-case",
        "old-field",
        "old-evidence",
        "bare-stem",
        "zero",
        "leading-zero",
        "no-number",
        "not-digit",
        "long-n",
        "non-ascii-digit",
        "plain-numbered",
        "repeated",
        "repeated-n",
        "basis",
        "asserter",
        "method",
        "kind",
        "change-kind",
        "change-empty",
        "change-repeated",
        "change-empty-item",
        "location",
        "container-kind",
        "gap-start",
        "gap-middle",
    ],
)
def test_each_problem_names_its_segment(
    text: str, expected: list[tuple[str, int]]
) -> None:
    assert _problems(text) == expected


def test_problems_are_sorted_by_segment_and_hold_no_text() -> None:
    text = "Basis: known | Kind: card | Field: secret | Basis: declared"
    problems = parse_claim_string(text, field="f").problems
    assert problems == (
        StringProblem(PROBLEM_BAD_VALUE, 1),
        StringProblem(PROBLEM_NO_SOURCE, 2),
        StringProblem(PROBLEM_UNKNOWN_KEY, 3),
        StringProblem(PROBLEM_REPEATED_KEY, 4),
    )
    assert "secret" not in repr(problems)


def test_what_a_problem_leaves_out_and_what_it_keeps() -> None:
    text = (
        "Location: l | Asserter: someone | Basis: declared | Basis: measured"
        " | Change: cut, nope, escaped | Note: kept | Mystery: m"
        " | Resolution-2: two | Resolution-1: one | Resolution-4: four"
    )
    claim = parse_claim_string(text, field="f").claim
    assert claim.source is None
    assert claim.asserter is None
    assert claim.basis == "declared"
    assert claim.change == ChangeSteps(kinds=("cut", "escaped"))
    assert claim.note == "kept"
    assert claim.resolutions == ("one", "two", "four")


def test_a_value_holding_a_colon_reads_from_the_first_one() -> None:
    claim = parse_claim_string("Source: https://x/p.whl | Note: a: b", field="f").claim
    assert claim.source == SourceRef(label="https://x/p.whl")
    assert claim.note == "a: b"


def test_written_without_change_and_change_without_written() -> None:
    assert parse_claim_string("Written: w", field="f").claim.change == ChangeSteps(
        written="w"
    )
    assert parse_claim_string(
        "Change: form,respelled", field="f"
    ).claim.change == ChangeSteps(kinds=("form", "respelled"))


def test_an_empty_string_reads_as_an_empty_claim() -> None:
    parsed = parse_claim_string("", field="f", element="SPDXRef-e")
    assert parsed.claim.field == "f"
    assert parsed.claim.element == "SPDXRef-e"
    assert parsed.claim.source is None
    assert parsed.claim.basis is None


@pytest.mark.parametrize(
    "text",
    [
        "Note: " + "a" * 100_000,
        "Note: " + ": " * 50_000,
        " | ".join(["Note: x"] * 10_000),
        " | ".join(f"Resolution-{n}: v" for n in range(1, 8_000)),
        "|" * 100_000,
        " |" * 50_000,
        "Resolution-" + "9" * 100_000 + ": x",
        "Change: " + "form," * 20_000,
        "Note: " + chr(0x5C) * 100_000,
        "Note: " + (chr(0x5C) + "u000") * 20_000,
    ],
    ids=[
        "long-note",
        "colons",
        "repeats",
        "numbered",
        "pipes",
        "half-seps",
        "huge-n",
        "change",
        "backslashes",
        "near-escapes",
    ],
)
def test_parse_time_is_linear_on_a_long_input(text: str) -> None:
    assert len(text) >= 70_000
    start = time.monotonic()
    parse_claim_string(text, field="f")
    assert time.monotonic() - start < 2.0


def test_a_six_digit_number_is_read() -> None:
    """The longest ``n`` read has six digits (seven is an unknown key): the
    value is kept, and only the gap before it is a problem."""
    parsed = parse_claim_string("Resolution-123456: x", field="f")
    assert parsed.claim.resolutions == ("x",)
    assert parsed.problems == (StringProblem(PROBLEM_NUMBERING, 1),)


def test_a_change_of_bad_kinds_only_reads_as_no_change() -> None:
    """An empty change is never made: every kind bad and no ``Written``
    reads as no change, the bad value reported."""
    parsed = parse_claim_string("Change: guessed", field="f")
    assert parsed.claim.change is None
    assert parsed.problems == (StringProblem(PROBLEM_BAD_VALUE, 1),)


def test_a_repeated_change_kind_is_kept_once() -> None:
    parsed = parse_claim_string("Change: cut, escaped, cut", field="f")
    assert parsed.claim.change == ChangeSteps(kinds=("cut", "escaped"))
    assert parsed.problems == (StringProblem(PROBLEM_BAD_VALUE, 1),)
