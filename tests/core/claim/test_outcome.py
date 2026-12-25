# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The string of a source outcome: its writer, its parser and its keys,
and the reason a model file over the extract cap records.

See also: tests/core/claim/test_string.py (the grammar it shares),
tests/core/claim/test_fields.py (the list ``source_outcome``).
"""

from __future__ import annotations

import pytest

from pitloom.core.claim import (
    CATALOGUE_TO_REASON,
    KIND_ARTIFACT_CONTENT,
    OUTCOME_KEY_ORDER,
    REASON_OVER_MODEL_EXTRACT_SIZE,
    REASONS,
    ClaimProblem,
    SourceOutcome,
    SourceRef,
    outcome_problems,
    outcome_string,
    outcome_text_problems,
    parse_claim_string,
    parse_outcome_string,
    reason_class,
)
from pitloom.core.run_settings import SETTING_MODEL_EXTRACT_SIZE, setting_reason

_CAPPED = SourceOutcome(
    source=SourceRef(label="model.gguf", kind=KIND_ARTIFACT_CONTENT),
    outcome="refused",
    reason="over-model-extract-size",
)


def _codes(problems: tuple[ClaimProblem, ...]) -> list[tuple[str, str]]:
    return [(item.code, item.place) for item in problems]


def test_an_outcome_is_written_in_the_page_s_order() -> None:
    assert outcome_string(_CAPPED) == (
        "Source: model.gguf | Kind: artifact-content | Outcome: refused | "
        "Reason: over-model-extract-size | Reason-Class: limit"
    )
    assert OUTCOME_KEY_ORDER == (
        "Source",
        "Kind",
        "Location",
        "Container",
        "Listed",
        "Outcome",
        "Reason",
        "Reason-Class",
        "Note",
    )


def test_every_key_is_written_and_read_back() -> None:
    full = SourceOutcome(
        source=SourceRef(
            label="m", kind=KIND_ARTIFACT_CONTENT, location="l", container="c"
        ),
        outcome="refused",
        reason="reader-not-run",
        note="a\nb\\c",
        element="e",
    )
    text = outcome_string(full)
    assert text == (
        "Source: m | Kind: artifact-content | Location: l | Container: c | "
        "Outcome: refused | Reason: reader-not-run | Reason-Class: policy | "
        "Note: a\\u000ab\\\\c"
    )
    parsed = parse_outcome_string(text, element="e")
    assert (parsed.outcome, parsed.problems) == (full, ())


def test_a_name_cannot_forge_a_segment_or_a_line() -> None:
    """A ``|`` in a file name is written ``\\u007c``; a display control as
    its escape; the string stays one line and reads back as one source,
    the ``|`` as itself."""
    hostile = SourceOutcome(
        source=SourceRef(
            label="a | Outcome: used\u202e.gguf", kind=KIND_ARTIFACT_CONTENT
        ),
        outcome="refused",
        reason="reader-not-run",
    )
    text = outcome_string(hostile)
    assert text.startswith("Source: a \\u007c Outcome: used\\u202e.gguf | Kind: ")
    assert "\u202e" not in text
    assert "\n" not in text
    parsed = parse_outcome_string(text)
    assert not parsed.problems
    assert parsed.outcome is not None
    assert parsed.outcome.outcome == "refused"
    assert parsed.outcome.source.label == "a | Outcome: used\\u202e.gguf"


@pytest.mark.parametrize(
    ("text", "problems", "read"),
    [
        (
            "Source: m | Outcome: refused | Basis: measured",
            [("unknown-key", "segment[3]")],
            True,
        ),
        (
            "Source: m | Outcome: kept",
            [("value-not-in-list", "segment[2].outcome")],
            False,
        ),
        (
            "Source: m | Kind: k",
            [("outcome-missing", ""), ("value-not-in-list", "segment[2].kind")],
            False,
        ),
        ("Outcome: refused", [("source-missing", "")], False),
        (
            "Source: m | Outcome: refused | Resolution-1: x",
            [("unknown-key", "segment[3]")],
            True,
        ),
    ],
    ids=["claim-key", "bad-outcome", "no-outcome", "no-source", "numbered-key"],
)
def test_a_bad_string_is_reported_never_guessed(
    text: str, problems: list[tuple[str, str]], read: bool
) -> None:
    parsed = parse_outcome_string(text)
    assert _codes(parsed.problems) == problems
    assert (parsed.outcome is not None) == read


def test_a_claim_string_does_not_take_an_outcome() -> None:
    """``Outcome`` is a key of an outcome string only: a claim string that
    has it reports it and drops it."""
    parsed = parse_claim_string("Source: m | Outcome: refused", field="f")
    assert _codes(parsed.problems) == [("unknown-key", "segment[2]")]


def test_the_extract_cap_s_reason_is_registered_and_checked() -> None:
    """The reason is ``over-`` and the run record's setting, a limit, the
    reason of the catalogue's variant; an outcome ``refused`` with it has no
    problem, and ``used`` with it one."""
    assert REASON_OVER_MODEL_EXTRACT_SIZE == setting_reason(SETTING_MODEL_EXTRACT_SIZE)
    assert REASON_OVER_MODEL_EXTRACT_SIZE in REASONS
    assert reason_class(REASON_OVER_MODEL_EXTRACT_SIZE) == "limit"
    assert (
        CATALOGUE_TO_REASON["over-cap/model-extract-size"]
        == REASON_OVER_MODEL_EXTRACT_SIZE
    )
    assert not outcome_problems(_CAPPED)
    used = SourceOutcome(
        source=_CAPPED.source, outcome="used", reason=REASON_OVER_MODEL_EXTRACT_SIZE
    )
    assert _codes(outcome_problems(used)) == [("reason-not-allowed", "reason")]


def test_the_problems_of_an_outcome_text_are_its_grammar_s_and_rules() -> None:
    """None for a valid string; a rule broken (``used`` with a reason);
    a string that names no outcome has its grammar's problems only."""
    text = outcome_string(_CAPPED)
    assert not outcome_text_problems(text)
    used = text.replace("refused", "used")
    assert _codes(outcome_text_problems(used)) == [("reason-not-allowed", "reason")]
    assert _codes(outcome_text_problems("Source: m")) == [("outcome-missing", "")]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Source: uv.lock | Kind: lock-file | Outcome: partial | "
            "Reason: entry-unsupported | Reason-Class: unable | Note: click",
            [],
        ),
        (
            "Source: m.safetensors | Kind: artifact-content | Outcome: partial | "
            "Reason: over-reader-field-limit | Reason-Class: limit | "
            "Note: per field, entry limit 1000",
            [],
        ),
        (
            "Source: Hugging Face Hub API | Kind: registry | Outcome: partial | "
            "Reason: over-hub-fetch-limit | Reason-Class: limit | "
            "Note: Hub dataset lookup, dataset limit 20",
            [],
        ),
        (
            "Source: m.gguf | Kind: artifact-content | Outcome: partial | "
            "Reason: source-malformed | Reason-Class: fault",
            [("reason-not-of-outcome", "reason")],
        ),
    ],
    ids=["dependency", "model", "hub", "failure-reason"],
)
def test_partial_takes_a_limit_or_an_unsupported_entry(
    text: str, expected: list[tuple[str, str]]
) -> None:
    """One ``partial`` serves three writers: a lock entry Pitloom does not
    support, a Hub fetch limit and a model reader's field limit pass R12; a
    failure's reason does not."""
    assert _codes(outcome_text_problems(text)) == expected
