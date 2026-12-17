# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The grammar of a ``tokenizer.json`` vocabulary, checked as the walk
meets it (:mod:`pitloom.extract.ai_model._vocab_entries`), the quiet walk
of what is not looked for, and the limit on the tokens walked.

See also: tests/extract/ai_model/test_hf_tokenizer.py (the walk) and
tests/extract/ai_model/test_hf_tokenizer_agreement.py (seeded agreement).
"""

from __future__ import annotations

import json
import time

import pytest

from pitloom.extract.ai_model import hf_tokenizer
from pitloom.extract.ai_model.hf_tokenizer import (
    TokenizerMalformed,
    TokensOverCap,
    count_vocabulary,
)


def _vocab(text: str) -> bytes:
    return ('{"model": {"vocab": ' + text + "}}").encode()


@pytest.mark.parametrize(
    "raw",
    [
        _vocab('{"a":0 "b":1}'),
        _vocab("[1 2 3]"),
        _vocab('{"a":0,,"b":1}'),
        _vocab('{"a":0,"b":1,}'),
        _vocab("[1,2,]"),
        _vocab("[,]"),
        _vocab("[,1]"),
        _vocab('{"a" "b" "c" "d"}'),
        _vocab('{"a"::0}'),
        _vocab('{"a":}'),
        _vocab('{"a"}'),
        _vocab("{1:2}"),
        _vocab("{[]:1}"),
        _vocab("[1:2]"),
        _vocab("[01]"),
        _vocab("[1.]"),
        _vocab("[-]"),
        _vocab("[tru]"),
        _vocab("[truefalse]"),
        _vocab('["a" "b"]'),
        _vocab("[[] []]"),
        _vocab('{"a":[,1]}'),
        _vocab('{"a":{"b" 1}}'),
        _vocab("[[1,]]"),
    ],
    ids=[
        "object-missing-comma",
        "list-missing-commas",
        "double-comma",
        "trailing-comma-object",
        "trailing-comma-list",
        "comma-alone",
        "leading-comma",
        "keys-without-colons",
        "double-colon",
        "no-value",
        "no-colon",
        "number-key",
        "array-key",
        "colon-in-list",
        "leading-zero",
        "cut-fraction",
        "minus-alone",
        "cut-literal",
        "two-literals",
        "two-strings",
        "two-arrays",
        "inside-a-value",
        "inside-a-value-object",
        "trailing-comma-below",
    ],
)
def test_a_vocabulary_broken_anywhere_has_no_count(raw: bytes) -> None:
    with pytest.raises(ValueError):
        json.loads(raw)  # a parser refuses it
    with pytest.raises(TokenizerMalformed, match="out of place in model.vocab"):
        count_vocabulary(raw)


@pytest.mark.parametrize(
    ("text", "size"),
    [
        ("[ 1 , -2.5e+3 ,0.0, true,false , null ]", 6),
        ('[["a", -1.5], ["b", 0]]', 2),
        ('{"a": {"b": [1, {"c": null}]}, "d": "e"}', 2),
        ('{ "a" : 1 , "b" : [ ] }', 2),
        ("[" + ",".join(["7"] * 10_000) + "]", 10_000),
        ('[[1,2,3],{"k":[4,5]}]', 2),
        ("[[[]],[]]", 2),
        ('{"\\u0061":0E5,"b":-0}', 2),
    ],
    ids=[
        "scalars",
        "unigram",
        "nested",
        "spaced",
        "long-run",
        "lists-inside",
        "empty-inside",
        "escaped-key-and-exponent",
    ],
)
def test_a_well_formed_vocabulary_is_counted(text: str, size: int) -> None:
    raw = _vocab(text)
    assert count_vocabulary(raw) == size == len(json.loads(raw)["model"]["vocab"])


@pytest.mark.parametrize(
    ("raw", "size"),
    [
        (b'{"' + b'":[],"'.join([b""] * 300) + b'":[], "model": {"vocab": [1]}}', 1),
        (b'{"x": [], "x": {}, "model": {"vocab": [1, 2]}, "y": []}', 2),
        (b'{"model": {"a": [], "b": {}, "vocab": [1], "c": [[]]}}', 1),
        (b'{"model": {"a": [], "vocab": [1]}, "model": {"x": []}}', None),
        (b'{"model": {"a": []}, "z": [], "model": {"vocab": {"t": 0}}}', 1),
        (b'{"\\u006d\\u006f\\u0064\\u0065\\u006c": {"vocab": [1]}}', 1),
        (b'{"model": {"\\u0076\\u006f\\u0063\\u0061\\u0062": [1]}}', 1),
    ],
    ids=[
        "many-plain-keys-then-model",
        "plain-values-around-model",
        "plain-values-in-model",
        "later-model-without-vocab",
        "model-after-plain-values",
        "model-all-escapes",
        "vocab-all-escapes",
    ],
)
def test_values_not_looked_for_are_passed_and_the_rest_found(
    raw: bytes, size: int | None
) -> None:
    """A key spelt all in escapes is 32 bytes, the longest the walk
    decodes as a name looked for."""
    assert count_vocabulary(raw) == size


def test_the_walk_stops_at_its_token_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    raw = _vocab("[[], [], []]")  # 14 tokens
    monkeypatch.setattr(hf_tokenizer, "TOKENIZER_JSON_MAX_TOKENS", 14)
    assert count_vocabulary(raw) == 3
    monkeypatch.setattr(hf_tokenizer, "TOKENIZER_JSON_MAX_TOKENS", 13)
    with pytest.raises(TokensOverCap):
        count_vocabulary(raw)


@pytest.mark.parametrize(
    "raw",
    [
        b'{"model": {"vocab": 0[1, 2]}}',
        b'{"model": {"vocab" [1, 2]}}',
        b'{"model": {"vocab"::[1, 2]}}',
        b'{"model": {"vocab",[1, 2]}}',
        b'{"model": {"vocab":true{"a": 1}}}',
        b'{"model": {"vocab": [1, 2] 5}}',
        b'{"model": {"vocab": [1, 2],}}',
        b'{"model": {,"vocab": [1, 2]}}',
        b'{"model": {"vocab": [1, 2] "type": "BPE"}}',
        b'{"model": {"type" "BPE", "vocab": [1, 2]}}',
    ],
    ids=[
        "value-before",
        "no-colon",
        "double-colon",
        "comma-for-colon",
        "literal-before",
        "value-after",
        "trailing-comma",
        "leading-comma",
        "no-comma-after",
        "no-colon-before",
    ],
)
def test_a_stray_byte_at_the_vocabulary_s_edge_gives_no_count(raw: bytes) -> None:
    with pytest.raises(ValueError):
        json.loads(raw)  # a parser refuses it
    with pytest.raises(TokenizerMalformed, match="out of place in model$"):
        count_vocabulary(raw)


_SPACES = 200_000


@pytest.mark.parametrize(
    "raw",
    [
        _vocab('{"a": 1' + " " * _SPACES + "2}"),
        _vocab('{"a": true' + "\t" * _SPACES + "false}"),
        _vocab("[1" + " " * _SPACES + "," + " " * _SPACES + "2 3]"),
        _vocab('{"x": [{"a": 1' + " " * _SPACES + "2}]}"),
        _vocab('{"a": 1' + " " * _SPACES + "," + " " * _SPACES + ":}"),
        ('{"model": {"a": 1' + " " * _SPACES + '2, "vocab": [1]}}').encode(),
    ],
    ids=["pair", "literals-and-tabs", "list", "nested", "comma-colon", "model"],
)
def test_long_whitespace_before_a_fault_is_refused_in_linear_time(raw: bytes) -> None:
    """No two runs of whitespace in a pattern touch: a failed match of a
    long run is linear, not quadratic (minutes at this size)."""
    start = time.monotonic()
    with pytest.raises(TokenizerMalformed, match="out of place"):
        count_vocabulary(raw)
    assert time.monotonic() - start < 5
