# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The size of the vocabulary a ``tokenizer.json`` holds: a count of the
entries it stores, ``0`` for an empty table and ``None`` for none.

See also: tests/extract/model_sidecars/test_model_sidecar_facts.py (the
claim made of it).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pitloom.extract.ai_model.hf_tokenizer import (
    TOKENIZER_FILE_NAMES,
    vocabulary_size,
)

_FOLDER = Path(__file__).parents[2] / "fixtures" / "aimodels" / "hf-folder"


def test_the_fixture_vocabulary_is_counted() -> None:
    data = json.loads((_FOLDER / "tokenizer.json").read_bytes())
    assert vocabulary_size(data) == len(data["model"]["vocab"]) == 14


@pytest.mark.parametrize(
    ("data", "size"),
    [
        ({"model": {"vocab": {"a": 0, "b": 1}}}, 2),
        ({"model": {"vocab": [["a", 0.0], ["b", -1.5], ["c", -2.0]]}}, 3),
        ({"model": {"vocab": {}}}, 0),
        ({"model": {"vocab": []}}, 0),
        ({"model": {"vocab": None}}, None),
        ({"model": {"vocab": 7}}, None),
        ({"model": {"vocab": "abc"}}, None),
        ({"model": {}}, None),
        ({"model": [{"vocab": {"a": 0}}]}, None),
        ({"vocab": {"a": 0}}, None),
        ({}, None),
        ([], None),
        (None, None),
    ],
    ids=[
        "object",
        "list",
        "empty-object",
        "empty-list",
        "null",
        "number",
        "string",
        "no-vocab",
        "model-is-a-list",
        "vocab-at-the-top",
        "empty-file",
        "no-object",
        "absent",
    ],
)
def test_the_count_is_of_what_the_file_stores(data: object, size: int | None) -> None:
    assert vocabulary_size(data) == size


def test_the_tokenizer_file_names_are_sorted_and_distinct() -> None:
    assert list(TOKENIZER_FILE_NAMES) == sorted(set(TOKENIZER_FILE_NAMES))
