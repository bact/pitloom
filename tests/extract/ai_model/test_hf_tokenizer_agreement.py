# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The walk that counts the vocabulary of a ``tokenizer.json`` agrees with a
parse: on seeded random valid documents with distinct keys it counts
exactly ``len(json.loads(raw)["model"]["vocab"])``, and on each of them
broken it gives no count where the parser refuses it.

See also: tests/extract/ai_model/test_hf_tokenizer.py (the cases one by
one).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import random
from typing import Any

import pytest

from pitloom.extract.ai_model.hf_tokenizer import (
    NotAnObject,
    TokenizerMalformed,
    count_vocabulary,
)

#: The pieces of a random string: brackets, quotes, backslashes, colons and
#: commas a walk could take for structure, the two names looked for, and
#: characters of each UTF-8 length.
_PIECES = (
    "[", "{", "]", "}", '"', "\\", ":", ",", "a", " ", "\n", "\x7f",
    "\u00e9", "\u4e2d", "\U0001f600", "vocab", "model",
)  # fmt: skip
#: Bytes put into a document to break it.
_BREAKS = (
    b"}", b"]", b"{", b"[", b'"', b"\\x", b"\x01", b"\xff", b"\\u12",
    b"\\", b"#", b"\xc3", b"Z",
)  # fmt: skip
_DOCUMENTS = 1500


def _text(rng: random.Random) -> str:
    return "".join(rng.choice(_PIECES) for _ in range(rng.randrange(6)))


def _value(rng: random.Random, depth: int = 0) -> Any:
    pick = rng.random()
    if depth > 4 or pick < 0.3:
        return _text(rng)
    if pick < 0.4:
        return rng.choice([0, 1.5, True, None, -3, "vocab", "model"])
    if pick < 0.7:
        return [_value(rng, depth + 1) for _ in range(rng.randrange(4))]
    names = [rng.choice([_text(rng), "vocab", "model"]) for _ in range(4)]
    return {name: _value(rng, depth + 1) for name in names[: rng.randrange(4)]}


def _vocabulary(rng: random.Random) -> Any:
    pick = rng.random()
    if pick < 0.45:
        return {_text(rng) + str(i): rng.choice([i, _value(rng)]) for i in range(8)}
    if pick < 0.8:
        return [_value(rng) for _ in range(rng.randrange(8))]
    return _value(rng)


def _document(rng: random.Random) -> dict[str, Any]:
    """A tokenizer document: ``model.vocab`` of any shape, or none; the two
    names elsewhere too; keys in a random order."""
    document = {rng.choice([_text(rng), "vocab", "x"]): _value(rng) for _ in range(3)}
    if rng.random() < 0.8:
        model = {rng.choice([_text(rng), "x"]): _value(rng) for _ in range(2)}
        if rng.random() < 0.9:
            model["vocab"] = _vocabulary(rng)
        document["model"] = dict(rng.sample(sorted(model.items()), len(model)))
    elif rng.random() < 0.5:
        document["model"] = _value(rng)
    return dict(rng.sample(list(document.items()), len(document)))


def _serialised(rng: random.Random, document: dict[str, Any]) -> bytes:
    """*document* as a writer may write it: escaped or not, indented or
    not, the names spelt with escapes, with space and a byte order mark."""
    text = json.dumps(
        document,
        ensure_ascii=rng.random() < 0.5,
        indent=rng.choice([None, 0, 2]),
        separators=rng.choice([(",", ":"), (", ", ": ")]),
    )
    if rng.random() < 0.2:
        text = text.replace('"vocab"', '"voc\\u0061b"')
        text = text.replace('"model"', '"\\u006dodel"')
    raw = text.encode()
    if rng.random() < 0.1:
        raw = b" \n" + raw + b"\n "
    if rng.random() < 0.1:
        raw = b"\xef\xbb\xbf" + raw
    return raw


def _parsed_count(raw: bytes) -> int | None:
    model = json.loads(raw).get("model")
    vocabulary = model.get("vocab") if isinstance(model, dict) else None
    return len(vocabulary) if isinstance(vocabulary, (list, dict)) else None


def _walked(raw: bytes) -> int | str | None:
    try:
        return count_vocabulary(raw)
    except NotAnObject:
        return "not-an-object"
    except TokenizerMalformed:
        return "malformed"


@pytest.mark.parametrize("seed", [20261217, 7])
def test_the_walk_counts_what_a_parse_counts(seed: int) -> None:
    rng = random.Random(seed)
    counted = set()
    for _ in range(_DOCUMENTS):
        raw = _serialised(rng, _document(rng))
        expected = _parsed_count(raw)
        assert _walked(raw) == expected, raw
        counted.add(expected is None)
    assert counted == {True, False}  # both kinds were met


@pytest.mark.parametrize("seed", [20261217, 7])
def test_a_document_broken_anywhere_gives_no_count(seed: int) -> None:
    rng = random.Random(seed)
    refused = 0
    for _ in range(_DOCUMENTS):
        raw = bytearray(json.dumps(_document(rng)).encode())
        pick = rng.random()
        if pick < 0.4:
            del raw[rng.randrange(len(raw)) :]
        elif pick < 0.7:
            raw += rng.choice(_BREAKS + (b" 1",))
        else:
            at = rng.randrange(len(raw) + 1)
            raw[at:at] = rng.choice(_BREAKS)
        try:
            json.loads(bytes(raw))
        except ValueError:
            refused += 1
            assert not isinstance(_walked(bytes(raw)), int), bytes(raw)
    assert refused > _DOCUMENTS // 2  # most breaks were real ones
