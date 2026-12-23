# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :class:`pitloom.core.claim.entry.LegacyEntry`: today's
provenance string that keeps the claim it was printed from. Every reader
but the conflict record takes it for the plain string it is.

See also: tests/core/test_field_conflict.py,
tests/extract/project/test_conflict_records_license.py.
"""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest

from pitloom.assemble.spdx3._provenance_encoders import PitloomV2Encoder
from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.field_conflict import (
    ConflictSide,
    TypedConflict,
    UntypedConflict,
    conflict_candidates,
    entry_role,
    source_order_conflict,
    with_conflict,
)
from pitloom.core.legacy_entry import relabel_entry
from pitloom.extract._license_entries import (
    LicenceOrigin,
    matched_licence_entry,
    stated_claim,
    stated_licence_entry,
)


def _origin(label: str) -> LicenceOrigin:
    return LicenceOrigin(cm.SourceRef(label=label, kind=cm.KIND_MANIFEST))


def _side(value: str, label: str) -> ConflictSide:
    return ConflictSide(value, stated_licence_entry(_origin(label)))


def test_the_entry_is_the_string_and_keeps_its_claim() -> None:
    entry = stated_licence_entry(_origin("setup.py"))
    assert isinstance(entry, LegacyEntry)
    assert entry == "Source: setup.py"
    assert entry.claim == stated_claim(_origin("setup.py"))
    assert not isinstance(entry, cm.ClaimText)
    encoder = PitloomV2Encoder()
    assert encoder.encode({"license": entry}, ()) == encoder.encode(
        {"license": str(entry)}, ()
    )
    assert json.dumps(entry) == '"Source: setup.py"'


@pytest.mark.parametrize("write", [stated_licence_entry, matched_licence_entry])
def test_an_entry_with_a_rule_keeps_no_claim(write: Callable[..., str]) -> None:
    """The claim does not hold the rule the entry names, so a record made
    from it would lose it."""
    assert isinstance(write(_origin("LICENSE")), LegacyEntry)
    ruled = write(_origin("LICENSE"), rule="single-text")
    assert not isinstance(ruled, LegacyEntry)


def test_an_edited_entry_keeps_no_claim() -> None:
    entry = stated_licence_entry(_origin("setup.py"))
    edited = [entry + " | Note: n", f"{entry}", entry.strip() + "", entry[:-1]]
    edited.append(relabel_entry(entry, "setup.py", "other.py"))
    assert not [text for text in edited if isinstance(text, LegacyEntry)]
    held = source_order_conflict(
        "license", ConflictSide("MIT", edited[0]), _side("0BSD", "setup.cfg")
    )
    assert isinstance(held, UntypedConflict)


def test_the_role_of_a_slot_is_not_read_from_it() -> None:
    """A concluded licence's candidate keeps the role of its slot, as with
    a plain string."""
    assert entry_role(stated_licence_entry(_origin("LICENSE")), "detected") == (
        "detected"
    )


def test_a_joined_record_writes_what_the_two_wrote() -> None:
    kept, first, second = (
        _side("MIT", "setup.py"),
        _side("0BSD", "setup.cfg"),
        _side("ISC", "PKG-INFO"),
    )
    one = source_order_conflict("license", kept, first)
    two = source_order_conflict("license", kept, second)
    (joined,) = with_conflict((one,), two)
    assert isinstance(joined, TypedConflict)
    assert len(joined.record.candidates) == 3
    assert conflict_candidates([joined]) == conflict_candidates([one, two])
    # Another licence kept is another winner, and an untyped one no record.
    other = source_order_conflict("license", _side("ISC", "setup.py"), first)
    assert with_conflict((one,), other) == (one, other)
    plain = source_order_conflict("license", kept, ConflictSide("ISC", "Source: x"))
    assert with_conflict((one,), plain) == (one, plain)
    assert with_conflict((plain,), one) == (plain, one)
