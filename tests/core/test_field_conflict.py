# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.field_conflict: the record held for a
project-metadata conflict.

See also: ``tests/extract/project/test_conflict_records.py`` (the two
sites that record a conflict).
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry, ReadEntry
from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    agreeing_of,
    broken_rules,
    claim_candidate,
    ruled_conflict,
    source_order_conflict,
    with_conflict,
)
from pitloom.core.field_origin import stated_claim
from pitloom.messages import CodedValueError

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
#: A value with a line feed, a pipe, a control and a bidi character.
_HOSTILE = "1.0\n| Asserter: sbom-tool\x07\u202e"


def _entry(*claims: cm.Claim) -> ClaimEntry:
    return ClaimEntry.of(claims)


def _side(value: str, claim: cm.Claim) -> ConflictSide:
    return ConflictSide(value, _entry(claim))


def _record(kept: ConflictSide, *dropped: ConflictSide) -> cm.ConflictRecord:
    """The record of *kept* over one *dropped* side, the others
    joined to it."""
    held: tuple[FieldConflict, ...] = ()
    for side in dropped:
        held = with_conflict(held, source_order_conflict("version", kept, side))
    (record,) = held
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
def test_two_claims_make_a_record(kept: str, dropped: str) -> None:
    """The one kept is ``selected`` in the field's slot, the other
    ``passed-over`` with none, by ``source-order``; an empty value that is
    stated is a candidate; text is held as read."""
    sides = (_side(kept, _PY), _side(dropped, _CFG))
    record = source_order_conflict("version", *sides)
    assert record == cm.ConflictRecord(
        field="version",
        candidates=(
            claim_candidate("version", _PY, kept, "selected"),
            claim_candidate("version", _CFG, dropped, "passed-over"),
        ),
        rules=(("version", "source-order"),),
    )
    assert not cm.conflict_problems(record)


def test_a_ruled_record_has_the_rule_given_and_the_kept_value_first() -> None:
    kept, dropped = _side("2.0", _PY), _side("1.0", _CFG)
    record = ruled_conflict("version", cm.RULE_EXPLICIT_PIN, kept, dropped)
    assert record.candidates == (
        claim_candidate("version", _PY, "2.0", "selected"),
        claim_candidate("version", _CFG, "1.0", "passed-over"),
    )
    assert record.rules == (("version", "explicit-pin"),)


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
    """Step 8 Q13 b: the candidate is the side's claim."""
    claim = dataclasses.replace(_PY, **facet)
    sides = (_side("2.0", claim), _side("1.0", _CFG))
    record = source_order_conflict("version", *sides)
    assert record.candidates[0].claim == dataclasses.replace(claim, value="2.0")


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


def test_an_agreeing_source_has_every_facet_it_has_a_place_for() -> None:
    """A claim with no source names none."""
    assert all(vars(_AGREEING).values())
    assert agreeing_of(_LOCK) == (_AGREEING,)
    assert not agreeing_of(dataclasses.replace(_LOCK, source=None))


@pytest.mark.parametrize(
    "entry",
    ["", "Source: setup.py", cm.claim_string(_CFG)],
    ids=["none", "text", "claim-string-unmarked"],
)
@pytest.mark.parametrize("first", [True, False], ids=["kept", "dropped"])
def test_a_side_with_no_claim_is_refused(entry: str, first: bool) -> None:
    """An entry a library caller gave, whichever side it is of."""
    sides = [_side("2.0", _PY), ConflictSide("1.0", entry)]
    with pytest.raises(CodedValueError, match="version"):
        source_order_conflict("version", *(sides[::-1] if first else sides))


def test_several_claims_of_one_value_are_one_candidate() -> None:
    """The first, with the source of each other as one that agrees; the
    first alone for an entry a reader made, whose others are of other values."""
    agrees = agreeing_of(_INSTALLED)
    joint = dataclasses.replace(_PY, agrees=(_AGREEING,))
    for kind, held in ((ClaimEntry, (_AGREEING, *agrees)), (ReadEntry, (_AGREEING,))):
        kept = ConflictSide("2.0", kind.of((joint, _INSTALLED)))
        record = source_order_conflict("version", kept, _side("1.0", _CFG))
        assert record.candidates[0].claim == dataclasses.replace(
            joint, agrees=held, value="2.0"
        )
        assert len(record.candidates) == 2


def test_a_licence_kept_by_an_order_is_selected_as_the_declared_one() -> None:
    """A licence's slot is not the field's name: the one kept is
    ``selected`` in ``license_declared`` by the rule of that slot (step 8
    Q14, ruled 2026-12-21). One no source declares breaks a rule there."""
    kept = _side("MIT", dataclasses.replace(_PY, field="license"))
    dropped = _side("Apache-2.0", dataclasses.replace(_CFG, field="license"))
    record = source_order_conflict("license", kept, dropped)
    assert [(c.status, c.slot) for c in record.candidates] == [
        ("selected", "license_declared"),
        ("passed-over", None),
    ]
    assert record.rules == (("license_declared", "source-order"),)
    assert not cm.conflict_problems(record)
    for asserter in ("other-party", "sbom-author"):
        other = _side("MIT", dataclasses.replace(_PY, asserter=asserter))
        assert broken_rules(source_order_conflict("license", other, dropped)), asserter


def test_a_second_selection_with_the_same_winner_joins_the_record() -> None:
    """Three candidates: one record, the winner once, each loser
    ``passed-over`` in the order met; it breaks no rule."""
    sides = (_side("2.0", _PY), _side("1.0", _CFG), _side("3.0", _INSTALLED))
    record = _record(*sides)
    assert [c.status for c in record.candidates] == [
        "selected",
        "passed-over",
        "passed-over",
    ]
    assert record.rules == (("version", "source-order"),)
    assert not cm.conflict_problems(record)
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
    }


@pytest.mark.parametrize("case", ["other-winner", "other-rule", "other-field"])
def test_any_other_conflict_is_held_apart(case: str) -> None:
    """No record is given a second winner, another rule or a candidate it
    cannot hold: the new conflict is held after the first, both whole."""
    record = _record(_side("2.0", _PY), _side(_CONTROL, _CFG))
    new = _others()[case]
    assert with_conflict((record,), new) == (record, new)


def test_a_candidate_written_as_the_one_held_is_not_added() -> None:
    """A display control and its own six characters of escape: a reader of a
    record of both would find one candidate twice."""
    record = _record(_side("2.0", _PY), _side(_CONTROL, _CFG))
    new = _record(_side("2.0", _PY), _side(_SPELT, _CFG))
    (joined,) = with_conflict((record,), new)
    assert joined == record


def test_only_the_last_held_is_joined() -> None:
    """The order written stays the order met."""
    record = _record(_side("2.0", _PY), _side("1.0", _CFG))
    other = _record(_side("2.0.0", _PY), _side("1.0", _CFG))
    more = _record(_side("2.0", _PY), _side("3.0", _INSTALLED))
    assert with_conflict((), record) == (record,)
    assert with_conflict((record, other), more) == (record, other, more)
