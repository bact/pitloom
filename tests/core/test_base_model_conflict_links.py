# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The record of a conflict of base models says what the SBOM links: over a
grid of what the model file, the Hub tags, a library caller, the card and
the weights state, the candidates that stand are the base models linked to,
and the relations that stand are those of the link.

See also: tests/core/test_base_model_conflict.py (one row for each way
sources meet).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import itertools
import json
from collections import Counter
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_conflict import EMPTY_LIST_TYPE
from tests._assembling import build_model
from tests._author_routes import CREATED
from tests._base_model_steps import Step, Steps, conflicts_of, met, read_model

_URL_A = "https://huggingface.co/org/a"
_FILES: dict[str, list[str]] = {
    "none": [],
    "a": ["org/a"],
    "a-and-b": ["org/a", "org/b"],
}
_TAGS: dict[str, list[Step]] = {
    "no-tags": [],
    "tags": [Steps.tags("org/a", "finetune", "quantized")],
}
_CALLERS: dict[str, list[Step]] = {
    "no-caller": [],
    "unset": [Steps.caller(None)],
    "empty": [Steps.caller([])],
    "url-and-c": [Steps.caller([_URL_A, "org/c"])],
    "c": [Steps.caller(["org/c"])],
    "own": [Steps.caller(["org/me"])],
    "a-and-b": [Steps.caller(["org/a", "org/b"], "from our training log")],
}
_CARDS: dict[str, list[Step]] = {
    "no-card": [],
    "a": [Steps.card("base_model: org/a")],
    "a-quantized": [Steps.card("base_model: org/A\nbase_model_relation: quantized")],
    "a-distill": [Steps.card("base_model: org/a\nbase_model_relation: distill")],
    "b": [Steps.card("base_model: org/b")],
    "empty": [Steps.card("base_model: []")],
    "own": [Steps.card("base_model: org/me")],
}
_KITS: dict[str, list[Step]] = {
    "no-kit": [],
    "b": [Steps.weights("org/b")],
    "gpt2": [Steps.weights("gpt2")],
}


def _named(text: str) -> str:
    """The base model *text* names, of those of the grid."""
    return "org/a" if text == _URL_A else text.lower()


def _linked(model: AiModelMetadata) -> dict[str, set[str]]:
    """The base models the SBOM of *model* links to, with the relations of
    each link."""
    graph = json.loads(build_model(model, CREATED).to_json())["@graph"]
    names = {one.get("spdxId"): one.get("name") for one in graph}
    found: dict[str, set[str]] = {}
    for one in graph:
        if one.get("relationshipType") == "descendantOf":
            words = one.get("comment", "").removeprefix("derivation: ")
            found[_named(names[one["to"][0]])] = set(filter(None, words.split(", ")))
    return found


def _standing(record: cm.ConflictRecord) -> list[str]:
    """What stands in *record*, but that there is none."""
    return sorted(
        _named(one.claim.value or "")
        for one in record.candidates
        if one.status != cm.PASSED_OVER and one.value_type != EMPTY_LIST_TYPE
    )


@pytest.mark.parametrize("file", _FILES)
@pytest.mark.parametrize("caller", _CALLERS)
def test_what_stands_is_what_is_linked(tmp_path: Path, file: str, caller: str) -> None:
    seen: Counter[str] = Counter()
    # The weights are held against a declared base model.
    kits = _KITS if _FILES[file] else ["no-kit"]
    for tags, card, kit, late in itertools.product(_TAGS, _CARDS, kits, (False, True)):
        then = [*_CALLERS[caller], *_CARDS[card]]
        steps = [*_TAGS[tags], *_KITS[kit], *(reversed(then) if late else then)]
        model = met(tmp_path, read_model(*_FILES[file]), *steps)
        case = f"{tags} {card} {kit} caller-last={late}"
        linked = _linked(model)
        for field, _, record in conflicts_of(model):
            of_relation = field == "base_model_relation"
            if record is None:
                # The entry then has the claims of what the caller unset, too.
                assert (
                    "org/a" not in linked
                    if of_relation
                    else caller == "unset" and not late and card != "no-card"
                ), case
                continue
            seen[field] += 1
            assert not cm.conflict_problems(record), case
            assert _standing(record) == sorted(
                linked["org/a"] if of_relation else linked
            ), case
    assert seen["base_model"], "no conflict met: the grid tests nothing"
    assert bool(seen["base_model_relation"]) == (file != "none")
