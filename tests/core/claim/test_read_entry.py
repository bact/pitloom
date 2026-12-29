# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :class:`pitloom.core.claim.entry.ReadEntry`: the entry of a
licence that a reader of Pitloom's made, and the conflict record of two.

See also: tests/core/test_field_conflict.py,
tests/extract/project/test_conflict_records_license.py.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry, ReadEntry, edited_entry
from pitloom.core.field_conflict import (
    ConflictSide,
    UntypedConflict,
    conflict_candidates,
    source_order_conflict,
    with_conflict,
)
from pitloom.extract._license_entries import (
    LicenceOrigin,
    matched_claim,
    matched_licence_entry,
    stated_claim,
    stated_licence_entry,
)


def _origin(label: str) -> LicenceOrigin:
    return LicenceOrigin(cm.SourceRef(label=label, kind=cm.KIND_MANIFEST))


def _side(value: str, label: str) -> ConflictSide:
    return ConflictSide(value, stated_licence_entry(_origin(label)))


@pytest.mark.parametrize(
    ("write", "claim_of"),
    [
        (stated_licence_entry, stated_claim),
        (matched_licence_entry, matched_claim),
    ],
)
def test_the_entry_is_the_string_of_its_claim(
    write: Callable[[LicenceOrigin], ReadEntry],
    claim_of: Callable[[LicenceOrigin], cm.Claim],
) -> None:
    entry = write(_origin("setup.py"))
    assert isinstance(entry, ReadEntry)
    assert entry.claim == claim_of(_origin("setup.py"))
    assert entry == cm.claim_text(entry.claim)
    assert json.loads(json.dumps(entry)) == str(entry)


def test_a_change_of_the_first_claim_keeps_the_kind_of_entry() -> None:
    """What Pitloom read is told from what a caller gave
    (:class:`~pitloom.core.claim.entry.ClaimEntry`) after a change too."""
    first, beside = (stated_claim(_origin(label)) for label in ("a", "b"))

    def with_note(claim: cm.Claim) -> cm.Claim:
        return replace(claim, note="n")

    for kind in (ReadEntry, ClaimEntry):
        entry = kind.of((first, beside))
        edited = edited_entry(entry, with_note)
        assert isinstance(edited, ClaimEntry)
        assert isinstance(edited, ReadEntry) is (kind is ReadEntry)
        assert edited.claims == (with_note(first), beside)
        assert edited != entry


def test_an_entry_edited_as_text_keeps_no_claim() -> None:
    entry = stated_licence_entry(_origin("setup.py"))
    edited = [entry + " | Note: n", f"{entry}", entry[:-1]]
    assert not [text for text in edited if isinstance(text, ReadEntry)]
    held = source_order_conflict(
        "license", ConflictSide("MIT", edited[0]), _side("0BSD", "setup.cfg")
    )
    assert isinstance(held, UntypedConflict)


def test_a_joined_record_writes_what_the_two_wrote() -> None:
    kept, first, second = (
        _side("MIT", "setup.py"),
        _side("0BSD", "setup.cfg"),
        _side("ISC", "PKG-INFO"),
    )
    one = source_order_conflict("license", kept, first)
    two = source_order_conflict("license", kept, second)
    (joined,) = with_conflict((one,), two)
    assert isinstance(joined, cm.ConflictRecord)
    assert len(joined.candidates) == 3
    assert conflict_candidates([joined]) == conflict_candidates([one, two])
    # Another licence kept is another winner, and an untyped one no record.
    other = source_order_conflict("license", _side("ISC", "setup.py"), first)
    assert with_conflict((one,), other) == (one, other)
    plain = source_order_conflict("license", kept, ConflictSide("ISC", "Source: x"))
    assert with_conflict((one,), plain) == (one, plain)
    assert with_conflict((plain,), one) == (plain, one)
