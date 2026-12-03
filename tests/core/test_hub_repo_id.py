# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.hub_repo_id`: what names one Hub repository,
and that a dataset, a base model and an ID registry key agree on it.

See also: tests/core/test_dataset_names.py (a dataset's key),
tests/id_registry/test_hub_model_identity.py (a model on every surface),
tests/assemble/test_ai_base_model.py (a base-model stub).
"""

from __future__ import annotations

import pytest

from pitloom.core.dataset_names import dataset_key
from pitloom.core.hub_repo_id import hub_repo_key, is_hub_repo_id
from pitloom.id_registry import model_name_key


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("OpenAI-Community/GPT2", "openai-community/gpt2"),
        ("org-a/llama", "org-a/llama"),
        ("GPT2", "gpt2"),  # an id with no owner is one too
        ("Org/M.v1_2", "org/m.v1_2"),
        ("Org/M--x", "Org/M--x"),  # no id: kept as given
        ("Org/M.git", "Org/M.git"),
        ("Org /M", "Org /M"),
        ("A/B/C", "A/B/C"),
        ("My Model", "My Model"),
        ("", ""),
    ],
)
def test_a_hub_id_is_keyed_in_lower_case_and_nothing_else_is(
    name: str, key: str
) -> None:
    assert hub_repo_key(name) == key
    assert (key != name) <= is_hub_repo_id(name)  # only an id is folded
    assert hub_repo_key(key) == key  # a key is its own key


@pytest.mark.parametrize("name", ["Org-A/Llama", "GPT2", "Org/M--x", "My Model"])
def test_a_dataset_and_a_model_compare_one_id_alike(name: str) -> None:
    """One rule for every Hub id: a dataset's key is the same fold."""
    assert dataset_key(name) == hub_repo_key(name)


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("Org-A/Llama", "org-a/llama"),
        ("org-a/llama", "org-a/llama"),
        ("GPT2", "GPT2"),  # no owner: a plain name, or a file's stem
        ("MyModel", "MyModel"),
        ("My Team/Model", "My Team/Model"),  # no Hub id
        ("Models/Org/M", "Models/Org/M"),
        # A first part the Hub reserves names no Hub model: as often a path.
        ("models/Foo.gguf", "models/Foo.gguf"),
        ("Datasets/Squad", "Datasets/Squad"),
        ("docs/Readme.bin", "docs/Readme.bin"),
        ("Weights/Foo.bin", "weights/foo.bin"),  # the shape alone decides
    ],
)
def test_a_model_name_key_folds_only_a_hub_model_id_with_an_owner(
    name: str, key: str
) -> None:
    assert model_name_key(name) == key
    assert model_name_key(key) == key
