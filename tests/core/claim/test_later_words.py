# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The words of a closed list a later Pitloom added: which word is one, who
may let one through, what a reader forgives and what stays refused.

See also: ``tests/assemble/test_fragments_later_words.py`` (the merge).
"""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3._run_record_check import run_record_is_valid
from pitloom.core import claim as cm
from pitloom.core.claim import later_words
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
_DEFAULT = {
    "asserter": "sbom-tool",
    "basis": "measured",
    "method": "derived",
    "technique": "content-hash",
}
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
        if _imports_later_words(path)
    }
    assert found == _MAY_SKIP


def _imports_later_words(path: Path) -> bool:
    """Whether *path* imports the module, however the import is written."""
    package = ["pitloom", *path.relative_to(_SRC).parts[:-1]]
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else []
            module = ".".join([*base, *filter(None, [node.module])])
            names = [module, *(f"{module}.{alias.name}" for alias in node.names)]
        else:
            continue
        if "pitloom.core.claim.later_words" in names:
            return True
    return False


@pytest.mark.parametrize(
    ("word", "later"),
    [
        (_LATER, True),
        ("a" * 64, True),
        ("a" * 65, False),
        ("Word-Of-Later", False),
        ("word_of_later", False),
        ("word-of-later\n", False),
        ("", False),
        (3, False),
        # In a closed list, of any key: not new, so not skipped.
        ("near-miss", False),
        ("measured", False),
        ("content-hash", False),
        ("withheld", False),
        ("file", False),
    ],
)
def test_which_word_is_taken_for_a_later_one(word: object, later: bool) -> None:
    assert is_later_word(word) is later


@pytest.mark.parametrize(
    ("key", "word"),
    [("applies_to", "measured"), ("reason", "file"), ("reason", "package")],
)
def test_a_known_word_in_a_wrong_place_is_no_later_one(key: str, word: str) -> None:
    value = [word] if key == "applies_to" else word
    record = {**_DEFAULT, "applies_to": ["file"], key: value}
    if key == "reason":
        record["basis"] = "not-measured"
    statement = {
        "schema": cm.RUN_SCHEMA,
        "kind": "run",
        "setting": {},
        "scope": {},
        "default": {"verified_using": record},
    }
    assert not run_record_is_valid(statement)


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


def test_each_problem_is_placed_once_however_many_words(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Not once for each word: a record of many candidates with later words
    took a time that grew with the square of their number."""
    placed: list[str] = []
    # pylint: disable-next=protected-access
    real = later_words._placed

    def counted(place: str) -> tuple[str, str]:
        placed.append(place)
        return real(place)

    monkeypatch.setattr(later_words, "_placed", counted)
    entry = {**_SELECTED, "asserter": "new-party", "status": "new-status"}
    statement = _statement(*({**entry, "value": str(i)} for i in range(50)))
    read = parse_conflict_statement(statement)
    placed.clear()
    assert read.usable_record is not None
    assert len(placed) <= len(read.problems)


_SELECTED = {
    "asserter": "originator",
    "basis": "declared",
    "kind": "card",
    "slot": "version",
    "source": "a.txt",
    "status": "selected",
    "value": "1",
}
_PASSED = {
    "asserter": "originator",
    "basis": "declared",
    "kind": "card",
    "source": "a.txt",
    "status": "passed-over",
    "value": "2",
}
_TOOL = {
    "asserter": "sbom-tool",
    "basis": "measured",
    "method": "new-method",
    "status": "passed-over",
    "value": "2",
}


def _statement(*candidates: dict[str, Any]) -> dict[str, Any]:
    return {
        "candidate": list(candidates),
        "field": "version",
        "kind": cm.CONFLICT_KIND,
        "rule": {"version": "source-order"},
        "schema": cm.CONFLICT_SCHEMA,
    }


_LATER_KIND = {**_PASSED, "kind": "new-kind"}
_LATER_METHOD = {**_PASSED, "method": "new-method"}


@pytest.mark.parametrize(
    ("candidates", "usable"),
    [
        ((_SELECTED, _LATER_KIND), True),
        ((_SELECTED, {**_LATER_KIND, "location": ["x"]}), False),
        ((_SELECTED, {**_LATER_KIND, "listed": "a.txt"}), False),
        # Alike but for a later word, whichever of the two holds it.
        ((_SELECTED, _PASSED, _LATER_METHOD), True),
        ((_SELECTED, _LATER_METHOD, _PASSED), True),
        ((_SELECTED, _LATER_METHOD, {**_PASSED, "method": "other-new"}), True),
        ((_SELECTED, _PASSED, _PASSED), False),
        ((_SELECTED, _LATER_METHOD, _LATER_METHOD), False),
        # A later method may be one that needs no source.
        ((_SELECTED, _TOOL), True),
        ((_SELECTED, {**_TOOL, "asserter": "new-party"}), True),
        ((_SELECTED, {**_TOOL, "asserter": "originator"}), False),
        ((_SELECTED, {**_TOOL, "method": "parsed"}), False),
    ],
    ids=[
        "later-kind",
        "kind-and-location",
        "kind-and-listed",
        "word-second",
        "word-first",
        "two-words",
        "repeated",
        "repeated-with-word",
        "no-source",
        "no-source-later-asserter",
        "no-source-originator",
        "no-source-known-method",
    ],
)
def test_a_later_word_neither_hides_nor_makes_a_fault(
    candidates: tuple[dict[str, Any], ...], usable: bool
) -> None:
    read = parse_conflict_statement(_statement(*candidates))
    assert (read.usable_record is not None) is usable, read.problems


@pytest.mark.parametrize("key", ["asserter", "basis", "kind", "method"])
def test_a_record_with_an_unread_agreeing_source_is_one_read_past_a_word(
    key: str,
) -> None:
    entry = {"source": "z", key: "new-word"}
    statement = _statement({**_SELECTED, "agrees": [entry]}, _PASSED)
    assert parse_conflict_statement(statement, keep_unread=True).skipped


_AUTHOR = {**_PASSED, "asserter": "sbom-author"}


@pytest.mark.parametrize("asserter", ["sbom-author", "ai-agent"])
def test_a_later_method_of_a_claim_that_may_have_none_is_refused(
    asserter: str,
) -> None:
    candidate = {**_AUTHOR, "asserter": asserter, "basis": "inferred"}
    assert (
        parse_conflict_statement(_statement(_SELECTED, candidate)).usable_record
        is not None
    )
    read = parse_conflict_statement(
        _statement(_SELECTED, {**candidate, "method": "new-method"})
    )
    assert read.record is None and not read.unknown
    assert [p.code for p in read.problems] == ["value-not-in-list"]


@pytest.mark.parametrize(
    ("changed", "excused"),
    [
        # Of an originator, no claim but a candidate's has a reason.
        ({"basis": "new-basis", "reason": "x"}, False),
        ({"basis": "new-basis", "reason": "x", "asserter": "sbom-tool"}, True),
        ({"basis": "new-basis"}, True),
        ({"method": "new-method", "asserter": "sbom-author"}, False),
        ({"method": "new-method"}, True),
    ],
    ids=["reason", "tool-reason", "no-reason", "author-method", "method"],
)
def test_no_word_is_later_where_the_asserter_may_have_nothing(
    changed: dict[str, str], excused: bool
) -> None:
    record = {"asserter": "originator", **changed}
    key = "basis" if "basis" in changed else "method"
    assert (key in {w.key for w in claim_record_words(record)}) is excused
