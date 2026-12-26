# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The numbered keys of a claim: each value with the number of its operand,
as text (``Resolution-2: x``), in the claim (``((2, "x"),)``) and as JSON
(``{"2": "x"}``).

See also: test_string_parse.py (what else the parser reports),
test_fields.py (the other keys of a record) and
tests/assemble/test_license_operand_steps.py (the numbers of a licence).
"""

from __future__ import annotations

import json
import random
from typing import Any

import pytest

from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import (
    CONFLICT_SCHEMA,
    Claim,
    claim_record,
    claim_string,
    parse_claim_record,
    parse_claim_string,
)
from pitloom.core.claim.conflict import parse_conflict_statement
from pitloom.core.internal_error import InternalError

_KEYS = ("resolution", "expansion")


def _codes(record: object) -> list[tuple[str, str]]:
    parsed = parse_claim_record(record, field="f")
    return [(one.code, one.place) for one in parsed.problems]


def test_a_number_not_used_is_nowhere() -> None:
    text = "Change: respelled | Resolution-2: b | Expansion-1: a | Expansion-3: c"
    parsed = parse_claim_string(text, field="f")
    assert parsed.problems == ()
    assert parsed.claim.resolutions == ((2, "b"),)
    assert parsed.claim.expansions == ((1, "a"), (3, "c"))
    assert claim_string(parsed.claim) == text
    record = claim_record(parsed.claim)
    assert (record["resolution"], record["expansion"]) == (
        {"2": "b"},
        {"1": "a", "3": "c"},
    )
    assert parse_claim_record(record, field="f") == parsed


def test_a_claim_with_no_step_has_no_key() -> None:
    claim = Claim(field="f", note="n")
    assert (claim_string(claim), claim_record(claim)) == ("Note: n", {"note": "n"})


def test_the_text_is_in_the_order_of_the_numbers_and_the_json_of_the_keys() -> None:
    """RFC 8785 puts ``"10"`` before ``"2"``: the key says the place."""
    claim = Claim(field="f", resolutions=((2, "b"), (10, "j"), (100000, "z")))
    text = "Resolution-2: b | Resolution-10: j | Resolution-100000: z"
    assert claim_string(claim) == text
    record = claim_record(claim)
    canonical = '{"resolution":{"10":"j","100000":"z","2":"b"}}'
    assert canonical_json(record) == canonical
    assert json.dumps(record, separators=(",", ":")) == canonical
    assert parse_claim_record(json.loads(canonical), field="f").claim == claim
    shuffled = "Resolution-10: j | Resolution-100000: z | Resolution-2: b"
    assert parse_claim_string(shuffled, field="f").claim == claim


def test_any_numbers_read_back_from_the_text_and_the_json() -> None:
    chance = random.Random(935)
    texts = ("a | Resolution-1: forged", "b\\", " c ", "2", "\n", "d; e", "{}")

    def some() -> tuple[tuple[int, str], ...]:
        numbers = {
            chance.randint(1, 10 ** chance.randint(1, 6) - 1)
            for _ in range(chance.randint(0, 9))
        } | {chance.choice((1, 9, 10, 99, 100, 101, 999_999))}
        return tuple((number, chance.choice(texts)) for number in sorted(numbers))

    for _ in range(300):
        claim = Claim(field="f", note="n", resolutions=some(), expansions=some())
        assert hash(claim) == hash(
            parse_claim_string(claim_string(claim), field="f").claim
        )
        for parsed in (
            parse_claim_string(claim_string(claim), field="f"),
            parse_claim_record(
                json.loads(canonical_json(claim_record(claim))), field="f"
            ),
        ):
            assert parsed.problems == ()
            assert parsed.claim == claim


#: What a record of another tool may hold: the problems, and what is read.
_BAD: dict[str, tuple[Any, list[tuple[str, str]], tuple[tuple[int, str], ...]]] = {
    "zero": ({"0": "x", "1": "a"}, [("unknown-key", ".key[0]")], ((1, "a"),)),
    "leading-zero": ({"01": "x"}, [("unknown-key", ".key[0]")], ()),
    "word": ({"2": "b", "x": "x"}, [("unknown-key", ".key[1]")], ((2, "b"),)),
    "no-key": ({"": "x"}, [("unknown-key", ".key[0]")], ()),
    "sign": (
        {"+1": "x", "-1": "y"},
        [("unknown-key", f".key[{n}]") for n in (0, 1)],
        (),
    ),
    "space": ({" 1": "x"}, [("unknown-key", ".key[0]")], ()),
    "line-feed": ({"1\n": "x"}, [("unknown-key", ".key[0]")], ()),
    "other-digit": ({chr(0xB2): "x"}, [("unknown-key", ".key[0]")], ()),
    "seven-digits": ({"1234567": "x"}, [("unknown-key", ".key[0]")], ()),
    "number-key": ({1: "x"}, [("unknown-key", ".key[0]")], ()),
    "empty": ({}, [("map-empty", "")], ()),
    "list": (["a"], [("map-not-object", "")], ()),
    "empty-list": ([], [("map-not-object", "")], ()),
    "string": ("a", [("map-not-object", "")], ()),
    "null": (None, [("map-not-object", "")], ()),
    "number-value": ({"1": 3, "2": "b"}, [("value-not-string", "[0]")], ((2, "b"),)),
    "null-value": ({"1": None}, [("value-not-string", "[0]")], ()),
    "list-value": ({"1": ["a"]}, [("value-not-string", "[0]")], ()),
    "object-value": ({"1": {"1": "a"}}, [("value-not-string", "[0]")], ()),
    "empty-value": ({"1": "a", "2": ""}, [("empty-string", "[1]")], ((1, "a"),)),
    # The places count the keys as sorted text: "10" is before "2".
    "place": ({"10": 1, "2": "b"}, [("value-not-string", "[0]")], ((2, "b"),)),
}


@pytest.mark.parametrize("key", _KEYS)
@pytest.mark.parametrize("name", _BAD)
def test_a_bad_shape_is_a_problem_and_the_rest_is_read(name: str, key: str) -> None:
    value, problems, read = _BAD[name]
    parsed = parse_claim_record({"basis": "declared", key: value}, field="f")
    assert [(one.code, one.place) for one in parsed.problems] == [
        (code, f"{key}{place}") for code, place in problems
    ]
    assert getattr(parsed.claim, f"{key}s") == read
    assert parsed.claim.basis == "declared"


def test_the_problems_of_both_keys_are_kept() -> None:
    assert _codes({"resolution": [], "expansion": {"x": 1}}) == [
        ("map-not-object", "resolution"),
        ("unknown-key", "expansion.key[0]"),
    ]


def test_the_place_counts_the_keys_in_the_order_of_their_text() -> None:
    """Whatever the order in the file: two files with equal content say one
    thing."""
    for held in ({"x": "a", "1": 2}, {"1": 2, "x": "a"}):
        assert _codes({"resolution": held}) == [
            ("value-not-string", "resolution[0]"),
            ("unknown-key", "resolution.key[1]"),
        ]


def test_a_bad_shape_in_a_candidate_is_a_problem_at_its_place() -> None:
    """The record of a fragment is then not used; it stays as written."""
    candidate = {
        "asserter": "originator",
        "basis": "declared",
        "slot": "license_declared",
        "status": "coexisting",
    }
    source = {"source": "pyproject.toml", "kind": "manifest"}
    statement: dict[str, Any] = {
        "schema": CONFLICT_SCHEMA,
        "kind": "conflict",
        "field": "license",
        "candidate": [
            {**candidate, **source, "value": "MIT", "resolution": {"2": "b"}},
            {**candidate, **source, "value": "ISC"},
        ],
        "no_conclusion": "differs",
    }
    assert not parse_conflict_statement(statement).problems
    statement["candidate"][0]["resolution"] = ["b"]
    parsed = parse_conflict_statement(statement)
    assert [(p.code, p.place) for p in parsed.problems] == [
        ("map-not-object", "candidate[0].resolution")
    ]
    assert parsed.usable_record is None


def test_an_empty_value_of_the_text_is_a_problem() -> None:
    parsed = parse_claim_string("Resolution-1:  | Resolution-2: b", field="f")
    assert [(p.code, p.place) for p in parsed.problems] == [
        ("empty-string", "segment[1]")
    ]
    assert parsed.claim.resolutions == ((2, "b"),)


@pytest.mark.parametrize(
    "values",
    [
        ("a",),
        [(1, "a")],
        ([1, "a"],),
        ((1, "a", "b"),),
        ((0, "a"),),
        ((-1, "a"),),
        ((1_000_000, "a"),),
        ((True, "a"),),
        (("1", "a"),),
        ((1, ""),),
        ((1, None),),
        ((2, "b"), (1, "a")),
        ((1, "a"), (1, "b")),
    ],
    ids=[
        "no-number",
        "list",
        "list-item",
        "three",
        "zero",
        "negative",
        "seven-digits",
        "boolean",
        "text-number",
        "empty",
        "none",
        "descending",
        "repeated",
    ],
)
@pytest.mark.parametrize("field", ["resolutions", "expansions"])
def test_a_claim_that_could_not_be_read_back_is_not_made(
    field: str, values: Any
) -> None:
    with pytest.raises(InternalError):
        Claim(field="f", **{field: values})


def test_a_claim_takes_the_first_and_the_last_number() -> None:
    values = ((1, "a"), (999_999, "z"))
    assert Claim(field="f", resolutions=values).resolutions == values
