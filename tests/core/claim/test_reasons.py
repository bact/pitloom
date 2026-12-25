# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the reasons of the claim model.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._reasons`, ``test_techniques.py``.
"""

from __future__ import annotations

import pytest

from pitloom.core.claim import _reasons as reasons_module
from pitloom.core.claim import _vocab_outcome
from pitloom.core.claim._reasons import (
    CATALOGUE_TO_REASON,
    REASON_CLASSES,
    REASON_TO_CLASS,
    reason_class,
    reasons_of_class,
    reasons_of_outcome,
)
from pitloom.core.evidence import REASON_CODES
from pitloom.messages import MESSAGES


def test_every_reason_has_one_class_and_every_class_is_used() -> None:
    assert set(REASON_TO_CLASS) == {
        *_vocab_outcome.REASONS,
        _vocab_outcome.REASON_ENTRY_UNSUPPORTED,
        *_vocab_outcome.NO_CLAIM_REASONS,
    }
    assert set(REASON_TO_CLASS.values()) == set(REASON_CLASSES)
    assert len(REASON_CLASSES) == 7


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        ("over-dataset-hash-size", "limit"),
        ("over-size-number-limit", "limit"),
        ("download-timeout", "limit"),
        ("over-hub-timeout", "limit"),
        ("over-hub-fetch-limit", "limit"),
        ("address-refused", "policy"),
        ("download-network-failed", "fault"),
        ("file-unreadable", "fault"),
        ("dir-unlistable", "fault"),
        ("lfs-pointer", "reference"),
        ("reader-not-run", "policy"),
        ("tool-missing", "unable"),
        ("weights-undecoded", "unable"),
        ("no-reader", "unable"),
        ("not-cached", "policy"),
        ("tool-failed", "fault"),
        ("tool-not-applicable", "unable"),
        ("access-denied", "denied"),
        ("no-match", "inconclusive"),
        ("statement-blocks", None),
        ("", None),
    ],
    ids=[
        "hash-cap",
        "number-cap",
        "timeout",
        "hub-timeout",
        "hub-fetch-limit",
        "address",
        "network",
        "file",
        "dir",
        "lfs",
        "reader",
        "means",
        "weights",
        "no-reader",
        "not-cached",
        "tool-failed",
        "not-applicable",
        "denied",
        "no-claim-reason",
        "conclusion-value",
        "empty",
    ],
)
def test_reason_class(reason: str, expected: str | None) -> None:
    assert reason_class(reason) == expected


def test_reasons_of_class_keeps_vocab_order_and_empty_if_unknown() -> None:
    assert reasons_of_class("limit") == (
        "over-dataset-hash-size",
        "over-model-extract-size",
        "over-size-number-limit",
        "download-timeout",
        "over-hub-timeout",
        "over-hub-fetch-limit",
        "over-reader-field-limit",
        "over-reader-model-limit",
        "over-license-file-limit",
    )
    assert reasons_of_class("policy") == (
        "reader-not-run",
        "address-refused",
        "not-cached",
        "outside-project",
    )
    assert reasons_of_class("fault")[-2:] == ("source-malformed", "tool-failed")
    assert reasons_of_class("unable")[-4:] == (
        "format-unsupported",
        "weights-undecoded",
        "no-reader",
        "tool-not-applicable",
    )
    assert reasons_of_class("denied") == ("access-denied",)
    assert not reasons_of_class("nope")
    flat = [r for c in REASON_CLASSES for r in reasons_of_class(c)]
    assert sorted(flat) == sorted(
        [*_vocab_outcome.REASONS, *_vocab_outcome.NO_CLAIM_REASONS]
    )
    assert reasons_of_class("inconclusive") == _vocab_outcome.NO_CLAIM_REASONS


def test_no_claim_reasons_are_separate_from_the_reasons() -> None:
    """They live in the vocabularies, not here; their class is their own."""
    assert "NO_CLAIM_REASONS" not in reasons_module.__all__
    assert not set(_vocab_outcome.NO_CLAIM_REASONS) & set(_vocab_outcome.REASONS)
    assert {REASON_TO_CLASS[r] for r in _vocab_outcome.NO_CLAIM_REASONS} == {
        "inconclusive"
    }


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        (
            "refused",
            tuple(
                r
                for r in _vocab_outcome.REASONS
                if r not in ("no-reader", "weights-undecoded")
            ),
        ),
        (
            "failed",
            tuple(r for r in _vocab_outcome.REASONS if r != "weights-undecoded"),
        ),
        ("inconclusive", _vocab_outcome.NO_CLAIM_REASONS),
        (
            "partial",
            (
                "over-dataset-hash-size",
                "over-model-extract-size",
                "over-size-number-limit",
                "download-timeout",
                "over-hub-timeout",
                "over-hub-fetch-limit",
                "over-reader-field-limit",
                "over-reader-model-limit",
                "over-license-file-limit",
                "entry-unsupported",
                "format-unsupported",
                "weights-undecoded",
            ),
        ),
        ("used", ()),
        ("unavailable", ()),
        ("other", ()),
    ],
)
def test_reasons_of_outcome(outcome: str, expected: tuple[str, ...]) -> None:
    assert reasons_of_outcome(outcome) == expected
    # both words of model provenance are reasons, each pinned to one
    # outcome (owner, 2026-12-21)
    assert {"no-reader", "weights-undecoded"} <= set(_vocab_outcome.REASONS)


def test_catalogue_codes_exist_and_map_to_reasons() -> None:
    assert set(CATALOGUE_TO_REASON) <= set(MESSAGES)
    assert set(CATALOGUE_TO_REASON.values()) <= set(_vocab_outcome.REASONS)


def test_catalogue_covers_every_reason_written_today() -> None:
    assert REASON_CODES <= set(CATALOGUE_TO_REASON.values())
    for code in REASON_CODES:
        keys = [k for k, v in CATALOGUE_TO_REASON.items() if v == code]
        assert code in keys or keys == [f"over-cap/{code[len('over-') :]}"]


def test_a_file_outside_its_project_has_a_reason_of_its_own() -> None:
    assert CATALOGUE_TO_REASON["file-unreadable"] == "file-unreadable"
    assert CATALOGUE_TO_REASON["file-unreadable/outside-project"] == "outside-project"
    assert REASON_TO_CLASS["outside-project"] == "policy"
