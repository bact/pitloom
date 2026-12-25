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

from collections.abc import Callable

import pytest

from pitloom.core.claim._fields import parse_claim_record
from pitloom.core.claim._problems import ClaimProblem
from pitloom.core.claim._records import ChangeSteps, SourceRef
from pitloom.core.claim._string import claim_record, claim_string, parse_claim_string
from tests._linear_time import assert_linear_time

# The closed-list check the parser shares with the checks (R1).
_NOT_IN_LIST = "value-not-in-list"


def _problems(text: str) -> list[tuple[str, str]]:
    return [(p.code, p.place) for p in parse_claim_string(text, field="f").problems]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", [("empty-string", "")]),
        ("Basis: declared|Note: x", [("bad-separator", "segment[1]")]),
        ("Basis: declared |Note: x", [("bad-separator", "segment[1]")]),
        ("Basis: declared| Note: x", [("bad-separator", "segment[1]")]),
        ("Basis: declared | | Note: x", [("bad-separator", "segment[2]")]),
        ("Basis: declared | free text", [("no-key", "segment[2]")]),
        ("Basis:declared", [("no-key", "segment[1]")]),
        (" Basis: declared", [("unknown-key", "segment[1]")]),
        ("basis: declared", [("unknown-key", "segment[1]")]),
        ("Field: x", [("unknown-key", "segment[1]")]),
        ("Evidence: measured", [("unknown-key", "segment[1]")]),
        ("Resolution: x", [("unknown-key", "segment[1]")]),
        ("Resolution-0: x", [("unknown-key", "segment[1]")]),
        ("Resolution-01: x", [("unknown-key", "segment[1]")]),
        ("Resolution-: x", [("unknown-key", "segment[1]")]),
        ("Resolution-1a: x", [("unknown-key", "segment[1]")]),
        ("Resolution-1234567: x", [("unknown-key", "segment[1]")]),
        ("Resolution-" + chr(0xB2) + ": x", [("unknown-key", "segment[1]")]),
        ("Note-1: x", [("unknown-key", "segment[1]")]),
        ("Basis: declared | Basis: measured", [("repeated-key", "segment[2]")]),
        ("Expansion-1: a | Expansion-1: b", [("repeated-key", "segment[2]")]),
        ("Basis: known", [(_NOT_IN_LIST, "segment[1].basis")]),
        ("Asserter: Originator", [(_NOT_IN_LIST, "segment[1].asserter")]),
        ("Method: readd", [(_NOT_IN_LIST, "segment[1].method")]),
        ("Source: s | Kind: disk", [(_NOT_IN_LIST, "segment[2].kind")]),
        ("Change: form, guessed", [(_NOT_IN_LIST, "segment[1].change")]),
        ("Change: ", [(_NOT_IN_LIST, "segment[1].change")]),
        ("Change: cut, cut", [(_NOT_IN_LIST, "segment[1].change")]),
        ("Change: form, , cut", [(_NOT_IN_LIST, "segment[1].change")]),
        ("Note: n | Location: l", [("no-source", "segment[2]")]),
        (
            "Container: c | Kind: card",
            [("no-source", "segment[1]"), ("no-source", "segment[2]")],
        ),
        ("Resolution-2: b", []),
        ("Resolution-1: a | Resolution-100: c", []),
        ("Resolution-101: b", [("numbering-gap", "segment[1]")]),
        ("Resolution-1: a | Resolution-101: c", [("numbering-gap", "segment[2]")]),
        (
            "Resolution-1: a | Resolution-3: b | Resolution-101: c",
            [("numbering-gap", "segment[2]")],
        ),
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
        "unused-start",
        "unused-middle",
        "gap-start",
        "gap-middle",
        "gap-first-of-two",
    ],
)
def test_each_problem_names_its_segment(
    text: str, expected: list[tuple[str, str]]
) -> None:
    assert _problems(text) == expected


def test_problems_are_sorted_by_segment_and_hold_no_text() -> None:
    text = "Basis: known | Kind: card | Field: secret | Basis: declared"
    problems = parse_claim_string(text, field="f").problems
    assert problems == (
        ClaimProblem(_NOT_IN_LIST, "R1", "segment[1].basis"),
        ClaimProblem("no-source", "grammar", "segment[2]"),
        ClaimProblem("unknown-key", "grammar", "segment[3]"),
        ClaimProblem("repeated-key", "grammar", "segment[4]"),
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
    assert claim.resolutions == ("one", "two", "", "four")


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


#: Each long input and the size its short text is sized from (the search
#: starts at a sixteenth of it; tests/_linear_time.py grows it as needed).
_LONG_INPUTS: dict[str, tuple[Callable[[int], str], int]] = {
    "long-note": (lambda n: "Note: " + "a" * n, 100_000),
    "colons": (lambda n: "Note: " + ": " * (n // 2), 100_000),
    "repeats": (lambda n: " | ".join(["Note: x"] * (n // 10)), 100_000),
    "numbered": (
        lambda n: " | ".join(f"Resolution-{k}: v" for k in range(1, n // 12)),
        400_000,
    ),
    "pipes": (lambda n: "|" * n, 100_000),
    "half-seps": (lambda n: " |" * (n // 2), 100_000),
    "huge-n": (lambda n: "Resolution-" + "9" * n + ": x", 100_000),
    "change": (lambda n: "Change: " + "form," * (n // 5), 100_000),
    "backslashes": (lambda n: "Note: " + chr(0x5C) * n, 400_000),
    "near-escapes": (lambda n: "Note: " + (chr(0x5C) + "u000") * (n // 5), 400_000),
}


@pytest.mark.platform
@pytest.mark.parametrize("name", list(_LONG_INPUTS))
def test_parse_time_is_linear_on_a_long_input(name: str) -> None:
    """Sixteen times the text takes about sixteen times as long (a quadratic
    parse: 256): the ratio, not a wall-clock bound (tests/_linear_time.py)."""
    make, short = _LONG_INPUTS[name]
    assert len(make(100_000)) >= 70_000
    assert_linear_time(lambda text: parse_claim_string(text, field="f"), make, short)


def test_a_number_not_used_keeps_the_place_of_the_others() -> None:
    """An operand with no step has no segment, and an empty item in the
    claim and the JSON list, which read back to the same string."""
    text = "Change: respelled | Resolution-2: b | Expansion-1: a | Expansion-3: c"
    parsed = parse_claim_string(text, field="f")
    assert parsed.problems == ()
    assert parsed.claim.resolutions == ("", "b")
    assert parsed.claim.expansions == ("a", "", "c")
    assert claim_string(parsed.claim) == text
    record = claim_record(parsed.claim)
    assert (record["resolution"], record["expansion"]) == (["", "b"], ["a", "", "c"])
    assert parse_claim_record(record, field="f") == parsed


def test_a_long_run_of_numbers_has_no_gap() -> None:
    """The limit is of numbers not used, not of numbers."""
    text = " | ".join(f"Resolution-{n}: r{n}" for n in range(1, 151))
    parsed = parse_claim_string(text, field="f")
    assert parsed.problems == ()
    assert (len(parsed.claim.resolutions), parsed.claim.resolutions[-1]) == (
        150,
        "r150",
    )


def test_a_six_digit_number_is_read() -> None:
    """The longest ``n`` read has six digits (seven is an unknown key): the
    value is kept, and only the gap before it is a problem."""
    parsed = parse_claim_string("Resolution-123456: x", field="f")
    assert parsed.claim.resolutions == ("x",)
    assert parsed.problems == (ClaimProblem("numbering-gap", "grammar", "segment[1]"),)


def test_a_change_of_bad_kinds_only_reads_as_no_change() -> None:
    """An empty change is never made: every kind bad and no ``Written``
    reads as no change, the bad value reported."""
    parsed = parse_claim_string("Change: guessed", field="f")
    assert parsed.claim.change is None
    assert parsed.problems == (ClaimProblem(_NOT_IN_LIST, "R1", "segment[1].change"),)


def test_a_repeated_change_kind_is_kept_once() -> None:
    parsed = parse_claim_string("Change: cut, escaped, cut", field="f")
    assert parsed.claim.change == ChangeSteps(kinds=("cut", "escaped"))
    assert parsed.problems == (ClaimProblem(_NOT_IN_LIST, "R1", "segment[1].change"),)
