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
from typing import Any

import pytest

from pitloom.extract.ai_model import hf_config
from pitloom.extract.ai_model.hf_config import (
    MODEL_CONFIG_MAX_BYTES,
    MODEL_CONFIG_MAX_CONTAINERS,
    is_model_config,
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
