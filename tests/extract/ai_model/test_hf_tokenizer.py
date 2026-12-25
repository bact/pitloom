# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The size of the vocabulary a ``tokenizer.json`` holds, counted by a walk
of its bytes: the entries it stores, ``0`` for an empty table and ``None``
for none; a file the walk cannot follow is refused, never half counted.

See also: tests/extract/ai_model/test_hf_tokenizer_agreement.py (seeded
agreement with a parse) and
tests/extract/model_sidecars/test_model_sidecar_facts.py (the claim made of
it).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import tracemalloc
from pathlib import Path

import pytest

from pitloom.extract.ai_model.hf_tokenizer import (
    MAX_DEPTH,
    TOKENIZER_FILE_NAMES,
    NotAnObject,
    TokenizerMalformed,
    count_vocabulary,
)

_FOLDER = Path(__file__).parents[2] / "fixtures" / "aimodels" / "hf-folder"


def test_the_fixture_vocabulary_is_counted() -> None:
    raw = (_FOLDER / "tokenizer.json").read_bytes()
    assert count_vocabulary(raw) == len(json.loads(raw)["model"]["vocab"]) == 14


@pytest.mark.parametrize(
    ("raw", "size"),
    [
        (b'{"model": {"vocab": {"a": 0, "b": 1}}}', 2),
        (b'{"model": {"vocab": [["a", 0.0], ["b", -1.5], ["c", -2.0]]}}', 3),
        (b'{"model": {"vocab": {}}}', 0),
        (b'{"model": {"vocab": [ \n ]}}', 0),
        (b'{"model": {"vocab": null}}', None),
        (b'{"model": {"vocab": 7}}', None),
        (b'{"model": {"vocab": "a,b"}}', None),
        (b'{"model": {}}', None),
        (b'{"model": [{"vocab": {"a": 0}}]}', None),
        (b'{"model": ["vocab", [1, 2]]}', None),
        (b'{"vocab": {"a": 0}}', None),
        (b'{"x": {"model": {"vocab": {"a": 0}}}}', None),
        (b'{"model": {"x": 1}, "y": {"vocab": [1]}}', None),
        (b'{"model": {"x": {"vocab": {"a": 0}}}}', None),
        (b'{"model": {"x": "\\"vocab\\": [1, 2]"}}', None),
        (b"{}", None),
        (b'{"\\u006dodel": {"voc\\u0061b": {"a": 0}}}', 1),
        (b'{"model": {"vocab": {"a,\\"b": [1, {"c": 2}], "d\\\\": {}}}}', 2),
        (b'{"model": {"vocab": {"a": 0, "a": 1}}}', 2),
        (b'{"model": {"vocab": [1]}, "model": [7]}', None),
        (b'{"model": {"vocab": [1]}, "model": 7}', 1),
        (b'{"model": {"vocab": [1], "vocab": {"a": 0, "b": 1}}}', 2),
        (b'\xef\xbb\xbf {"model": {"vocab": [1]}} \n', 1),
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
        "model-is-a-list-naming-vocab",
        "vocab-at-the-top",
        "model-deeper",
        "vocab-in-a-later-value",
        "vocab-deeper",
        "vocab-in-a-string",
        "empty-object-file",
        "escaped-keys",
        "escapes-and-nesting-in-entries",
        "duplicate-entries-as-written",
        "second-model-replaces",
        "second-model-not-a-container-unseen",
        "second-vocab-replaces",
        "bom-and-space",
    ],
)
def test_the_count_is_of_what_the_file_stores(raw: bytes, size: int | None) -> None:
    assert count_vocabulary(raw) == size


@pytest.mark.parametrize(
    ("raw", "why"),
    [
        (b"", "no JSON value in it"),
        (b" \n", "no JSON value in it"),
        (b'{"model": {"vocab": [1, 2]}', "ends inside an array or object"),
        (b'{"model": {"vocab": ["a', "ends inside a string"),
        (b'{"model": {"vocab": [1]}}}', "after the end of its top level"),
        (b'{"model": {"vocab": [1]]}', "closes nothing open"),
        (b'{"model": {"vocab": [[[1}]]}}', "closes nothing open"),
        (b'{"x": [{]}', "closes nothing open"),
        (b'{"model": {"vocab": [1}}}', "closes nothing open"),
        (b'{"model": {"vocab": [1]}} x', "after the end of its top level"),
        (b'{"model": {"vocab": [1]}}{}', "after the end of its top level"),
        (b'{"model": {"vocab": ["\\x"]}}', "an escape or a control character"),
        (b'{"model": {"vocab": ["\\u12"]}}', "an escape or a control character"),
        (b'{"model": {"vocab": ["a\tb"]}}', "an escape or a control character"),
        (b'{"model": {"vocab": [#]}}', "a byte outside a string"),
        (b'{"model": {"vocab": ["\xff"]}}', "^invalid "),
        (b'{"model": {"vocab": ["\xc3"]}}', "^invalid "),
        (b"[" * (MAX_DEPTH + 1) + b"]" * (MAX_DEPTH + 1), "nested too deeply"),
    ],
    ids=[
        "empty",
        "space",
        "truncated",
        "unclosed-string",
        "one-close-too-many",
        "close-of-the-wrong-kind",
        "close-of-the-wrong-kind-below",
        "close-of-the-wrong-kind-elsewhere",
        "mismatched-close",
        "trailing-text",
        "second-value",
        "bad-escape",
        "short-unicode-escape",
        "control-character",
        "stray-byte",
        "not-utf-8",
        "cut-utf-8",
        "deep",
    ],
)
def test_a_file_the_walk_cannot_follow_gives_no_count(raw: bytes, why: str) -> None:
    with pytest.raises(TokenizerMalformed, match=why):
        count_vocabulary(raw)
    if b"[" * MAX_DEPTH not in raw:  # a parser goes deeper
        with pytest.raises(ValueError):
            json.loads(raw)  # a parser refuses it too


def test_a_long_string_with_escapes_is_read_whole() -> None:
    entry = '"' + "\\n\\u00e9\\\\" * 3000 + '"'
    raw = ('{"model": {"vocab": [' + entry + ", 1]}}").encode()
    assert count_vocabulary(raw) == 2 == len(json.loads(raw)["model"]["vocab"])
    with pytest.raises(TokenizerMalformed, match="an escape or a control"):
        count_vocabulary(raw.replace(b"\\u00e9", b"\\u00g9", 1))


@pytest.mark.parametrize(
    "encoding", ["utf-16-le", "utf-16-be", "utf-32-le", "utf-32-be"]
)
@pytest.mark.parametrize("bom", [False, True], ids=["no-bom", "bom"])
def test_a_file_in_another_encoding_a_parser_reads_is_not_walked(
    encoding: str, bom: bool
) -> None:
    text = '{"model": {"vocab": {"a": 0, "b": 1}}}'
    raw = (("\ufeff" if bom else "") + text).encode(encoding)
    assert len(json.loads(raw)["model"]["vocab"]) == 2  # a parser reads it
    with pytest.raises(TokenizerMalformed, match="^encoded as utf-"):
        count_vocabulary(raw)


@pytest.mark.parametrize(
    "raw",
    [b"[1]", b'[{"model": {"vocab": [1]}}]', b'"text"', b"null", b"7"],
    ids=["array", "array-of-the-object", "string", "null", "number"],
)
def test_a_top_level_that_is_no_object_is_said(raw: bytes) -> None:
    with pytest.raises(NotAnObject):
        count_vocabulary(raw)


def test_an_array_at_the_top_is_still_checked() -> None:
    with pytest.raises(TokenizerMalformed):
        count_vocabulary(b"[1, [2]")


def test_the_document_is_never_built() -> None:
    """The walk keeps the bytes it was given and nothing in proportion to
    the entries: a parse of the same file takes many times its size."""
    vocab = ",".join(f'"token {i}": {i}' for i in range(200_000))
    raw = ('{"model": {"vocab": {' + vocab + "}}}").encode()
    tracemalloc.start()
    try:
        assert count_vocabulary(raw) == 200_000
        walked = tracemalloc.get_traced_memory()[1]
        tracemalloc.reset_peak()
        assert len(json.loads(raw)["model"]["vocab"]) == 200_000
        parsed = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert parsed > 2 * len(raw)  # what building the document costs
    assert walked < len(raw) // 2


def test_the_tokenizer_file_names_are_sorted_and_distinct() -> None:
    assert list(TOKENIZER_FILE_NAMES) == sorted(set(TOKENIZER_FILE_NAMES))
