# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.field_conflict: what is held for a
project-metadata conflict, and the ``conflict/1`` candidates written from
it.

See also: ``tests/extract/project/test_conflict_records.py`` (the two
sites that record a conflict).
"""

from __future__ import annotations

import dataclasses
import logging
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.claim.technique_names import TECHNIQUE_WEIGHT_COMPARISON
from pitloom.core.field_conflict import (
    ConflictCandidate,
    ConflictSide,
    FieldConflict,
    TypedConflict,
    UntypedConflict,
    agreed_by,
    candidate_role,
    claim_candidate,
    conflict_candidates,
    entry_role,
    ruled_conflict,
    source_order_conflict,
    with_conflict,
)
from pitloom.core.field_origin import stated_claim
from pitloom.core.internal_error import InternalError

_PY = stated_claim(
    "version", cm.SourceRef(label="setup.py", kind="manifest", location="version")
)
_CFG = stated_claim(
    "version",
    cm.SourceRef(label="setup.cfg", kind="manifest", location="metadata.version"),
)
_INSTALLED = stated_claim(
    "version",
    cm.SourceRef(
        label="PKG-INFO",
        kind="core-metadata",
        location="Version",
        container="p.egg-info",
    ),
)
#: A claim Pitloom detected: a weight match of the Provenance Kit.
_MATCH = cm.Claim(
    field="version",
    source=cm.SourceRef(label="model.safetensors", kind="artifact-content"),
    asserter="sbom-tool",
    basis="detected",
    method="matched",
    technique=TECHNIQUE_WEIGHT_COMPARISON,
    tool="kit 1",
)
#: A value with a line feed, a pipe, a control and a bidi character.
_HOSTILE = "1.0\n| Asserter: sbom-tool\x07\u202e"


def _entry(*claims: cm.Claim) -> ClaimEntry:
    return ClaimEntry.of(claims)


def _side(value: object, claim: cm.Claim) -> ConflictSide:
    return ConflictSide(value, _entry(claim))


def _as_written(*sides: ConflictSide) -> list[ConflictCandidate]:
    return [
        {"value": side.value, "role": "declared", "source": side.entry}
        for side in sides
    ]


def _record(kept: ConflictSide, *dropped: ConflictSide) -> cm.ConflictRecord:
    """The typed record of *kept* over one *dropped* side, the others
    joined to it."""
    held: tuple[FieldConflict, ...] = ()
    for side in dropped:
        held = with_conflict(held, source_order_conflict("version", kept, side))
    (record,) = held
    assert isinstance(record, cm.ConflictRecord)
    return record


def test_claim_candidate_holds_its_claim_whole() -> None:
    """With the field of the record and the value of the side, and no
    element (the record names it); no slot for one passed over."""
    claim = dataclasses.replace(_PY, package="p", rule="explicit-pin", element="e")
    held = dataclasses.replace(claim, field="name", value="2.0", element=None)
    assert claim_candidate("name", claim, "2.0", "selected") == cm.Candidate(
        claim=held, status="selected", slot="name"
    )
    assert claim_candidate(
        "name", claim, "2.0", "passed-over", "version"
    ) == cm.Candidate(claim=held, status="passed-over", value_type="version")


@pytest.mark.parametrize(
    ("kept", "dropped"),
    [("2.0", "1.0"), ("", "1.0"), ("2.0", ""), (_HOSTILE, "1.0"), ("2.0", _HOSTILE)],
    ids=[
        "two-values",
        "kept-empty",
        "dropped-empty",
        "kept-hostile",
        "dropped-hostile",
    ],
)
def test_two_claims_make_a_typed_record(kept: str, dropped: str) -> None:
    """The one kept is ``selected`` in the field's slot, the other
    ``passed-over`` with none, by ``source-order``; an empty value that is
    stated is a candidate; text is held as read."""
    sides = (_side(kept, _PY), _side(dropped, _CFG))
    record = source_order_conflict("version", *sides)
    assert isinstance(record, cm.ConflictRecord)
    assert record == cm.ConflictRecord(
        field="version",
        candidates=(
            claim_candidate("version", _PY, kept, "selected"),
            claim_candidate("version", _CFG, dropped, "passed-over"),
        ),
        rules=(("version", "source-order"),),
    )
    assert not cm.conflict_problems(record)
    assert conflict_candidates([record]) == _as_written(*sides)


@pytest.mark.parametrize("kept_first", [True, False])
def test_a_ruled_record_keeps_the_order_written(kept_first: bool) -> None:
    """The record holds its candidates in the order ``conflict/1`` writes
    them; the winner and the rule are the same either way; a side's
    ``value_type`` reaches its candidate."""
    kept = _side("2.0", _PY)
    dropped = ConflictSide(">=3", _entry(_CFG), "specifier")
    record = ruled_conflict(
        "version", cm.RULE_EXPLICIT_PIN, kept, dropped, kept_first=kept_first
    )
    assert isinstance(record, cm.ConflictRecord)
    selected = claim_candidate("version", _PY, "2.0", "selected")
    passed = claim_candidate("version", _CFG, ">=3", "passed-over", "specifier")
    expected = (selected, passed) if kept_first else (passed, selected)
    assert record.candidates == expected
    assert record.rules == (("version", "explicit-pin"),)
    sides = (kept, dropped) if kept_first else (dropped, kept)
    assert conflict_candidates([record]) == _as_written(*sides)
    old = ConflictSide("2.0", "old form")
    untyped = ruled_conflict(
        "version", cm.RULE_EXPLICIT_PIN, old, dropped, kept_first=kept_first
    )
    old_sides = (old, dropped) if kept_first else (dropped, old)
    assert untyped == UntypedConflict(tuple(_as_written(*old_sides)))


def _unchecked(claim: cm.Claim) -> cm.ConflictRecord:
    """The record :func:`source_order_conflict` would hold for *claim*
    over ``setup.cfg``'s, with none of its checks."""
    return cm.ConflictRecord(
        field="version",
        candidates=(
            claim_candidate("version", claim, "2.0", "selected"),
            claim_candidate("version", _CFG, "1.0", "passed-over"),
        ),
        rules=(("version", "source-order"),),
    )


def test_a_record_that_breaks_a_rule_is_not_held(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Only the check fails: the record would print as the sides are. A
    ``DEBUG`` line names the field and the problem codes."""
    claim = dataclasses.replace(_PY, basis="measured")  # the originator's: R4
    sides = (_side("2.0", claim), _side("1.0", _CFG))
    codes = sorted({found.code for found in cm.conflict_problems(_unchecked(claim))})
    assert codes
    assert conflict_candidates([_unchecked(claim)]) == _as_written(*sides)
    with caplog.at_level(logging.DEBUG, logger="pitloom.core.field_conflict"):
        held = source_order_conflict("version", *sides)
    assert held == UntypedConflict(tuple(_as_written(*sides)))
    (record,) = caplog.records
    assert record.levelno == logging.DEBUG
    assert record.getMessage() == (
        f"conflict of version held untyped: the record breaks {', '.join(codes)}"
    )


@pytest.mark.parametrize(
    "facet",
    [
        {"package": "p"},
        {"rule": "explicit-pin"},
        {"superseded": "1.9"},
        {"change": cm.ChangeSteps(written="v2", kinds=("cut",))},
        {"agrees": (cm.Agreeing(source="a.toml", kind="manifest"),)},
    ],
    ids=["package", "rule", "superseded", "change", "agrees"],
)
def test_every_facet_of_a_claim_is_held_and_written(facet: dict[str, Any]) -> None:
    """Step 8 Q13 b: the record is typed, its candidate is the side's claim
    and ``conflict/1`` is the side's entry."""
    claim = dataclasses.replace(_PY, **facet)
    sides = (_side("2.0", claim), _side("1.0", _CFG))
    record = source_order_conflict("version", *sides)
    assert isinstance(record, cm.ConflictRecord)
    assert record.candidates[0].claim == dataclasses.replace(claim, value="2.0")
    assert conflict_candidates([record]) == _as_written(*sides)


@pytest.mark.parametrize("stated", ["2.0", "2"], ids=["the-same", "another"])
def test_a_claim_that_states_a_value_of_its_own(stated: str) -> None:
    """Held when it is the side's; one that states another is not made to
    say the side's. ``conflict/1`` is the entry either way."""
    sides = (_side("2.0", dataclasses.replace(_PY, value=stated)), _side("1", _CFG))
    held = source_order_conflict("version", *sides)
    assert isinstance(held, TypedConflict if stated == "2.0" else UntypedConflict)
    assert conflict_candidates([held]) == _as_written(*sides)


_LOCK = cm.Claim(
    field="locked_dependency",
    source=cm.SourceRef(label="pylock.toml", kind="lock-file", location="packages"),
    asserter="other-party",
    basis="detected",
    method="parsed",
    technique="call-keyword",
    tool="t 1",
)
_AGREEING = cm.Agreeing(
    source="pylock.toml",
    kind="lock-file",
    asserter="other-party",
    basis="detected",
    method="parsed",
    technique="call-keyword",
    tool="t 1",
)


def test_agreed_by_names_the_other_side_s_source_once() -> None:
    """Every facet an entry of ``agrees`` has a place for, after those the
    claim lists; ``conflict/1`` is written as before."""
    assert all(vars(_AGREEING).values())
    before = cm.Agreeing(source="a.toml", kind="manifest")
    kept = dataclasses.replace(_PY, agrees=(before,))
    record = _record(_side("2.0", kept), _side("1.0", _CFG))
    other = _record(_side("2.0", _LOCK), _side("1.0", _CFG))
    held = agreed_by(record, other)
    assert isinstance(held, TypedConflict)
    selected, passed = held.record.candidates
    assert selected.claim == dataclasses.replace(
        kept, value="2.0", agrees=(before, _AGREEING)
    )
    assert passed == record.candidates[1]
    assert conflict_candidates([held]) == conflict_candidates([record])
    assert agreed_by(held, other) is held


def test_agreed_by_leaves_a_conflict_with_nothing_to_name() -> None:
    record = _record(_side("2.0", _PY), _side("1.0", _LOCK))
    other = _record(_side("2.0", _LOCK), _side("1.0", _CFG))
    # The lock is a candidate of the record: passed over, it does not agree.
    assert agreed_by(record, other) is record
    plain = _record(_side("2.0", _PY), _side("1.0", _CFG))
    assert agreed_by(plain, other) != plain
    untyped = UntypedConflict(())
    assert agreed_by(untyped, other) is untyped
    assert agreed_by(plain, untyped) is plain
    unruled = dataclasses.replace(plain, candidates=plain.candidates[1:])
    assert agreed_by(unruled, other) is unruled
    assert agreed_by(plain, unruled) is plain
    made = dataclasses.replace(
        _LOCK, source=None, asserter="sbom-tool", method="synthesized", technique=None
    )
    made = dataclasses.replace(made, basis="inferred")
    no_source = _record(_side("2.0", made), _side("1.0", _CFG))
    assert agreed_by(plain, no_source) is plain
    # A source with no name would make the record break a rule.
    nameless = dataclasses.replace(_LOCK, source=cm.SourceRef(label=""))
    named = cm.ConflictRecord(
        field="version",
        candidates=(claim_candidate("version", nameless, "2.0", "selected"),),
    )
    assert agreed_by(plain, named) is plain


@pytest.mark.parametrize(
    ("kept", "dropped"),
    [
        (ConflictSide(2.0, _entry(_PY)), _side("1.0", _CFG)),
        (_side("2.0", _PY), ConflictSide(["1.0"], _entry(_CFG))),
        (ConflictSide("2.0", "Source: setup.py"), _side("1.0", _CFG)),
        (_side("2.0", _PY), ConflictSide("1.0", cm.claim_string(_CFG))),
        (ConflictSide("2.0", _entry(_PY, _INSTALLED)), _side("1.0", _CFG)),
    ],
    ids=[
        "kept-not-text",
        "dropped-not-text",
        "kept-no-claim",
        "dropped-claim-string",
        "kept-two-claims",
    ],
)
def test_a_side_that_is_not_one_claim_keeps_the_conflict_untyped(
    kept: ConflictSide, dropped: ConflictSide
) -> None:
    """A value that is no text, an entry that keeps no claim (a string,
    even one in the claim grammar) or keeps several: the candidates as
    written, the one kept first, each value as its reader holds it."""
    held = source_order_conflict("version", kept, dropped)
    assert held == UntypedConflict(tuple(_as_written(kept, dropped)))
    assert conflict_candidates([held]) == _as_written(kept, dropped)


def test_a_licence_kept_by_an_order_is_selected_as_the_declared_one() -> None:
    """A licence's slot is not the field's name: the one kept is
    ``selected`` in ``declared_license`` by the rule of that slot (step 8
    Q14, ruled 2026-12-21). One no source declares fills no such slot."""
    kept = _side("MIT", dataclasses.replace(_PY, field="license"))
    dropped = _side("Apache-2.0", dataclasses.replace(_CFG, field="license"))
    assert isinstance(source_order_conflict("name", kept, dropped), cm.ConflictRecord)
    record = source_order_conflict("license", kept, dropped)
    assert isinstance(record, cm.ConflictRecord)
    assert [(c.status, c.slot) for c in record.candidates] == [
        ("selected", "declared_license"),
        ("passed-over", None),
    ]
    assert record.rules == (("declared_license", "source-order"),)
    assert not cm.conflict_problems(record)
    for asserter in ("other-party", "sbom-author"):
        other = _side("MIT", dataclasses.replace(_PY, asserter=asserter))
        conflict = source_order_conflict("license", other, dropped)
        assert isinstance(conflict, UntypedConflict), asserter


def test_a_second_selection_with_the_same_winner_joins_the_record() -> None:
    """Three candidates: one record, the winner once, each loser
    ``passed-over`` in the order met; it breaks no rule and prints the
    three as ``conflict/1`` lists them."""
    sides = (_side("2.0", _PY), _side("1.0", _CFG), _side("3.0", _INSTALLED))
    record = _record(*sides)
    assert [c.status for c in record.candidates] == [
        "selected",
        "passed-over",
        "passed-over",
    ]
    assert record.rules == (("version", "source-order"),)
    assert not cm.conflict_problems(record)
    assert conflict_candidates([record]) == _as_written(*sides)
    # Recorded again, whole or in part: nothing is held twice.
    again = source_order_conflict("version", sides[0], sides[1])
    assert with_conflict((record,), again) == (record,)
    assert with_conflict((record,), record) == (record,)


#: A version holding a display control, and one holding its escape's text.
_CONTROL = "1" + chr(0x202E)
_SPELT = "1" + chr(92) + "u202e"


def _others() -> dict[str, FieldConflict]:
    """Conflicts that a record of ``setup.py``'s ``2.0`` over
    ``setup.cfg``'s ``1`` and U+202E must not take in."""
    loser = _side("3.0", _INSTALLED)
    winner_respelt = _record(_side("2.0.0", _PY), loser)
    return {
        "other-winner": winner_respelt,
        "other-rule": dataclasses.replace(
            _record(_side("2.0", _PY), loser), rules=(("version", "tie-break"),)
        ),
        "other-field": dataclasses.replace(
            _record(_side("2.0", _PY), loser), field="name"
        ),
        "untyped": UntypedConflict(tuple(_as_written(_side("2.0", _PY), loser))),
        # Written as the loser held is (a display control and its own six
        # characters of escape): the record of both would hold one
        # candidate twice to a reader.
        "repeated-as-written": _record(_side("2.0", _PY), _side(_SPELT, _CFG)),
    }


@pytest.mark.parametrize(
    "case",
    ["other-winner", "other-rule", "other-field", "untyped", "repeated-as-written"],
)
def test_any_other_conflict_is_held_apart(case: str) -> None:
    """No record is given a second winner, another rule or a candidate it
    cannot hold: the new conflict is held after the first, both whole."""
    record = _record(_side("2.0", _PY), _side(_CONTROL, _CFG))
    new = _others()[case]
    assert with_conflict((record,), new) == (record, new)


def test_a_record_does_not_join_an_untyped_conflict() -> None:
    untyped = UntypedConflict(tuple(_as_written(_side("2.0", _PY))))
    record = _record(_side("2.0", _PY), _side("1.0", _CFG))
    assert with_conflict((), record) == (record,)
    assert with_conflict((untyped,), record) == (untyped, record)
    # Only the last held is joined: the order written stays the order met.
    more = _record(_side("2.0", _PY), _side("3.0", _INSTALLED))
    assert with_conflict((record, untyped), more) == (record, untyped, more)


def test_conflict_candidates_lists_each_candidate_once_in_the_order_held() -> None:
    """Across the conflicts of one field, typed or not: a candidate two of
    them name is written once, where it was first met."""
    py, cfg, installed = _side("2.0", _PY), _side("1.0", _CFG), _side("3", _INSTALLED)
    held: tuple[FieldConflict, ...] = (
        UntypedConflict(tuple(_as_written(py, cfg))),
        _record(py, installed),
        _record(_side("2.0.0", _PY), cfg),
    )
    assert conflict_candidates(held) == _as_written(
        py, cfg, installed, _side("2.0.0", _PY)
    )
    assert not conflict_candidates(())


@pytest.mark.parametrize(
    ("asserter", "role"),
    [
        ("originator", "declared"),
        ("sbom-tool", "detected"),
        ("other-party", "externalReported"),
        ("ai-agent", "inferred"),
        ("sbom-author", "sbomAuthorSupplied"),
        (None, "declared"),
    ],
)
def test_candidate_role_follows_the_claims_role_mapping(
    asserter: cm.Asserter | None, role: str
) -> None:
    """The role the mapping gives the asserter; a claim with no asserter
    is the originator's statement."""
    assert candidate_role(asserter) == role


@pytest.mark.parametrize(
    ("entry", "slot_role", "role"),
    [
        (_entry(_MATCH), "declared", "detected"),
        (_entry(_PY), "detected", "declared"),
        (_entry(_PY, _MATCH), "detected", "detected"),
        (_entry(_PY, _MATCH), None, "declared"),
        ("Source: LICENSE | Method: licenseid_detection", "detected", "detected"),
        (None, None, "declared"),
    ],
    ids=["claim", "claim-over-slot", "several", "several-no-slot", "text", "none"],
)
def test_entry_role_is_its_one_claims_else_the_slots(
    entry: object, slot_role: str | None, role: str
) -> None:
    """The role of the one claim the entry keeps, over the slot's; an
    entry of no claim or several gives the slot's role, else ``declared``."""
    assert entry_role(entry, slot_role) == role


def test_a_detected_candidate_is_written_detected() -> None:
    """A conflict between the originator's statement and a value Pitloom
    detected writes each candidate's own role, typed or not."""
    sides = (_side("2.0", _PY), _side("9.9", _MATCH))
    record = source_order_conflict("version", *sides)
    assert isinstance(record, cm.ConflictRecord)
    written = conflict_candidates([record])
    assert [c["role"] for c in written] == ["declared", "detected"]
    untyped = source_order_conflict(
        "version", ConflictSide(2, _entry(_PY)), ConflictSide(9, _entry(_MATCH))
    )
    assert isinstance(untyped, UntypedConflict)
    assert [c["role"] for c in conflict_candidates([untyped])] == [
        "declared",
        "detected",
    ]


def test_candidate_role_without_an_originator_row_is_an_internal_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cm, "legacy_role", lambda _asserter: None)
    with pytest.raises(InternalError, match="no originator row"):
        candidate_role("originator")
