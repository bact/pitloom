# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of the ``base_model_relation`` entry once a library caller
states a relation (:mod:`pitloom.core.base_model_caller_relations`): the
entry credits no source with a word it does not state, and the caller's
own claim is the caller's statement.

See also: tests/core/test_base_model_conflict_relation.py (the record).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import mark_read, with_caller_bases
from pitloom.core.base_models import base_relations, model_bases
from pitloom.core.claim.entry import entry_claims
from pitloom.core.legacy_entry import claims_entry
from pitloom.extract.remote.huggingface import read_huggingface
from tests._base_model_steps import Step, Steps, claims_in, met, read_model, records_of
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

_FT = "base_model_relation"
_OWN = "acme/model"


def _hub(bases: list[str] | None, *tags: str, **card: Any) -> AiModelMetadata:
    named = {} if bases is None else {"base_model": bases}
    info = {"id": _OWN, "author": "acme", "tags": [f"base_model:{t}" for t in tags]}
    with _patch_hf_calls(card_data={**named, **card}, hub_info=info):
        return read_huggingface(_OWN)


def _entry(model: AiModelMetadata) -> list[tuple[str | None, object]]:
    """The kind and the location of the source of each claim."""
    if _FT not in model.provenance:
        return []
    found = claims_in(model, _FT)
    return [(one.kind, one.source and one.source.location) for one in found]


def _words(model: AiModelMetadata) -> list[tuple[str, ...]]:
    bases = model_bases(model, "")
    return [one.relations for one in base_relations(model, bases).per_base]


_CALLER = (cm.KIND_CALLER, None)


@pytest.mark.parametrize(
    ("tags", "entry", "drawn"),
    [
        # The caller's word of o/b, whose tag the entry credited.
        (
            {"o/b": "merge", "o/c": "adapter"},
            [("registry", "#/tags/1"), _CALLER],
            [("merge",), ("adapter",)],
        ),
        # The caller's word of o/c: the first tag's claim is of o/b still.
        (
            {"o/b": "finetune", "o/c": "merge"},
            [("registry", "#/tags/0"), _CALLER],
            [("finetune",), ("merge",)],
        ),
        ({"o/b": "merge", "o/c": "merge"}, [_CALLER], [("merge",), ("merge",)]),
        # As read, in another spelling of the id and the word.
        (
            {"O/B": "FineTune", "o/c": "adapter"},
            [("registry", "#/tags/0")],
            [("finetune",), ("adapter",)],
        ),
        (None, [_CALLER], [("finetune",), ("finetune",)]),
    ],
    ids=["first", "second", "both", "as-read", "none"],
)
def test_the_entry_credits_no_tag_whose_word_a_caller_changed(
    tags: dict[str, str] | None,
    entry: list[tuple[str, str | None]],
    drawn: list[tuple[str, ...]],
) -> None:
    model = _hub(["o/b", "o/c"], "finetune:o/b", "adapter:o/c")
    assert _entry(model) == [("registry", "#/tags/0")]
    model.base_model_relations = tags
    model = with_caller_bases(model)
    assert _words(model) == drawn
    kinds = [(kind, at if kind == "registry" else None) for kind, at in _entry(model)]
    assert kinds == entry


def test_the_entry_credits_the_tag_of_a_base_model_that_is_left() -> None:
    model = _hub(["o/b", "o/c"], "finetune:o/b", "adapter:o/c")
    model.base_models = ["o/c"]
    assert _entry(with_caller_bases(model)) == [("registry", "#/tags/1")]


def test_a_tag_of_a_base_model_no_card_states_is_held() -> None:
    """The Hub's card names none; a caller names the one the tag does, and
    another relation: the tag's word is in the record."""
    model = _hub(None, "finetune:o/b")
    model.base_models = ["o/b"]
    model.base_model_relations = {"o/b": "merge"}
    model = with_caller_bases(model)
    ((field, rule, rows),) = records_of(model)
    assert (field, rule) == (_FT, "source-order")
    assert [row[:2] for row in rows] == [
        ("selected", "merge"),
        ("passed-over", "finetune"),
    ]
    assert [kind for kind, _ in _entry(model)] == ["caller"]


def _claim(label: str, value: str | None = None) -> cm.Claim:
    source = cm.SourceRef(label=label, kind=cm.KIND_CARD, location="#/x")
    return cm.Claim(
        field=_FT,
        source=source,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        value=value,
    )


@pytest.mark.parametrize("read", [True, False])
def test_the_caller_s_own_claim_is_its_statement(tmp_path: Path, read: bool) -> None:
    """Whoever it says asserts it: no second one is made; the card's after
    it. One whose ``Value`` is another word states another relation."""
    held = AiModelMetadata(name="org/me", base_models=["org/a"])
    model = read_model("org/a") if read else held
    for value, count in ((None, 1), ("merge", 1), ("adapter", 2)):
        stated = replace(model, provenance=dict(model.provenance))
        stated.base_model_relations_at = {0: ("merge",)}
        stated.provenance[_FT] = claims_entry(_claim("mine.md", value))
        found = met(tmp_path, stated, Steps.card("base_model: org/a"))
        assert len(claims_in(found, _FT)) == count
        assert with_caller_bases(found) is found


def test_a_relation_stated_before_a_base_model_is_is_the_caller_s(
    tmp_path: Path,
) -> None:
    """The card then names one: its claim is of its own word."""
    model = AiModelMetadata(name="org/me")
    model.base_model_relations_at = {0: ("merge",)}
    card = Steps.card("base_model: org/a\nbase_model_relation: quantized")
    ((_, _, rows),) = records_of(met(tmp_path, model, card))
    assert [(row[1], row[2]) for row in rows] == [
        ("merge", "tests/_base_model_steps.py"),
        ("quantized", "README.md"),
    ]


@pytest.mark.parametrize("entered", [False, True])
def test_a_tag_that_is_not_held_is_known_by_its_claim(entered: bool) -> None:
    """Of a model with neither, the word is a library caller's."""
    model = read_model("org/a")
    model.base_model_relations = {"org/a": "merge"}
    if entered:
        source = cm.SourceRef(label="Hugging Face Hub API", kind=cm.KIND_REGISTRY)
        claim = replace(_claim("x"), source=source, asserter=cm.OTHER_PARTY)
        model.provenance[_FT] = claims_entry(claim)
    kinds = [kind for kind, _ in _entry(with_caller_bases(model))]
    assert kinds == (["registry"] if entered else ["caller"])


def test_the_caller_s_own_claim_of_a_tag_s_new_word_is_kept() -> None:
    model = _hub(["o/b"], "finetune:o/b")
    model.base_model_relation = None
    model.base_model_relations = {"o/b": "merge"}
    model.provenance[_FT] = claims_entry(_claim("mine.md"))
    (found,) = claims_in(with_caller_bases(model), _FT)
    assert found.source is not None and found.source.label == "mine.md"


_AHEAD = Steps.related({0: ("merge",), 1: ("finetune",)})


@pytest.mark.parametrize(
    ("bases", "steps", "drawn"),
    [
        # Of the base model a card adds there, as before one was settled.
        (["org/a"], [_AHEAD, Steps.card("base_model: org/b")], ["merge", "finetune"]),
        # The caller's own of each index, with no base model at one of them.
        (["org/a"], [_AHEAD], ["merge"]),
        (["org/a"], [_AHEAD, Steps.card("base_model: org/a")], ["merge"]),
        (
            ["org/a"],
            [_AHEAD, Steps.caller(None), Steps.card("base_model: org/c")],
            ["merge"],
        ),
        (
            None,
            [
                Steps.related({0: ("merge",)}),
                Steps.card("base_model: []"),
                Steps.card("base_model: org/a"),
            ],
            ["merge"],
        ),
        # The file's "converted" is looked for once the caller has another.
        (
            None,
            [
                Steps.related({0: ("converted",)}),
                Steps.card("base_model: []"),
                Steps.caller(["org/a"]),
                Steps.related({0: ("merge",)}),
            ],
            ["merge"],
        ),
    ],
    ids=["ahead", "alone", "none-added", "unset", "of-none", "converted"],
)
def test_a_relation_at_an_index_with_no_base_model(
    tmp_path: Path,
    bases: list[str] | None,
    steps: list[Step],
    drawn: list[str],
) -> None:
    """A library caller's is no relation of a base model that was read."""
    model = AiModelMetadata(name="org/me") if bases is None else read_model(*bases)
    source = cm.SourceRef(label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT)
    model.provenance[_FT] = claims_entry(replace(_claim("x"), source=source))
    mark_read(model)
    found = with_caller_bases(met(tmp_path, model, *steps))
    assert _words(found) == [(word,) for word in drawn]


def test_a_relation_of_a_placeholder_that_was_read_is_of_no_other(
    tmp_path: Path,
) -> None:
    model = read_model("N/A", "org/a")
    model.base_model_relations_at = {0: ("merge",)}
    model.provenance["base_model_relation"] = "from our log"
    found = met(tmp_path, model, Steps.caller(["N/A", "org/a"], "ours"))
    assert _words(with_caller_bases(found)) == [()]


def test_a_claim_written_by_hand_stays_beside_one_that_is_put_right() -> None:
    """It breaks a rule (no ``Kind``): neither a claim added after it nor
    one left out is an error of Pitloom's."""
    mine = cm.ClaimText("Source: my notes | Value: adapter")
    model = read_model("org/a")
    model.base_model_relations_at = {0: ("merge",)}
    model.provenance[_FT] = mine
    assert _entry(with_caller_bases(model)) == [(None, None), _CALLER]
    model = _hub(["o/b"], "finetune:o/b")
    held = [*(entry_claims(mine) or ()), *claims_in(model, _FT)]
    model.provenance[_FT] = claims_entry(held=held)
    model.base_models = ["o/c"]
    model.base_model_relations_at = {0: ("adapter",)}
    assert _entry(with_caller_bases(model)) == [(None, None)]


def test_a_relation_ahead_of_a_caller_s_own_list_is_dropped(tmp_path: Path) -> None:
    steps = Steps.caller(["org/b"]), _AHEAD, Steps.card("base_model: org/c")
    assert _words(met(tmp_path, read_model("org/a"), *steps)) == [("merge",), ()]


def test_a_tag_of_another_base_model_states_no_relation_of_a_caller_s() -> None:
    """The entry has a registry's claim, of the tag of ``o/z`` alone."""
    model = _hub(["o/b"], "finetune:o/z")
    source = cm.SourceRef(label="Hugging Face Hub API", kind=cm.KIND_REGISTRY)
    claim = replace(_claim("x"), source=source, asserter=cm.OTHER_PARTY)
    model.provenance[_FT] = claims_entry(claim)
    model.base_model_relations = {"o/b": "merge"}
    model = with_caller_bases(model)
    assert _words(model) == [("merge",)]
    assert [kind for kind, _ in _entry(model)] == ["caller"]
