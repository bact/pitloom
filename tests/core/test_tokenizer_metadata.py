# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The tokenizer record: the fold of a second source under the first.

See also: :mod:`tests.assemble.test_ai_tokenizer` (the SPDX output) and
:mod:`tests.extract.test_tokenizer_facts` (the readers).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.core.tokenizer_metadata import (
    SpecialToken,
    TokenizerFile,
    TokenizerInfo,
)


def test_filled_from_none_returns_self() -> None:
    info = TokenizerInfo(vocab_size=0)
    assert info.filled_from(None) is info


def test_filled_from_takes_missing_scalars_and_keeps_zero() -> None:
    mine = TokenizerInfo(
        vocab_size=0,
        provenance={"vocab_size": "gguf"},
    )
    theirs = TokenizerInfo(
        tokenizer_class="T",
        vocab_size=99,
        merge_count=0,
        provenance={"vocab_size": "json", "class": "cfg"},
    )
    merged = mine.filled_from(theirs)
    assert merged.vocab_size == 0  # empty-but-present is authoritative
    assert merged.tokenizer_class == "T"
    assert merged.merge_count == 0
    assert merged.provenance == {"vocab_size": "gguf", "class": "cfg"}


@pytest.mark.parametrize(
    ("mine", "theirs", "expected"),
    [
        pytest.param(
            [SpecialToken("bos", token_id=1)],
            [SpecialToken("bos", token="<s>", token_id=7)],
            [SpecialToken("bos", "<s>", 1)],
            id="id-mine-text-theirs",
        ),
        pytest.param(
            [SpecialToken("eos", token="</s>")],
            [SpecialToken("eos", token="x", token_id=2)],
            [SpecialToken("eos", "</s>", 2)],
            id="text-mine-id-theirs",
        ),
        pytest.param(
            [SpecialToken("pad", token="<pad>")],
            [SpecialToken("unk", token="<unk>")],
            [SpecialToken("unk", "<unk>"), SpecialToken("pad", "<pad>")],
            id="roles-union-in-role-order",
        ),
        pytest.param(
            [SpecialToken("unk")],
            [],
            [SpecialToken("unk")],
            id="role-with-no-fact-kept",
        ),
        pytest.param(
            [],
            [SpecialToken("bos", token="<s>")],
            [SpecialToken("bos", "<s>")],
            id="only-theirs",
        ),
    ],
)
def test_filled_from_special_tokens(
    mine: list[SpecialToken],
    theirs: list[SpecialToken],
    expected: list[SpecialToken],
) -> None:
    merged = TokenizerInfo(special_tokens=tuple(mine)).filled_from(
        TokenizerInfo(special_tokens=tuple(theirs))
    )
    assert list(merged.special_tokens) == expected


def test_filled_from_files_dedup_by_name_and_sorted() -> None:
    mine = TokenizerInfo(files=(TokenizerFile("tokenizer.json", sha256="aa"),))
    theirs = TokenizerInfo(
        files=(
            TokenizerFile("vocab.txt"),
            TokenizerFile("tokenizer.json", sha256="bb"),
            TokenizerFile("merges.txt"),
        )
    )
    merged = mine.filled_from(theirs)
    assert [f.name for f in merged.files] == [
        "merges.txt",
        "tokenizer.json",
        "vocab.txt",
    ]
    assert merged.files[1].sha256 == "aa"  # the first source wins


def test_facts_are_sorted_and_name_each_special_token_part_stated() -> None:
    info = TokenizerInfo(
        vocab_size=0,
        tokenizer_class="T",
        special_tokens=(
            SpecialToken("eos", token="</s>"),
            SpecialToken("bos", token_id=1),
            SpecialToken("pad"),
        ),
    )
    assert info.facts() == [
        ("bos_token_id", 1),
        ("class", "T"),
        ("eos_token", "</s>"),
        ("vocab_size", 0),
    ]
    assert not info.is_empty()


@pytest.mark.parametrize(
    ("info", "empty"),
    [
        pytest.param(TokenizerInfo(), True, id="nothing"),
        pytest.param(
            TokenizerInfo(special_tokens=(SpecialToken("bos"),)), True, id="bare-role"
        ),
        pytest.param(TokenizerInfo(merge_count=0), False, id="zero-is-stated"),
        pytest.param(TokenizerInfo(files=(TokenizerFile("t.json"),)), False, id="file"),
    ],
)
def test_is_empty_counts_a_stated_zero_and_a_file(
    info: TokenizerInfo, empty: bool
) -> None:
    assert info.is_empty() is empty
