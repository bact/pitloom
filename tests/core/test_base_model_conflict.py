# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.base_model_conflict: the typed record of each
conflict of ``base_model`` (steps 8 and 9, question 11, ruled 2026-12-24,
A), beside the ``conflict/1`` candidates it is written as.

See also: tests/core/test_base_model_caller.py (a caller's),
tests/enrich/test_readme_base_conflict.py (a card's) and
tests/enrich/provenance_kit/test_enricher_bases.py (the weights').
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from dataclasses import replace

import pytest

from pitloom.core import claim as cm
from pitloom.core.base_model_conflict import (
    EMPTY_LIST,
    EMPTY_LIST_TYPE,
    BaseStatement,
    base_candidate,
    caller_conflict,
    match_conflict,
    union_conflict,
)
from pitloom.core.field_conflict import (
    ConflictCandidate,
    UntypedConflict,
    conflict_candidates,
    record_of,
)
from pitloom.core.legacy_entry import claim_entry
from tests._conflicts import held_as


def _claim(
    label: str, location: str | None, asserter: cm.Asserter = cm.ORIGINATOR
) -> cm.Claim:
    source = cm.SourceRef(label=label, kind=cm.KIND_CARD, location=location)
    return cm.Claim(
        field="base_model", source=source, asserter=asserter, basis=cm.DECLARED
    )


_FILE = _claim("m.gguf", "k0")
_CARD = _claim("README.md", "#/base_model/0")
_CARD_2 = _claim("README.md", "#/base_model/1")
_CALLER = _claim("run.py", None, cm.SBOM_AUTHOR)
_MATCH = replace(
    _claim("m.safetensors", None, cm.SBOM_TOOL),
    field="base_model_match",
    method=cm.MATCHED,
    tool="kit 1.2.0",
    basis=cm.DETECTED,
    value="gpt2",
)
_STANDS, _KEPT, _GONE = cm.COEXISTING, cm.SELECTED, cm.PASSED_OVER


@pytest.mark.parametrize(
    ("stated", "values"),
    [
        ([("o/a", _FILE), ("o/b", _CARD)], ["o/a", "o/b"]),
        ([("", _FILE), ("o/a", _CARD), ("o/b", _CARD_2)], [EMPTY_LIST, "o/a", "o/b"]),
        ([("o/a", _FILE), ("", _CARD)], ["o/a", EMPTY_LIST]),
        # One statement met again (a card read twice) is one candidate.
        ([("o/a", _FILE), ("o/b", _CARD), ("o/b", _CARD)], ["o/a", "o/b"]),
        # One name, two places: two statements.
        ([("o/a", _FILE), ("o/b", _CARD), ("o/b", _CARD_2)], ["o/a", "o/b", "o/b"]),
    ],
    ids=["two", "file-states-none", "card-states-none", "repeated", "two-places"],
)
def test_each_base_model_of_a_union_stands(
    stated: list[BaseStatement], values: list[str]
) -> None:
    held = union_conflict(stated)
    assert held_as(held) == ([(_STANDS, value) for value in values], "no-rule")
    # conflict/1 is what the statements print as.
    assert conflict_candidates([held]) == conflict_candidates(
        [UntypedConflict(tuple(base_candidate(*one) for one in stated))]
    )


def test_the_empty_list_is_told_from_a_base_model_of_its_text() -> None:
    held = union_conflict([(EMPTY_LIST, _FILE), ("", _FILE), ("o/a", _CARD)])
    record = record_of(held)
    assert record is not None
    assert [(c.claim.value, c.value_type) for c in record.candidates] == [
        (EMPTY_LIST, None),
        (EMPTY_LIST, EMPTY_LIST_TYPE),
        ("o/a", None),
    ]
    assert [c["value"] for c in conflict_candidates([held])] == [EMPTY_LIST, "", "o/a"]


@pytest.mark.parametrize("basis", [cm.DECLARED, cm.DETECTED], ids=str)
def test_the_declared_base_model_stands_over_a_match(basis: cm.Basis) -> None:
    """``basis-order`` is the rule of two bases that differ only."""
    claim = replace(_CARD, basis=basis)
    if basis != cm.DECLARED:
        claim = replace(claim, asserter=cm.OTHER_PARTY)
    entry = claim_entry(claim)
    held = match_conflict("o/a", claim, entry, _MATCH)
    rule = "basis-order" if basis == cm.DECLARED else "source-order"
    assert held_as(held) == ([(_KEPT, "o/a"), (_GONE, "gpt2")], rule)
    assert conflict_candidates([held]) == [
        {"value": "o/a", "role": "declared", "source": entry},
        {"value": "gpt2", "role": "detected", "source": cm.claim_string(_MATCH)},
    ]


@pytest.mark.parametrize(
    "claim", [None, replace(_CARD, value="o/z")], ids=["no-claim", "another-value"]
)
def test_a_match_beside_no_claim_of_the_base_is_untyped(claim: cm.Claim | None) -> None:
    held = match_conflict("o/a", claim, "by hand", _MATCH)
    assert isinstance(held, UntypedConflict)
    assert [c["value"] for c in held.candidates] == ["o/a", "gpt2"]


def test_a_claim_of_another_value_is_not_made_to_say_this_one() -> None:
    other = ("o/a", replace(_FILE, value="o/z"))
    own = ("o/a", replace(_FILE, value="o/a"))
    card = ("o/b", _CARD)
    assert record_of(union_conflict([other, card])) is None
    assert record_of(union_conflict([own, card])) is not None
    assert record_of(caller_conflict((), [other], [card])) is None
    assert record_of(caller_conflict((), [card], [other])) is None
    assert record_of(caller_conflict((), [own], [card])) is not None


@pytest.mark.parametrize(
    ("callers", "sources", "statuses", "rule"),
    [
        ([("o/z", _CALLER)], [("o/a", _FILE)], [_KEPT, _GONE], "source-order"),
        # Several of the caller's stand together.
        (
            [("o/y", _CALLER), ("o/z", _CALLER)],
            [("o/a", _FILE)],
            [_STANDS, _STANDS, _GONE],
            "source-order",
        ),
        # The source's one stands too: nothing gave way.
        (
            [("o/a", _FILE), ("o/z", _CALLER)],
            [("o/a", _FILE)],
            [_STANDS, _STANDS],
            "no-rule",
        ),
        ([("", _CALLER)], [("o/a", _FILE)], [_KEPT, _GONE], "source-order"),
        ([("o/a", _CALLER)], [("", _FILE)], [_KEPT, _GONE], "source-order"),
        # The caller's one twice is one that stands alone.
        (
            [("o/z", _CALLER), ("o/z", _CALLER)],
            [("o/a", _FILE)],
            [_KEPT, _GONE],
            "source-order",
        ),
        # So are two that are written alike: a control and its escape.
        (
            [("o/\u202e", _CALLER), ("o/\\u202e", _CALLER)],
            [("o/a", _FILE)],
            [_KEPT, _GONE],
            "source-order",
        ),
    ],
    ids=["one", "two", "one-more", "states-none", "source-none", "twice", "alike"],
)
def test_a_caller_s_base_models_stand(
    callers: list[BaseStatement],
    sources: list[BaseStatement],
    statuses: list[str],
    rule: str,
) -> None:
    found, found_rule = held_as(caller_conflict((), callers, sources))
    assert ([status for status, _ in found], found_rule) == (statuses, rule)


def test_what_was_held_before_gives_way_to_the_caller() -> None:
    """One record: the caller's first, what stood before ``passed-over``,
    once with the ``Note`` it had; so is the candidate of the weights."""
    noted = replace(_FILE, note="file only")
    before = (
        union_conflict([("o/a", noted), ("o/b", _CARD)]),
        match_conflict("o/a", _FILE, claim_entry(_FILE), _MATCH),
    )
    sources = [("o/a", _FILE), ("o/b", _CARD)]
    held = caller_conflict(before, [("o/z", _CALLER)], sources)
    assert held_as(held) == (
        [(_KEPT, "o/z"), (_GONE, "o/a"), (_GONE, "o/b"), (_GONE, "gpt2")],
        "source-order",
    )
    assert [(c["value"], c["role"]) for c in conflict_candidates([held])] == [
        ("o/z", "sbomAuthorSupplied"),
        ("o/a", "declared"),
        ("o/b", "declared"),
        ("gpt2", "detected"),
    ]
    record = record_of(held)
    assert record is not None and record.candidates[1].claim.note == "file only"


def test_an_untyped_conflict_held_before_keeps_the_whole_untyped() -> None:
    """A candidate with no claim has no place in a record, so none is
    made that leaves it out."""
    foreign: ConflictCandidate = {"value": "o/f", "role": "declared", "source": "x|"}
    typed = union_conflict([("o/a", _FILE), ("o/b", _CARD)])
    held = caller_conflict(
        (typed, UntypedConflict((foreign,))), [("o/z", _CALLER)], [("o/a", _FILE)]
    )
    assert isinstance(held, UntypedConflict)
    assert [c["value"] for c in held.candidates] == ["o/z", "o/a", "o/b", "o/f"]
