# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``Listed`` part of a source: the name of a file on disk as its
directory lists it, written only when it differs from ``Source``, its NFC
form. Present, it is one more key of the string and of the record; absent,
there is no key at all (never an empty one).

See also: ``test_check.py`` (the two rules as bad claims),
tests/core/test_source_path.py (the helper that gives both names).
"""

from __future__ import annotations

import dataclasses
import json
import unicodedata

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.legacy_entry import claims_entry, place_entry
from pitloom.export._spdx3_credentials import _find

_NFC = "src/pk/caf\u00e9.py"
_NFD = unicodedata.normalize("NFD", _NFC)
_WITH = cm.SourceRef(label=_NFC, kind=cm.KIND_ARTIFACT_CONTENT, listed=_NFD)
_WITHOUT = cm.SourceRef(label=_NFC, kind=cm.KIND_ARTIFACT_CONTENT)


def _claim(source: cm.SourceRef) -> cm.Claim:
    return cm.Claim(
        field="license", source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED
    )


def _outcome(source: cm.SourceRef) -> cm.SourceOutcome:
    return cm.SourceOutcome(
        source=source, outcome="refused", reason="over-model-extract-size"
    )


def test_listed_is_written_after_the_other_source_parts() -> None:
    assert _NFD != _NFC
    source = dataclasses.replace(_WITH, location="l", container="c")
    text = cm.claim_string(_claim(source))
    keys = [segment.partition(":")[0] for segment in text.split(" | ")]
    assert keys[:5] == ["Source", "Kind", "Location", "Container", "Listed"]
    assert f"Source: {_NFC} | " in text and f" | Listed: {_NFD} | " in text


@pytest.mark.parametrize("source", [_WITH, _WITHOUT], ids=["listed", "none"])
def test_a_claim_round_trips_as_string_and_as_record(source: cm.SourceRef) -> None:
    claim = _claim(source)
    assert not cm.claim_problems(claim)
    parsed = cm.parse_claim_string(cm.claim_string(claim), field="license")
    assert (parsed.claim, parsed.problems) == (claim, ())
    record = json.loads(json.dumps(cm.claim_record(claim)))
    read = cm.parse_claim_record(record, field="license")
    assert (read.claim, tuple(read.problems)) == (claim, ())
    # The record holds each name exact, the two apart.
    assert record["source"] == _NFC
    assert record.get("listed") == source.listed


def test_no_listed_name_is_no_key_at_all() -> None:
    """Absent, not empty: no ``Listed`` in the string, no ``listed`` in
    the record, of a claim or of an outcome."""
    claim = _claim(_WITHOUT)
    assert "Listed" not in cm.claim_string(claim)
    assert "listed" not in cm.claim_record(claim)
    assert "Listed" not in cm.outcome_string(_outcome(_WITHOUT))


@pytest.mark.parametrize("source", [_WITH, _WITHOUT], ids=["listed", "none"])
def test_an_outcome_round_trips(source: cm.SourceRef) -> None:
    outcome = _outcome(source)
    assert not cm.outcome_problems(outcome)
    parsed = cm.parse_outcome_string(cm.outcome_string(outcome))
    assert (parsed.outcome, parsed.problems) == (outcome, ())


@pytest.mark.parametrize(
    ("listed", "codes"),
    [
        (_NFC, ["listed-same-as-source"]),
        ("src/pk/other.py", ["listed-not-of-source"]),
        (_NFD, []),
    ],
    ids=["same", "other-name", "its-listed-form"],
)
def test_the_rules_of_listed_hold_for_an_outcome_too(
    listed: str, codes: list[str]
) -> None:
    source = dataclasses.replace(_WITH, listed=listed)
    found = [(p.code, p.place) for p in cm.outcome_problems(_outcome(source))]
    assert found == [(code, "listed") for code in codes]
    assert [p.code for p in cm.claim_problems(_claim(source))] == codes


def test_listed_without_a_source_is_dropped() -> None:
    """As the other parts of a source are: ``no-source``, in the string
    and in the record."""
    parsed = cm.parse_claim_string(f"Listed: {_NFD} | Basis: declared", field="f")
    assert parsed.claim.source is None
    assert [p.code for p in parsed.problems] == ["no-source"]
    read = cm.parse_claim_record({"listed": _NFD, "basis": "declared"}, field="f")
    assert read.claim.source is None
    assert [(p.code, p.place) for p in read.problems] == [("no-source", "listed")]
    assert cm.parse_outcome_string(f"Listed: {_NFD} | Outcome: used").outcome is None


def test_a_listed_name_that_is_not_text_is_a_problem() -> None:
    record = {**cm.claim_record(_claim(_WITH)), "listed": 3}
    read = cm.parse_claim_record(record, field="license")
    assert read.claim.source == _WITHOUT
    assert [(p.code, p.place) for p in read.problems] == [
        ("value-not-string", "listed")
    ]


def test_a_lone_surrogate_has_no_listed_form_and_is_written() -> None:
    """A name with an undecodable byte is its own NFC form: a source of it
    has no ``Listed``, and one given it anyway is reported, not raised."""
    name = "a\udcff.py"
    assert unicodedata.normalize("NFC", name) == name
    plain = cm.SourceRef(label=name, kind=cm.KIND_ARTIFACT_CONTENT)
    assert not cm.claim_problems(_claim(plain))
    assert "Listed" not in cm.claim_string(_claim(plain))
    given = dataclasses.replace(plain, listed=name)
    assert [p.code for p in cm.claim_problems(_claim(given))] == [
        "listed-same-as-source"
    ]


def test_a_legacy_entry_keeps_the_listed_name() -> None:
    """The entry of a claim is its claim string: the name is in it."""
    assert f"Listed: {_NFD}" in claims_entry(_claim(_WITH))


def test_the_credential_check_reads_the_listed_name_of_an_outcome() -> None:
    """Every value of an outcome string is read for a credential."""
    text = cm.outcome_string(_outcome(_WITH))
    # pylint: disable-next=protected-access
    assert ("listed", _NFD) in _find._outcome_values(text)
    # pylint: disable-next=protected-access
    plain = dict(_find._outcome_values(cm.outcome_string(_outcome(_WITHOUT))))
    assert "listed" not in plain and plain["source"] == _NFC


def test_a_renamed_source_takes_the_new_name_s_listed_form() -> None:
    """A claim kept under another name does not keep the old name's
    ``Listed``: it is the new name's (none, when that has none)."""
    entry = ClaimEntry.of((_claim(_WITH),))
    moved = place_entry(entry, _NFC, "pk/other.py", None)
    assert isinstance(moved, ClaimEntry)
    assert [c.source for c in moved.claims] == [
        dataclasses.replace(_WITH, label="pk/other.py", listed=None)
    ]
    inside = cm.SourceRef(label=_NFC, container="pk.whl", listed=_NFD)
    held = place_entry(entry, _NFC, "x", inside)
    assert isinstance(held, ClaimEntry)
    assert held.claims[0].source == dataclasses.replace(_WITH, container="pk.whl")


@pytest.mark.parametrize("listed", [None, "new-listed.py"], ids=["none", "its-own"])
def test_a_renamed_claim_string_takes_the_new_name_s_listed_form(
    listed: str | None,
) -> None:
    """One rule with a kept claim: the old name's ``Listed`` never stays
    beside the new name; the new name's own is written in its place, after
    the other parts of the source."""
    source = dataclasses.replace(_WITH, location="l", container="c")
    text = cm.claim_text(dataclasses.replace(_claim(source), note="n"))
    moved = cm.relabel_claim_text(text, _NFC, "new.py", listed)
    parsed = cm.parse_claim_string(moved, field="license")
    assert not parsed.problems
    assert parsed.claim.source == dataclasses.replace(
        source, label="new.py", listed=listed
    )
    assert parsed.claim.note == "n"
    assert _NFD not in moved
    # A string with no Listed gets the new name's too, and nothing else moves.
    plain = cm.claim_text(_claim(_WITHOUT))
    again = cm.relabel_claim_text(plain, _NFC, "new.py", listed)
    assert cm.parse_claim_string(again, field="license").claim.source == (
        dataclasses.replace(_WITHOUT, label="new.py", listed=listed)
    )
    assert cm.relabel_claim_text(plain, "another", "new.py", listed) == plain


def test_place_entry_names_a_claim_string_by_the_file_s_own_source() -> None:
    read = cm.SourceRef(label="tmp123.gguf", kind=cm.KIND_ARTIFACT_CONTENT)
    own = cm.SourceRef(label=_NFC, listed=_NFD)
    placed = place_entry(cm.claim_text(_claim(read)), "tmp123.gguf", _NFD, None, own)
    assert cm.parse_claim_string(placed, field="license").claim.source == _WITH
    old_form = "Source: tmp123.gguf | Field: x"
    assert place_entry(old_form, "tmp123.gguf", _NFD, None, own) == (
        f"Source: {_NFD} | Field: x"
    )
    kept = place_entry(ClaimEntry.of((_claim(read),)), "tmp123.gguf", _NFD, None, own)
    assert isinstance(kept, ClaimEntry)
    assert [c.source for c in kept.claims] == [_WITH]
