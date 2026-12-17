# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a ``config.json`` is a Hugging Face model's: a value that states
something is evidence, a placeholder is none, and a file made to cost
memory is refused before it is parsed.

See also: tests/extract/model_grouping/test_model_grouping.py (the grouping
that asks).
"""

from __future__ import annotations

import json
import random
from typing import Any

import pytest

from pitloom.extract.ai_model import hf_config
from pitloom.extract.ai_model.hf_config import (
    MODEL_CONFIG_MAX_BYTES,
    MODEL_CONFIG_MAX_CONTAINERS,
    is_model_config,
    over_containers,
)

_BOM = b"\xef\xbb\xbf"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (b'{"model_type": "bert"}', True),
        (b'{"architectures": ["BertModel"]}', True),
        (_BOM + b'{"model_type": "bert"}', True),
        (b'{"model_type": "", "architectures": ["BertModel"]}', True),
        (b'{"model_type": ""}', False),
        (b'{"model_type": " "}', False),
        (b'{"model_type": null}', False),
        (b'{"model_type": 1}', False),
        (b'{"model_type": ["bert"]}', False),
        (b'{"architectures": []}', False),
        (b'{"architectures": [""]}', False),
        (b'{"architectures": [null, 1]}', False),
        (b'{"architectures": [null, "BertModel"]}', True),
        (b'{"architectures": "BertModel"}', False),
        (b'{"architectures": {"a": "b"}}', False),
        (b'{"model_type": "", "architectures": []}', False),
        (b'{"other": "x"}', False),
        (b'["model_type"]', False),
        (b'{"model_type": "bert"', False),
        (b"\xff\xfe", False),
        (b"", False),
        (None, False),
    ],
    ids=[
        "model-type",
        "architectures",
        "bom",
        "empty-then-stated",
        "empty-string",
        "blank-string",
        "null",
        "number",
        "list-as-type",
        "empty-list",
        "list-of-empty",
        "list-of-no-string",
        "list-with-one",
        "string-as-list",
        "object",
        "both-empty",
        "neither",
        "no-object",
        "cut-short",
        "not-utf-8",
        "no-byte",
        "absent",
    ],
)
def test_only_a_value_that_states_something_is_evidence(
    raw: bytes | None, expected: bool
) -> None:
    assert is_model_config(raw) is expected


def test_the_largest_real_config_is_within_the_limits() -> None:
    """An ImageNet-22k classifier's config: 21,841 labels in ``id2label``
    and in ``label2id``, about 1.7 MB on the Hub."""
    labels = {str(i): f"label {i:05d}, its synonyms" for i in range(21_841)}
    config = {
        "architectures": ["ConvNextForImageClassification"],
        "id2label": labels,
        "label2id": {name: i for i, name in labels.items()},
        "model_type": "convnext",
    }
    raw = json.dumps(config, indent=2).encode()
    assert 1_700_000 < len(raw) < MODEL_CONFIG_MAX_BYTES // 2
    assert is_model_config(raw)


def _spy_parse(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The sizes of what the module parses (its own name of
    :func:`json.loads`, never the shared module's)."""
    parsed: list[int] = []
    real = json.loads

    def loads(raw: bytes) -> Any:
        parsed.append(len(raw))
        return real(raw)

    monkeypatch.setattr(hf_config, "loads", loads)
    return parsed


def _padded(size: int) -> bytes:
    """A model config of exactly *size* bytes."""
    head = b'{"model_type": "bert", "pad": "'
    return head + b"x" * (size - len(head) - 2) + b'"}'


def test_a_config_over_the_byte_limit_is_not_parsed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parsed = _spy_parse(monkeypatch)
    assert is_model_config(_padded(MODEL_CONFIG_MAX_BYTES))
    assert parsed == [MODEL_CONFIG_MAX_BYTES]  # the limit itself is read
    assert not is_model_config(_padded(MODEL_CONFIG_MAX_BYTES + 1))
    assert len(parsed) == 1
    assert MODEL_CONFIG_MAX_BYTES <= 4 * 1024 * 1024


@pytest.mark.parametrize("unit", [b"[],", b"{},"], ids=["arrays", "objects"])
def test_a_config_of_many_containers_is_not_parsed(
    monkeypatch: pytest.MonkeyPatch, unit: bytes
) -> None:
    """A small file of empty arrays or objects would cost many times its
    size to parse: refused by a count of its brackets, one over the limit
    and not one at it."""
    parsed = _spy_parse(monkeypatch)

    def config(containers: int) -> bytes:
        # The outer object and the array are two of the containers.
        body = unit * (containers - 2)
        return b'{"model_type": "bert", "a": [' + body[:-1] + b"]}"

    assert is_model_config(config(MODEL_CONFIG_MAX_CONTAINERS))
    assert len(parsed) == 1
    assert not is_model_config(config(MODEL_CONFIG_MAX_CONTAINERS + 1))
    assert len(parsed) == 1


@pytest.mark.parametrize(
    ("raw", "opened"),
    [
        (b'{"a": [1]}', 2),
        (b'{"a": "[[{{"}', 1),
        (b'{"[k{": ["[", {"{": "}"}]}', 3),
        (rb'{"a": "x\"[[", "b": []}', 2),  # an escaped quote does not close
        (rb'{"a": "x\\", "b": [[]]}', 3),  # an escaped backslash, then a close
        (rb'{"a": "x\\\"[", "b": []}', 2),
        (b'{"a": "never closed [[[[', 1),
        (b'{"a": "' + b"\\" * 200 + b'", "b": [[]]}', 3),  # a long even run
        (b'{"a": "' + b"\\" * 201 + b'", "b": [[]]}', 1),  # odd: never closed
        (b'[[["a', 3),
        (b"", 0),
    ],
    ids=[
        "none-in-strings",
        "in-a-value",
        "in-keys-and-values",
        "escaped-quote",
        "escaped-backslash",
        "both",
        "unclosed",
        "long-even-backslash-run",
        "long-odd-backslash-run",
        "unclosed-after",
        "empty",
    ],
)
def test_a_bracket_inside_a_string_opens_nothing(raw: bytes, opened: int) -> None:
    """Told as a parser tells a string: one at the count is within the
    limit, one over it is not."""
    assert not over_containers(raw, opened)
    assert opened == 0 or over_containers(raw, opened - 1)


def test_the_strings_are_walked_only_when_the_plain_count_is_over(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    walked: list[int] = []
    real = hf_config._opened_outside_strings  # pylint: disable=protected-access

    def spy(raw: bytes, limit: int) -> int:
        walked.append(limit)
        return real(raw, limit)

    monkeypatch.setattr(hf_config, "_opened_outside_strings", spy)
    assert not over_containers(b'{"a": "[["}', 3) and not walked
    assert not over_containers(b'{"a": "[["}', 2) and walked == [2]
    # the walk stops once it is over the limit
    assert real(b"[" * 10 + b'"x"' + b"[" * 10, 4) == 10


def test_a_tokenizer_config_of_real_size_is_a_model_s_file_within_the_limits() -> None:
    """The limits were sized on ``config.json``: a ``tokenizer_config.json``
    opens an object per added token, and its chat template holds brackets
    by the thousand, in a string."""
    template = "{% for m in messages %}{{ m['role'] }}[INST]{% endfor %}" * 20_000
    config = {
        "tokenizer_class": "T",
        "chat_template": template,
        "added_tokens_decoder": {
            str(i): {"content": f"<|reserved_{i}|>", "special": True}
            for i in range(8_000)
        },
    }
    raw = json.dumps(config).encode()
    plain = raw.count(b"[") + raw.count(b"{")
    assert plain > MODEL_CONFIG_MAX_CONTAINERS > 8_002  # only its strings are over
    assert len(raw) < MODEL_CONFIG_MAX_BYTES
    assert not over_containers(raw, MODEL_CONFIG_MAX_CONTAINERS)
    assert over_containers(raw, 8_001) and not over_containers(raw, 8_002)


def _containers(document: Any) -> int:
    """The arrays and objects a parse of *document* built."""
    if isinstance(document, dict):
        return 1 + sum(_containers(value) for value in document.values())
    if isinstance(document, list):
        return 1 + sum(_containers(value) for value in document)
    return 0


#: The pieces of a random string: what a walk could take for structure.
_PIECES = ("[", "{", "]", "}", '"', "\\", "\\\\", "a", "\u00e9", "\U0001f600")


def _random_value(rng: random.Random, depth: int = 0) -> Any:
    pick = rng.random()
    if depth > 4 or pick < 0.4:
        return "".join(rng.choice(_PIECES) for _ in range(rng.randrange(8)))
    if pick < 0.7:
        return [_random_value(rng, depth + 1) for _ in range(rng.randrange(4))]
    return {
        str(i) + rng.choice(_PIECES): _random_value(rng, depth + 1) for i in range(3)
    }


def test_in_utf_8_the_count_is_a_parse_s() -> None:
    """Seeded: the arrays and objects outside the strings of a valid UTF-8
    document, with or without a byte order mark, escaped or not, are
    exactly those a parse builds."""
    rng = random.Random(20261217)
    for _ in range(2000):
        document = {"a": _random_value(rng)}
        raw = json.dumps(document, ensure_ascii=rng.random() < 0.5).encode()
        raw = _BOM + raw if rng.random() < 0.2 else raw
        opened = _containers(json.loads(raw))
        assert not over_containers(raw, opened), raw
        assert over_containers(raw, opened - 1), raw


@pytest.mark.parametrize(
    "encoding", ["utf-16-le", "utf-16-be", "utf-32-le", "utf-32-be"]
)
@pytest.mark.parametrize("bom", [False, True], ids=["no-bom", "bom"])
def test_in_another_encoding_every_bracket_byte_counts(
    encoding: str, bom: bool
) -> None:
    """A parser reads UTF-16 and UTF-32 too, where the byte ``"`` occurs
    inside characters: the strings are not walked, and the plain count,
    never under the true one, stands. A file of many arrays is refused
    however its strings fall."""
    many = '{"model_type": "gpt2", "a": "\u2200\u2222", "x": [' + "[]," * 300 + "0]}"
    raw = (("\ufeff" if bom else "") + many).encode(encoding)
    assert _containers(json.loads(raw)) == 302
    assert over_containers(raw, 301) and not over_containers(raw, 400)
    # a bracket inside a string is counted: the plain count stands
    quoted = (("\ufeff" if bom else "") + '{"a": "[[[["}').encode(encoding)
    assert over_containers(quoted, 4) and not over_containers(quoted, 5)
