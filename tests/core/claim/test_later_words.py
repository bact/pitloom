# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The words of a closed list a later Pitloom added: which word is one, who
may let one through, what a reader forgives and what stays refused.

See also: ``tests/assemble/test_fragments_later_words.py`` (the merge).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3._run_record_check import run_record_is_valid
from pitloom.core import claim as cm
from pitloom.core.claim._problems import problem
from pitloom.core.claim.conflict import parse_conflict_statement
from pitloom.core.claim.later_words import (
    LaterWord,
    claim_record_words,
    claim_string_words,
    conflict_words,
    is_later_word,
    later_outcome,
    outcome_words,
    standing,
)
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claim_entry
from tests.scripts import _claim_schemas as cs
from tests.scripts.test_claim_schemas_later_words import _PLACES, _with

pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]

_LATER = "word-of-later"
_SRC = Path(__file__).resolve().parents[3] / "src" / "pitloom"

#: The only modules that may let a later word through: the merge's readers
#: and the conflict parser.
_MAY_SKIP = {
    "assemble/spdx3/_fragments_later_words.py",
    "assemble/spdx3/_fragments_outcomes.py",
    "assemble/spdx3/_run_record_check.py",
    "core/claim/_conflict_json.py",
}


def test_only_merge_readers_and_the_conflict_parser_skip_a_word() -> None:
    found = {
        path.relative_to(_SRC).as_posix()
        for path in _SRC.rglob("*.py")
        if "claim.later_words import" in path.read_text(encoding="utf-8")
    }
    assert found == _MAY_SKIP


@pytest.mark.parametrize(
    ("key", "word", "later"),
    [
        ("reason", _LATER, True),
        ("reason", "a" * 64, True),
        ("reason", "a" * 65, False),
        ("reason", "Word-Of-Later", False),
        ("reason", "word_of_later", False),
        ("reason", "word-of-later\n", False),
        ("reason", "", False),
        ("reason", 3, False),
        # Known under its key, or under another: not new, so not skipped.
        ("reason", "near-miss", False),
        ("reason", "measured", False),
        ("technique", "content-hash", False),
        ("basis", "withheld", False),
        ("applies_to", "file", False),
        ("applies_to", _LATER, True),
    ],
)
def test_which_word_is_taken_for_a_later_one(
    key: str, word: object, later: bool
) -> None:
    assert is_later_word(key, word) is later


@pytest.mark.parametrize(
    ("name", "place", "statement", "path", "words"),
    [p for p in _PLACES if p[0] in (cs.RUN, cs.CONFLICT)],
    ids=[
        f"{p[0].split('-')[0]}-{p[1]}" for p in _PLACES if p[0] in (cs.RUN, cs.CONFLICT)
    ],
)
def test_every_place_of_a_word_is_read_past_a_later_one(
    name: str,
    place: str,
    statement: dict[str, Any],
    path: tuple[str | int, ...],
    words: tuple[str, ...],
) -> None:
    assert place and words
    for word, kept in ((_LATER, True), ("Not Kebab", False)):
        altered = _with(statement, path, word)
        kept = kept or path[-1] == "reason_class"  # a class costs nothing
        if name == cs.RUN:
            assert run_record_is_valid(altered) is kept, word
        else:
            read = parse_conflict_statement(altered)
            assert (read.usable_record is not None) is kept, (word, read.problems)


def _outcome(**changed: str) -> str:
    keys = {
        "Source": "m.gguf",
        "Kind": "artifact-content",
        "Outcome": "refused",
        "Reason": "reader-not-run",
        "Reason-Class": "policy",
        **{key.replace("_", "-"): value for key, value in changed.items()},
    }
    return " | ".join(f"{key}: {value}" for key, value in keys.items() if value)


@pytest.mark.parametrize(
    "text",
    [
        _outcome(Reason=_LATER),
        _outcome(Reason=_LATER, Reason_Class="fault"),
        _outcome(Reason=_LATER, Reason_Class=_LATER),
        _outcome(Reason=_LATER, Reason_Class=""),
        _outcome(Outcome=_LATER),
        _outcome(Outcome=_LATER, Reason="", Reason_Class=""),
        _outcome(Kind=_LATER),
    ],
)
def test_an_outcome_with_a_later_word_stands_and_the_checks_refuse_it(
    text: str,
) -> None:
    assert outcome_words(text)
    assert all(p.code.startswith("reason-class-") for p in later_outcome(text))
    assert cm.outcome_text_problems(text)


@pytest.mark.parametrize(
    ("text", "code"),
    [
        (_outcome(Reason="reader_not_run"), "reason-not-of-outcome"),
        (_outcome(Reason="several-texts"), "reason-not-of-outcome"),
        (_outcome(Reason="measured"), "reason-not-of-outcome"),
        (_outcome(Outcome="used", Reason=_LATER), "reason-not-allowed"),
        (_outcome(Outcome="unavailable", Reason=_LATER), "outcome-unavailable"),
        (_outcome(Reason=_LATER, Kind=""), "kind-missing"),
        (_outcome(Outcome=_LATER, Kind=""), "kind-missing"),
        (_outcome(Reason=_LATER) + " | Basis: measured", "unknown-key"),
        (_outcome(Reason=_LATER) + " | loose", "no-key"),
    ],
)
def test_a_second_fault_stands(text: str, code: str) -> None:
    assert code in {p.code for p in later_outcome(text)}


_CLAIM = cm.Claim(
    field="version",
    source=cm.SourceRef(label="a.txt", kind="artifact-content"),
    asserter="originator",
    basis="declared",
    value="v",
)


@pytest.mark.parametrize(
    "claim",
    [
        replace(_CLAIM, method="parsed", technique=_LATER),
        replace(_CLAIM, rule=_LATER),
        replace(_CLAIM, asserter="sbom-tool", basis="not-measured", reason=_LATER),
    ],
    ids=["technique", "rule", "reason"],
)
def test_a_writer_still_refuses_an_unknown_word(claim: cm.Claim) -> None:
    assert cm.claim_problems(claim)
    with pytest.raises(InternalError):
        claim_entry(claim)


def test_a_record_read_past_a_word_says_so() -> None:
    """A grade counts places, so the candidate of a later status is kept."""
    found = next(p for p in _PLACES if p[1] == "candidate status")
    read = parse_conflict_statement(_with(found[2], found[3], _LATER))
    assert read.skipped
    assert read.usable_record is not None
    assert read.usable_record.candidates[0].status == _LATER
    assert [(w.scope, w.key) for w in read.unknown] == [("candidate[0]", "status")]
    sound = parse_conflict_statement(found[2])
    assert not sound.skipped and not sound.unknown


@pytest.mark.parametrize(
    "words",
    [
        conflict_words({"candidate": ["x"], "grade": ["x"], "rule": {}}),
        conflict_words({"candidate": "x", "grade": {}, "rule": []}),
        claim_record_words({"agrees": ["x"], "change": "x"}),
        outcome_words("no keys here"),
    ],
    ids=["odd-items", "odd-lists", "odd-record", "odd-outcome"],
)
def test_a_value_of_the_wrong_shape_holds_no_word(words: list[object]) -> None:
    assert not words


def test_an_unknown_outcome_with_no_source_still_needs_one() -> None:
    codes = {p.code for p in later_outcome(f"Outcome: {_LATER}")}
    assert "source-missing" in codes


@pytest.mark.parametrize(
    ("code", "place", "word", "stands"),
    [
        ("coexisting-rule-wrong", "", ("rule[0]", "rule"), False),
        ("candidate-repeated", "candidate[1]", ("candidate[1]", "basis"), False),
        ("candidate-repeated", "candidate[1]", ("candidate[0]", "basis"), True),
    ],
)
def test_a_rule_over_several_parts_is_forgiven_with_its_word(
    code: str, place: str, word: tuple[str, str], stands: bool
) -> None:
    found = (problem(code, place),)
    assert bool(standing(found, [LaterWord(*word, _LATER)])) is stands


def test_each_later_word_of_a_change_list_is_one() -> None:
    found = claim_string_words(f"Source: a | Change: {_LATER}, other-later")
    assert [word.word for word in found] == [_LATER, "other-later"]
