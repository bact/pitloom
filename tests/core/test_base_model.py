# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base-model record: identity, the fold of a later source, the one
card parse and the dataset role derived from a base model's kind.

See also: :mod:`tests.extract.ai_model.test_gguf_lineage` (GGUF),
:mod:`tests.extract.remote.test_huggingface_base_models` (the Hub),
:mod:`tests.assemble.test_ai_lineage` (SPDX).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest

from pitloom.core.base_model import (
    DATASET_ROLE_METHOD,
    BaseModelReference,
    base_model_key,
    card_base_models,
    distinct_base_models,
    finetune_role_provenance,
    fold_base_models,
    hub_model_page_id,
    same_base_model,
)
from pitloom.messages.files import Cap
from tests.warning_helpers import logged_warnings


def _ref(model_id: str, **kwargs: Any) -> BaseModelReference:
    return BaseModelReference(model_id, **kwargs)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://huggingface.co/org/name", "org/name"),
        ("http://HuggingFace.co/org/name/", "org/name"),
        ("https://huggingface.co/gpt2", "gpt2"),
        ("https://huggingface.co/datasets/org/name", None),  # a site area
        ("https://huggingface.co/org/name/tree/main", None),  # deeper
        ("https://huggingface.co/org/name?x=1", None),
        ("https://example.org/org/name", None),
        ("org/name", None),
        ("https://[::1", None),  # malformed: no Hub page, no error
    ],
)
def test_a_hub_model_page_names_its_id(url: str, expected: str | None) -> None:
    assert hub_model_page_id(url) == expected


def test_a_hub_id_in_any_letter_case_is_one_base_model() -> None:
    """The Hub redirects ``OpenAI-Community/GPT2`` to ``openai-community/gpt2``
    (measured 2026-11-28); its page names the same model."""
    keys = {
        base_model_key(text)
        for text in (
            "openai-community/gpt2",
            " OpenAI-Community/GPT2 ",
            "https://huggingface.co/openai-community/gpt2",
        )
    }
    assert keys == {"openai-community/gpt2"}
    # a name that is no Hub id keeps its case
    assert base_model_key("My Base") != base_model_key("my base")


@pytest.mark.parametrize(
    ("held", "other", "same"),
    [
        (None, None, True),
        ("1.0", None, True),  # one states none: another spelling
        (None, "1.0", True),
        ("1.0", "1.0", True),
        ("1.0", "2.0", False),  # two versions: two base models
    ],
)
def test_one_base_model_needs_one_key_and_no_two_versions(
    held: str | None, other: str | None, same: bool
) -> None:
    assert same_base_model(_ref("a/b", version=held), _ref("A/B", version=other)) is (
        same
    )
    assert not same_base_model(_ref("a/b"), _ref("a/c"))


def test_a_later_source_fills_only_what_the_held_one_leaves_unset() -> None:
    held = [_ref("a/b", relation="finetune", provenance={"model_id": "file"})]
    later = [
        _ref(
            "A/B",
            version="2",
            relation="merge",
            provenance={"model_id": "card", "version": "card v", "relation": "x"},
        ),
        _ref("c/d", provenance={"model_id": "card"}),
    ]
    fold = fold_base_models(held, later)
    assert fold.base_models is held
    assert [(r.model_id, r.version, r.relation) for r in held] == [
        ("a/b", "2", "finetune"),  # the file's kind kept, the card's version
        ("c/d", None, None),
    ]
    assert held[0].provenance == {"model_id": "file", "version": "card v"}
    assert fold.filled == [(held[0], "version")]
    assert [r.model_id for r in fold.added] == ["c/d"]
    assert fold.added[0] is not later[1]  # copied, the later list unchanged


@pytest.mark.parametrize(
    ("held", "later", "expected"),
    [
        (None, None, None),  # nothing stated anywhere
        (None, [], []),  # a later "none" is a statement
        ([], [_ref("a/b")], []),  # the first source's "none" ends it
        (None, [_ref("a/b")], ["a/b"]),
    ],
    ids=["none-none", "none-empty", "empty-some", "none-some"],
)
def test_the_fold_keeps_absent_and_stated_none_apart(
    held: list[BaseModelReference] | None,
    later: list[BaseModelReference] | None,
    expected: list[str] | None,
) -> None:
    result = fold_base_models(held, later).base_models
    assert (None if result is None else [r.model_id for r in result]) == expected


def test_one_source_names_each_base_model_once_up_to_the_cap(
    caplog: pytest.LogCaptureFixture,
) -> None:
    refs = [_ref("a/b"), _ref("A/B", relation="adapter"), _ref("c/d"), _ref("e/f")]
    kept = distinct_base_models(refs, "where", Cap(2, "item", "base-models"))
    assert [(r.model_id, r.relation) for r in kept] == [
        ("a/b", "adapter"),
        ("c/d", None),
    ]
    (line,) = logged_warnings(caplog)
    assert "where" in line and "base-models" in line


def _card_provenance(key: str) -> str:
    return f"Source: README.md | Field: {key}"


@pytest.mark.parametrize(
    ("card", "expected"),
    [
        ({}, None),
        ({"base_model": "  "}, None),
        ({"base_model": 3}, None),
        ({"base_model": [3, None]}, None),  # no text in it: states nothing
        ({"base_model": []}, []),  # states there is none
        ({"base_model": " a/b "}, [("a/b", None)]),
        (
            {"base_model": ["a/b", 3, "A/B", "c/d"], "base_model_relation": "merge"},
            [("a/b", "merge"), ("c/d", "merge")],
        ),
        ({"base_model": ["a/b"], "base_model_relation": "distilled"}, [("a/b", None)]),
    ],
    ids=[
        "absent",
        "blank",
        "number",
        "no-text",
        "empty",
        "string",
        "list-relation",
        "unknown-relation",
    ],
)
def test_the_card_parse(
    card: dict[str, Any], expected: list[tuple[str, str | None]] | None
) -> None:
    refs = card_base_models(card, _card_provenance, "README.md")
    got = None if refs is None else [(r.model_id, r.relation) for r in refs]
    assert got == expected


def test_a_card_reference_carries_the_provenance_of_each_key() -> None:
    refs = card_base_models(
        {"base_model": "a/b", "base_model_relation": "finetune"},
        _card_provenance,
        "README.md",
    )
    assert refs is not None
    (ref,) = refs
    assert ref.provenance == {
        "model_id": _card_provenance("base_model"),
        "relation": _card_provenance("base_model_relation"),
    }


@pytest.mark.parametrize(
    ("refs", "finetuned"),
    [
        (None, False),
        ([], False),
        ([_ref("a/b", relation="quantized")], False),
        ([_ref("a/b")], False),  # no kind stated: not a fine-tune
        ([_ref("a/b", relation="merge"), _ref("c/d", relation="finetune")], True),
    ],
    ids=["absent", "none", "quantized", "no-kind", "finetune"],
)
def test_a_fine_tune_makes_the_card_datasets_its_fine_tuning_data(
    refs: list[BaseModelReference] | None, finetuned: bool
) -> None:
    got = finetune_role_provenance(refs)
    assert (got is not None) is finetuned


@pytest.mark.parametrize(
    ("stated", "expected"),
    [
        (
            "Source: card | Field: k | Method: yaml_frontmatter",
            "Source: card | Field: k",
        ),
        ("Source: card", "Source: card"),
        (None, "Source: AiModelMetadata.base_models"),  # hand-built
    ],
)
def test_the_role_provenance_says_it_was_derived_from_the_relation(
    stated: str | None, expected: str
) -> None:
    """One ``Method``: the derivation, after where the kind was read."""
    provenance = {} if stated is None else {"relation": stated}
    ref = _ref("a/b", relation="finetune", provenance=provenance)
    assert finetune_role_provenance([ref]) == (
        f"{expected} | Method: {DATASET_ROLE_METHOD}"
    )
