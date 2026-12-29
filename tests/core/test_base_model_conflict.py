# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.base_model_conflict: the typed record of what
became of the statements held, a row for each way sources meet.

See also: tests/core/test_base_model_conflict_links.py (each record against
the links of the SBOM), tests/core/test_base_model_caller.py,
tests/enrich/test_readme_base_conflict.py and
tests/enrich/provenance_kit/test_enricher_bases.py (what each source holds).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import mark_read
from pitloom.core.base_model_conflict import (
    EMPTY_LIST,
    EMPTY_LIST_TYPE,
    LEFT_OUT_NOTE,
    NONE_NOTE,
    OWN_BASE_NOTE,
)
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_statements import BaseStatement
from pitloom.core.base_models import CARD_BASE_MODELS_CAP
from pitloom.core.field_conflict import agreeing_of
from pitloom.core.invalid_claim import given_claims
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich._readme_base_conflict import FILE_ONLY_NOTE
from tests._base_model_steps import (
    Row,
    Step,
    Steps,
    claims_in,
    conflicts_of,
    met,
    read_model,
    records_of,
)
from tests._claim_entries import words_entry

_ALL, _ONE, _GONE = cm.COEXISTING, cm.SELECTED, cm.PASSED_OVER
_FILE, _CARD, _CALLER = "m.gguf", "README.md", "tests/_base_model_steps.py"
_HUB, _KIT = "Hugging Face Hub API", "m.safetensors"
_URL_A = "https://huggingface.co/org/a"
_WORDS = "from our training log"

caller, card, weights = Steps.caller, Steps.card, Steps.weights


@pytest.mark.parametrize(
    ("bases", "steps", "rule", "rows"),
    [
        # -- a card against the model file
        pytest.param(
            ["org/a"],
            [card("base_model: org/b")],
            "no-rule",
            [(_ALL, "org/a", _FILE, []), (_ALL, "org/b", _CARD, [])],
            id="file-and-card",
        ),
        pytest.param(
            ["org/a"],
            [card("base_model: [org/A, org/b]")],
            "no-rule",
            [(_ALL, "org/a", _FILE, [_CARD]), (_ALL, "org/b", _CARD, [])],
            id="another-spelling-agrees",
        ),
        pytest.param(
            [],
            [card("base_model: [org/a, org/b]")],
            "strength",
            [
                (_ALL, "org/a", _CARD, []),
                (_ALL, "org/b", _CARD, []),
                (_GONE, EMPTY_LIST, _FILE, []),
            ],
            id="file-states-none",
        ),
        pytest.param(
            ["org/a"],
            [card("base_model: []")],
            "strength",
            [(_ONE, "org/a", _FILE, []), (_GONE, EMPTY_LIST, _CARD, [])],
            id="card-states-none",
        ),
        pytest.param(
            ["org/a"],
            [card("base_model: org/me")],
            "source-order",
            [(_ONE, "org/a", _FILE, []), (_GONE, "org/me", _CARD, [])],
            id="card-names-itself",
        ),
        pytest.param(
            ["org/a", "N/A"],
            [card("base_model: [org/a, org/b]")],
            "strength",
            [
                (_ALL, "org/a", _FILE, [_CARD]),
                (_ALL, "org/b", _CARD, []),
                (_GONE, "N/A", _FILE, []),
            ],
            id="file-states-a-placeholder",
        ),
        # -- a caller against its source
        pytest.param(
            ["org/a"],
            [caller([_URL_A, "org/b"])],
            "no-rule",
            [(_ALL, _URL_A, _CALLER, [_FILE]), (_ALL, "org/b", _CALLER, [])],
            id="caller-respells-and-adds",
        ),
        pytest.param(
            ["org/a"],
            [caller(["org/a", "org/b"], _WORDS)],
            "no-rule",
            [(_ALL, "org/a", _CALLER, [_FILE]), (_ALL, "org/b", _CALLER, [])],
            id="caller-with-its-own-entry",
        ),
        pytest.param(
            ["org/a"],
            [caller(["org/a", "org/b"])],
            "no-rule",
            [(_ALL, "org/a", _FILE, []), (_ALL, "org/b", _CALLER, [])],
            id="caller-adds",
        ),
        pytest.param(
            ["org/a"],
            [caller(["org/y", "org/z"])],
            "source-order",
            [
                (_ALL, "org/y", _CALLER, []),
                (_ALL, "org/z", _CALLER, []),
                (_GONE, "org/a", _FILE, []),
            ],
            id="caller-replaces",
        ),
        pytest.param(
            ["org/a"],
            [caller([])],
            "source-order",
            [(_ONE, EMPTY_LIST, _CALLER, []), (_GONE, "org/a", _FILE, [])],
            id="caller-empties",
        ),
        pytest.param(
            [],
            [caller(["org/a"])],
            "strength",
            [(_ONE, "org/a", _CALLER, []), (_GONE, EMPTY_LIST, _FILE, [])],
            id="caller-over-a-source-that-states-none",
        ),
        pytest.param(
            ["org/a"],
            [caller(["org/me"])],
            "no-rule",
            [(_GONE, "org/me", _CALLER, []), (_GONE, "org/a", _FILE, [])],
            id="caller-names-itself-none-stands",
        ),
        # A control character and its escape are written alike.
        pytest.param(
            ["org/a"],
            [caller(["o/\u202e", "o/\\u202e"])],
            "source-order",
            [(_ONE, "o/\u202e", _CALLER, [_CALLER]), (_GONE, "org/a", _FILE, [])],
            id="two-written-alike-are-one",
        ),
        # -- a caller, then or after a card
        pytest.param(
            ["org/a"],
            [caller(["org/c"]), card("base_model: org/a")],
            "no-rule",
            [(_ALL, "org/c", _CALLER, []), (_ALL, "org/a", _CARD, [_FILE])],
            id="card-restores-what-the-caller-dropped",
        ),
        pytest.param(
            ["org/a"],
            [caller([]), card("base_model: org/b")],
            "source-order",
            [
                (_ONE, "org/b", _CARD, []),
                (_GONE, EMPTY_LIST, _CALLER, []),
                (_GONE, "org/a", _FILE, []),
            ],
            id="card-after-the-caller-s-none",
        ),
        pytest.param(
            [],
            [card("base_model: org/a"), caller([])],
            "source-order",
            [(_ONE, EMPTY_LIST, _CALLER, [_FILE]), (_GONE, "org/a", _CARD, [])],
            id="caller-and-file-state-none",
        ),
        pytest.param(
            ["org/a"],
            [card("base_model: org/b"), caller(["org/z"])],
            "source-order",
            [
                (_ONE, "org/z", _CALLER, []),
                (_GONE, "org/a", _FILE, []),
                (_GONE, "org/b", _CARD, []),
            ],
            id="caller-replaces-both",
        ),
        pytest.param(
            ["org/a"],
            [card("base_model: org/b"), caller(None)],
            "no-rule",
            [(_GONE, "org/a", _FILE, []), (_GONE, "org/b", _CARD, [])],
            id="caller-unsets-none-stands",
        ),
        # -- the weights
        pytest.param(
            ["org/a"],
            [weights("gpt2")],
            "basis-order",
            [(_ONE, "org/a", _FILE, []), (_GONE, "gpt2", _KIT, [])],
            id="weights",
        ),
        pytest.param(
            ["org/a"],
            [weights("gpt2"), caller(["org/z"])],
            "basis-order",
            [
                (_ONE, "org/z", _CALLER, []),
                (_GONE, "org/a", _FILE, []),
                (_GONE, "gpt2", _KIT, []),
            ],
            id="weights-then-caller",
        ),
        pytest.param(
            ["org/a"],
            [weights("gpt2"), caller([])],
            "basis-order",
            [
                (_ONE, EMPTY_LIST, _CALLER, []),
                (_GONE, "org/a", _FILE, []),
                (_GONE, "gpt2", _KIT, []),
            ],
            id="weights-then-caller-s-none",
        ),
        pytest.param(
            ["org/a"],
            [weights("org/b"), caller(["org/b", "org/z"])],
            "source-order",
            [
                (_ALL, "org/b", _CALLER, [_KIT]),
                (_ALL, "org/z", _CALLER, []),
                (_GONE, "org/a", _FILE, []),
            ],
            id="weights-of-the-caller-s-base",
        ),
    ],
)
def test_the_record_of_the_base_models(
    tmp_path: Path, bases: list[str], steps: list[Step], rule: str, rows: list[Row]
) -> None:
    model = met(tmp_path, read_model(*bases), *steps)
    assert records_of(model) == [("base_model", rule, rows)]


def test_a_note_says_why_a_statement_was_passed_over(tmp_path: Path) -> None:
    """After the note its claim has; the one that stands has that of the
    comparison, that the file alone names it."""
    steps = [caller(["org/b", "org/me"], _WORDS), card("base_model: []")]
    (found,) = conflicts_of(met(tmp_path, read_model("org/a"), *steps))
    assert [(c.claim.value, c.claim.note) for c in found.candidates] == [
        ("org/b", _WORDS),
        ("org/me", f"{_WORDS}, {OWN_BASE_NOTE}"),
        ("org/a", None),
        (EMPTY_LIST, f"{NONE_NOTE}, passed over by strength"),
    ]
    # The file alone names it, until a second card does too.
    model = read_model("org/a")
    for text, note in (("org/b", FILE_ONLY_NOTE), ("org/A", None)):
        (union,) = conflicts_of(met(tmp_path, model, card(f"base_model: {text}")))
        assert union.candidates[0].claim.value == "org/a"
        assert union.candidates[0].claim.note == note


def _read(*named: tuple[str, BaseDetail | None]) -> AiModelMetadata:
    """A model whose entries state *named*, each held, and ``gpt2``."""
    model = read_model(*(text for text, _ in named))
    model.base_model_details = {
        at: detail for at, (_, detail) in enumerate(named) if detail
    }
    claims = claims_in(model, "base_model")
    other = cm.SourceRef(label="other.md", kind=cm.KIND_CARD)
    model.base_model_conflicts = (
        *(BaseStatement(t, c, d) for (t, d), c in zip(named, claims, strict=True)),
        BaseStatement("gpt2", replace(claims[0], source=other)),
    )
    return model


def test_a_statement_is_of_the_base_models_the_fold_says() -> None:
    """Two releases are two, each of its own entry; a path that may be
    either of two agrees with both."""
    releases = _read(
        ("org/M", BaseDetail(False, version="2")),
        ("Org/m", BaseDetail(False, organization="Org")),
    )
    ((_, _, rows),) = records_of(releases)
    assert rows[:2] == [(_ALL, "org/M", _FILE, []), (_ALL, "Org/m", _FILE, [])]
    path = _read(
        ("./m", None),
        ("M", BaseDetail(True, version="2")),
        ("./m", BaseDetail(False, organization="Org")),
    )
    ((_, _, rows),) = records_of(path)
    assert [agrees for _, _, _, agrees in rows] == [[_FILE], [_FILE], []]


def test_two_releases_written_alike_are_one_candidate(tmp_path: Path) -> None:
    """A caller's claim has no place, so nothing in it tells them apart."""
    model = read_model("org/a")
    model.base_model_details = {
        0: BaseDetail(True, version="1"),
        1: BaseDetail(True, version="2"),
    }
    found = records_of(met(tmp_path, model, caller(["M", "M"])))
    rows: list[Row] = [(_ONE, "M", _CALLER, []), (_GONE, "org/a", _FILE, [])]
    assert found == [("base_model", "source-order", rows)]


@pytest.mark.parametrize("release", ["1", "2"])
def test_those_that_agree_with_either_of_two_written_alike_are_listed(
    tmp_path: Path, release: str
) -> None:
    """The model file's ``M`` is one *release* of the caller's two, which
    are one candidate."""
    model = read_model("M", "org/a")
    model.base_model_details = {0: BaseDetail(True, version=release)}
    mark_read(model)
    model.base_models = ["M", "M"]
    model.base_model_details = {
        at: BaseDetail(True, version=str(at + 1)) for at in (0, 1)
    }
    (own,) = given_claims(words_entry("base_model", _WORDS, _CALLER), "base_model")
    model.provenance["base_model"] = claims_entry(held=(own, own))
    found = records_of(met(tmp_path, model))
    rows: list[Row] = [(_ONE, "M", _CALLER, [_FILE]), (_GONE, "org/a", _FILE, [])]
    assert found == [("base_model", "source-order", rows)]


def test_those_a_claim_lists_already_stay_listed(tmp_path: Path) -> None:
    """Of the claim that stands, and of one that agrees with it."""
    model = read_model("org/a")
    (claim,) = claims_in(model, "base_model")
    kit = agreeing_of(
        replace(claim, source=cm.SourceRef(label="k", kind=cm.KIND_REGISTRY))
    )
    other = agreeing_of(
        replace(claim, source=cm.SourceRef(label="o", kind=cm.KIND_REGISTRY))
    )
    model.provenance["base_model"] = claims_entry(replace(claim, agrees=kit))
    held = replace(
        claim, agrees=other, source=cm.SourceRef(label="c.md", kind=cm.KIND_CARD)
    )
    model.base_model_conflicts = (BaseStatement("org/A", held),)
    ((_, _, rows),) = records_of(met(tmp_path, model, card("base_model: org/b")))
    assert rows[0] == (_ALL, "org/a", _FILE, ["k", "c.md", "o"])


def test_a_statement_cut_at_the_cap_is_the_one_of_the_entry(tmp_path: Path) -> None:
    """The entry's last claim says that the card's list was cut there, and
    the statement held does not: one source, which agrees with no other."""
    texts = [f"org/b{at}" for at in range(CARD_BASE_MODELS_CAP.limit + 1)]
    model = met(tmp_path, read_model("org/a"), card(f"base_model: {texts}"))
    assert claims_in(model, "base_model")[-1].change is not None
    ((_, _, rows),) = records_of(model)
    assert len(rows) == CARD_BASE_MODELS_CAP.limit + 1
    assert not [row for row in rows if row[3]]


@pytest.mark.parametrize(
    ("bases", "note", "kept"),
    [
        (["org/b"], LEFT_OUT_NOTE, [(_ONE, "org/b", _FILE, [_CALLER])]),
        (
            ["org/c", "org/b"],
            LEFT_OUT_NOTE,
            [(_ALL, one, _FILE, [_CALLER]) for one in ("org/c", "org/b")],
        ),
        (
            ["org/c", "org/B"],
            None,
            [(_ALL, "org/c", _FILE, []), (_ALL, "org/B", _CALLER, [_FILE])],
        ),
        (
            ["org/c", "org/z"],
            None,
            [(_ALL, "org/c", _FILE, []), (_ALL, "org/z", _CALLER, [])],
        ),
    ],
    ids=["one-left", "two-left", "respelt", "with-another"],
)
def test_what_a_caller_s_list_leaves_out_says_so(
    tmp_path: Path, bases: list[str], note: str | None, kept: list[Row]
) -> None:
    """Each base model it keeps has the source's claim, the caller among
    those that agree; with one of the caller's own, that claim says it."""
    model = met(tmp_path, read_model("org/a", "org/b", "org/c"), caller(bases))
    ((_, found, rows),) = records_of(model)
    assert found == "source-order"
    assert [row for row in rows if row[0] != _GONE] == kept
    (record,) = conflicts_of(model)
    notes = {c.claim.note for c in record.candidates if c.status == _GONE}
    assert notes == {note}
    assert not [one for one in claims_in(model, "base_model") if one.agrees]


#: A library caller's own entry, of what it read.
_NOTES = cm.ClaimText(
    "Source: notes.md | Kind: card | Asserter: originator | Basis: declared"
)


@pytest.mark.parametrize(
    ("bases", "steps", "noted"),
    [
        (["org/a", "org/b"], [weights("gpt2"), caller(["org/b"])], ["org/a"]),
        (["org/a", "org/b"], [caller(["org/b"]), card("base_model: []")], ["org/a"]),
        (
            ["org/a", "org/b"],
            [caller(["org/b"]), card("base_model: org/me")],
            ["org/a"],
        ),
        (["org/a", "org/b", "N/A"], [caller(["org/b"])], ["org/a"]),
        (
            ["org/a", "org/b"],
            [caller(["org/b"]), weights("gpt2"), caller(["org/b", "org/z"])],
            [],
        ),
        (["org/a"], [caller(["org/z"], _NOTES)], []),
    ],
    ids=["match", "none", "itself", "placeholder", "added-later", "own-words"],
)
def test_only_what_the_caller_left_out_says_so(
    tmp_path: Path, bases: list[str], steps: list[Step], noted: list[str]
) -> None:
    """Each other one was passed over by another rule."""
    model = met(tmp_path, read_model(*bases), *steps)
    (record,) = conflicts_of(model)
    gone = [c.claim for c in record.candidates if c.status == _GONE]
    assert len(gone) >= 1
    assert [c.value for c in gone if LEFT_OUT_NOTE in (c.note or "")] == noted


@pytest.mark.parametrize("dropped", [False, True])
def test_a_note_of_the_first_comparison_stays(tmp_path: Path, dropped: bool) -> None:
    """A statement held again with another ``Note`` keeps the first, whether
    it stands or was *dropped*."""
    model = read_model("org/a")
    (claim,) = claims_in(model, "base_model")
    met(tmp_path, model, card("base_model: org/b"))
    if dropped:
        model = met(tmp_path, model, caller(["org/b"]))
    model.base_model_conflicts += (BaseStatement("org/a", claim),)
    (found,) = conflicts_of(model)
    of_file = [c.claim for c in found.candidates if c.claim.value == "org/a"]
    left = f", {LEFT_OUT_NOTE}" if dropped else ""
    assert [one.note for one in of_file] == [f"{FILE_ONLY_NOTE}{left}"]


def test_a_match_over_no_declared_statement_is_by_source_order(tmp_path: Path) -> None:
    """``basis-order`` tells a declared statement from a detected one."""
    model = read_model("org/a")
    (claim,) = claims_in(model, "base_model")
    of_hub = replace(claim, basis=cm.INFERRED, asserter=cm.OTHER_PARTY)
    model.provenance["base_model"] = claims_entry(of_hub)
    mark_read(model)
    found = records_of(met(tmp_path, model, weights("gpt2")))
    assert [one[1] for one in found] == ["source-order"]


def test_a_base_model_named_as_the_empty_list_is_told_from_it() -> None:
    model = read_model(EMPTY_LIST)
    claims = claims_in(model, "base_model")
    model.base_model_conflicts = (
        BaseStatement(EMPTY_LIST, claims[0]),
        BaseStatement("", claims[0]),
    )
    (found,) = conflicts_of(model)
    assert [(c.claim.value, c.value_type) for c in found.candidates] == [
        (EMPTY_LIST, None),
        (EMPTY_LIST, EMPTY_LIST_TYPE),
    ]
