# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.base_model_conflict: the typed record of what
became of the statements held, a row for each way sources meet, beside the
``conflict/1`` candidates.

See also: tests/core/test_base_model_conflict_links.py (each record against
the links of the SBOM), tests/core/test_base_model_caller.py,
tests/enrich/test_readme_base_conflict.py and
tests/enrich/provenance_kit/test_enricher_bases.py (what each source holds).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import mark_read
from pitloom.core.base_model_conflict import (
    EMPTY_LIST,
    EMPTY_LIST_TYPE,
    NONE_NOTE,
    OWN_BASE_NOTE,
)
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_statements import base_statement, entry_statement
from pitloom.core.base_models import CARD_UNAPPLIED_RELATION_NOTE
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich._readme_base_conflict import FILE_ONLY_NOTE
from tests._base_model_steps import (
    Step,
    Steps,
    claims_in,
    conflicts_of,
    met,
    read_model,
)

_ALL, _ONE, _GONE = cm.COEXISTING, cm.SELECTED, cm.PASSED_OVER
_FILE, _CARD, _CALLER = "m.gguf", "README.md", "tests/_base_model_steps.py"
_HUB, _KIT = "Hugging Face Hub API", "m.safetensors"
_URL_A = "https://huggingface.co/org/a"
_WORDS = "from our training log"
#: A candidate: its status, value, source and those that agree with it.
_Row = tuple[str, str, str, list[str]]

caller, card, tags, weights = Steps.caller, Steps.card, Steps.tags, Steps.weights


def _records(model: AiModelMetadata) -> list[tuple[str, str, list[_Row]] | None]:
    """The field, the rule and the candidates of each record of *model*."""
    found: list[tuple[str, str, list[_Row]] | None] = []
    for conflict in conflicts_of(model):
        record = conflict.record
        if record is None:
            found.append(None)
            continue
        assert not cm.conflict_problems(record)
        ((slot, rule),) = record.rules
        assert slot == record.field == conflict.field
        rows: list[_Row] = []
        for one in record.candidates:
            assert one.claim.source is not None and one.claim.value is not None
            agrees = [other.source for other in one.claim.agrees]
            rows.append((one.status, one.claim.value, one.claim.source.label, agrees))
        found.append((record.field, rule, rows))
    return found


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
    tmp_path: Path, bases: list[str], steps: list[Step], rule: str, rows: list[_Row]
) -> None:
    model = met(tmp_path, read_model(*bases), *steps)
    assert _records(model) == [("base_model", rule, rows)]


@pytest.mark.parametrize(
    ("steps", "rule", "rows"),
    [
        pytest.param(
            [tags("org/a", "finetune", "quantized", "finetune", "finetune")],
            "source-order",
            [(_ONE, "finetune", _HUB, [_HUB]), (_GONE, "quantized", _HUB, [])],
            id="first-tag",
        ),
        pytest.param(
            [
                tags("org/a", "finetune", "quantized"),
                card("base_model: org/a\nbase_model_relation: quantized"),
            ],
            "source-order",
            [(_ONE, "quantized", _CARD, [_HUB]), (_GONE, "finetune", _HUB, [])],
            id="card-states-the-second",
        ),
        pytest.param(
            [
                tags("org/a", "finetune", "quantized"),
                card("base_model: org/a\nbase_model_relation: distill"),
            ],
            "source-order",
            [
                (_ALL, "distill", _CARD, []),
                (_ALL, "finetune", _HUB, []),
                (_GONE, "quantized", _HUB, []),
            ],
            id="a-word-the-hub-lacks-stands-beside",
        ),
    ],
)
def test_the_record_of_the_relation(
    tmp_path: Path, steps: list[Step], rule: str, rows: list[_Row]
) -> None:
    model = met(tmp_path, read_model("org/a"), *steps)
    assert _records(model) == [("base_model_relation", rule, rows)]


def test_a_relation_of_a_base_no_more_linked_has_no_record(tmp_path: Path) -> None:
    """``conflict/1`` has its candidates still."""
    steps = [tags("org/a", "finetune", "quantized"), caller(["org/z"])]
    bases, relation = conflicts_of(met(tmp_path, read_model("org/a"), *steps))
    assert bases.record is not None and relation.record is None
    assert [c["value"] for c in relation.written] == ["finetune", "quantized"]


def test_two_spellings_of_one_base_have_one_record_of_its_relation(
    tmp_path: Path,
) -> None:
    model = read_model("org/a", _URL_A)
    found = conflicts_of(met(tmp_path, model, tags("org/a", "finetune", "quantized")))
    assert [one.record is None for one in found] == [False, True]
    assert found[0].written == found[1].written


@pytest.mark.parametrize("cards", [0, 2])
def test_a_relation_whose_claim_cannot_be_told_has_no_record(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, cards: int
) -> None:
    """A word no card claims, and one of two cards' claims, which do not
    say which word is whose."""
    steps = [
        tags("org/a", "finetune", "quantized"),
        card("base_model: org/a\nbase_model_relation: distill"),
    ]
    model = met(tmp_path, read_model("org/a"), *steps)
    tag, claim = claims_in(model, "base_model_relation")
    of_hub = replace(claim, source=cm.SourceRef(label="hub.md", kind=cm.KIND_CARD))
    model.provenance["base_model_relation"] = (
        claims_entry(tag, of_hub, claim) if cards else "by hand"
    )
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        assert _records(model) == [None]
    assert "a statement has no claim" in caplog.text
    # A card's relation that is on no link is no claim of this one.
    unapplied = replace(of_hub, note=CARD_UNAPPLIED_RELATION_NOTE)
    model.provenance["base_model_relation"] = claims_entry(tag, unapplied, claim)
    assert _records(model) != [None]


def test_a_relation_stands_by_the_first_tag_that_states_it(tmp_path: Path) -> None:
    steps = tags("org/a", "finetune", "quantized", "finetune")
    (found,) = conflicts_of(met(tmp_path, read_model("org/a"), steps))
    assert found.record is not None
    source = found.record.candidates[0].claim.source
    assert source is not None and source.location == "#/tags/3"


def test_a_note_says_why_a_statement_was_passed_over(tmp_path: Path) -> None:
    """After the note its claim has; the one that stands has that of the
    comparison, that the file alone names it."""
    steps = [caller(["org/b", "org/me"], _WORDS), card("base_model: []")]
    (found,) = conflicts_of(met(tmp_path, read_model("org/a"), *steps))
    assert found.record is not None
    assert [(c.claim.value, c.claim.note) for c in found.record.candidates] == [
        ("org/b", _WORDS),
        ("org/me", f"{_WORDS}, {OWN_BASE_NOTE}"),
        ("org/a", None),
        (EMPTY_LIST, NONE_NOTE),
    ]
    # The file alone names it, until a second card does too.
    model = read_model("org/a")
    for text, note in (("org/b", FILE_ONLY_NOTE), ("org/A", None)):
        (union,) = conflicts_of(met(tmp_path, model, card(f"base_model: {text}")))
        assert union.record is not None
        assert union.record.candidates[0].claim.value == "org/a"
        assert union.record.candidates[0].claim.note == note


def _read(*named: tuple[str, BaseDetail | None]) -> AiModelMetadata:
    """A model whose entries state *named*, each held, and ``gpt2``."""
    model = read_model(*(text for text, _ in named))
    model.base_model_details = {
        at: detail for at, (_, detail) in enumerate(named) if detail
    }
    claims = claims_in(model, "base_model")
    other = cm.SourceRef(label="other.md", kind=cm.KIND_CARD)
    model.base_model_conflicts = (
        *(base_statement(t, c, d) for (t, d), c in zip(named, claims, strict=True)),
        base_statement("gpt2", replace(claims[0], source=other)),
    )
    return model


def test_a_statement_is_of_the_base_models_the_fold_says() -> None:
    """Two releases are two, each of its own entry; a path that may be
    either of two agrees with both."""
    releases = _read(
        ("org/M", BaseDetail(False, version="2")),
        ("Org/m", BaseDetail(False, organization="Org")),
    )
    ((_, _, rows),) = [found for found in _records(releases) if found]
    assert rows[:2] == [(_ALL, "org/M", _FILE, []), (_ALL, "Org/m", _FILE, [])]
    path = _read(
        ("./m", None),
        ("M", BaseDetail(True, version="2")),
        ("./m", BaseDetail(False, organization="Org")),
    )
    ((_, _, rows),) = [found for found in _records(path) if found]
    assert [agrees for _, _, _, agrees in rows] == [[_FILE], [_FILE], []]


def test_two_releases_written_alike_are_one_candidate(tmp_path: Path) -> None:
    """A caller's claim has no place, so nothing in it tells them apart."""
    model = read_model("org/a")
    model.base_model_details = {
        0: BaseDetail(True, version="1"),
        1: BaseDetail(True, version="2"),
    }
    found = _records(met(tmp_path, model, caller(["M", "M"])))
    rows: list[_Row] = [(_ONE, "M", _CALLER, []), (_GONE, "org/a", _FILE, [])]
    assert found == [("base_model", "source-order", rows)]


def test_a_match_over_no_declared_statement_is_by_source_order(tmp_path: Path) -> None:
    """``basis-order`` tells a declared statement from a detected one."""
    model = read_model("org/a")
    (claim,) = claims_in(model, "base_model")
    of_hub = replace(claim, basis=cm.INFERRED, asserter=cm.OTHER_PARTY)
    model.provenance["base_model"] = claims_entry(of_hub)
    mark_read(model)
    found = _records(met(tmp_path, model, weights("gpt2")))
    assert [one[1] for one in found if one] == ["source-order"]


def test_a_base_model_named_as_the_empty_list_is_told_from_it() -> None:
    model = read_model(EMPTY_LIST)
    claims = claims_in(model, "base_model")
    model.base_model_conflicts = (
        base_statement(EMPTY_LIST, claims[0]),
        base_statement("", claims[0]),
    )
    (found,) = conflicts_of(model)
    assert found.record is not None
    assert [(c.claim.value, c.value_type) for c in found.record.candidates] == [
        (EMPTY_LIST, None),
        (EMPTY_LIST, EMPTY_LIST_TYPE),
    ]


@pytest.mark.parametrize("case", ["no-claim", "another-value", "no-entry"])
def test_statements_with_no_claim_of_their_own_have_no_record(case: str) -> None:
    """``conflict/1`` has them, each once."""
    model = read_model("org/a")
    claim = claims_in(model, "base_model")[0]
    held = entry_statement("org/b", None, "by hand")
    if case == "another-value":
        held = base_statement("org/b", replace(claim, value="org/z"))
    elif case == "no-entry":
        held = base_statement("org/b", claim)
        model.provenance["base_model"] = "by hand"
    model.base_model_conflicts = (base_statement("org/a", claim), held, held)
    (found,) = conflicts_of(model)
    assert found.record is None
    assert [c["value"] for c in found.written] == ["org/a", "org/b"]


def test_a_source_with_no_name_agrees_with_no_entry() -> None:
    """An ``agrees`` entry names its source; with one candidate left there
    is no record."""
    model = read_model("org/a")
    claim = claims_in(model, "base_model")[0]
    held = base_statement("org/A", replace(claim, source=None))
    model.base_model_conflicts = (base_statement("org/a", claim), held)
    assert _records(model) == [None]
