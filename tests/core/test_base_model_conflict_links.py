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
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_conflict import EMPTY_LIST_TYPE
from tests._assembling import build_model
from tests._author_routes import CREATED
from tests._base_model_steps import Step, Steps, conflicts_of, met, read_model

#: The label of a source, and a value it states.
_Said = tuple[str, str]

_URL_A = "https://huggingface.co/org/a"
_FILES: dict[str, list[str]] = {
    "none": [],
    "a": ["org/a"],
    "a-and-b": ["org/a", "org/b"],
}
_TAGS: dict[str, list[Step]] = {
    "no-tags": [],
    "tags": [Steps.tags("org/a", "finetune", "quantized")],
    "tags-and-card": [Steps.tags("org/a", "finetune", "quantized", card="distill")],
}
_CALLERS: dict[str, list[str] | None] = {
    "unset": None,
    "empty": [],
    "url-and-c": [_URL_A, "org/c"],
    "c": ["org/c"],
    "own": ["org/me"],
    "a-and-b": ["org/a", "org/b"],
}
_CALLER_STEPS: dict[str, list[Step]] = {
    "no-caller": [],
    "relates": [Steps.related({0: ("merge",)})],
    "relates-none": [Steps.related({})],
    **{name: [Steps.caller(bases)] for name, bases in _CALLERS.items()},
    "a-and-b": [Steps.caller(["org/a", "org/b"], "from our training log")],
}
#: What the card states: its base models, and its relation.
_CARDS: dict[str, tuple[list[str], str | None]] = {
    "a": (["org/a"], None),
    "a-quantized": (["org/A"], "quantized"),
    "a-distill": (["org/a"], "distill"),
    "b-merge": (["org/b"], "merge"),
    "empty": ([], None),
    "own": (["org/me"], None),
}
_KITS: dict[str, list[Step]] = {
    "no-kit": [],
    "b": [Steps.weights("org/b")],
    "gpt2": [Steps.weights("gpt2")],
}


def _card_step(card: str) -> list[Step]:
    """The step of the card *card* of the grid (none: no card)."""
    if card not in _CARDS:
        return []
    bases, relation = _CARDS[card]
    stated = "" if relation is None else f"\nbase_model_relation: {relation}"
    return [Steps.card(f"base_model: {json.dumps(bases)}{stated}")]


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


def _really_states(file: str, tags: str, caller: str, card: str) -> set[_Said]:
    """Each statement of a source of the case, by the source's label: the
    base models (``[]``: that there is none) and the relations."""
    bases, relation = _CARDS.get(card, (None, None))
    lists = {
        "m.gguf": _FILES[file],
        "tests/_base_model_steps.py": _CALLERS.get(caller),
        "README.md": bases,
    }
    said = {
        (source, _named(text))
        for source, texts in lists.items()
        if texts is not None
        for text in texts or ["[]"]
    }
    said |= {("m.safetensors", "org/b"), ("m.safetensors", "gpt2")}
    said |= {("Hugging Face Hub API", word) for word in ("finetune", "quantized")}
    said.add(("README.md", relation or ""))
    if caller == "relates":
        said.add(("tests/_base_model_steps.py", "merge"))
    if tags == "tags-and-card":
        said.add(("README.md", "distill"))
    return said


def _says(record: cm.ConflictRecord) -> set[_Said]:
    """Each source of *record* with the value it is said to state."""
    said = set()
    for one in record.candidates:
        value = _named(one.claim.value or "")
        assert one.claim.source is not None
        said.add((one.claim.source.label, value))
        said |= {(other.source, value) for other in one.claim.agrees}
    return said


class _Case(NamedTuple):
    """The names of one case of the grid, and its steps."""

    tags: str
    card: str
    kit: str
    caller_last: bool
    steps: list[Step]


def _cases(file: str, caller: str) -> Iterator[_Case]:
    """The cases of *file* and *caller*."""
    # The weights are held against a declared base model.
    kits = _KITS if _FILES[file] else ["no-kit"]
    cards = ("no-card", *_CARDS)
    for tags, card, kit, last in itertools.product(_TAGS, cards, kits, (False, True)):
        then = [*_CALLER_STEPS[caller], *_card_step(card)]
        steps = [*_TAGS[tags], *_KITS[kit], *(reversed(then) if last else then)]
        yield _Case(tags, card, kit, last, steps)


def _relations_stated(case: _Case, file: str, caller: str) -> dict[str, set[str]]:
    """The relations the sources of *case* state of each base model."""
    stated: dict[str, set[str]] = {}
    if case.tags != "no-tags":
        stated["org/a"] = {"finetune", "quantized"}
    if case.tags == "tags-and-card":
        for base in _FILES[file]:
            stated.setdefault(base, set()).add("distill")
    bases, relation = _CARDS.get(case.card, ([], None))
    if relation is not None:
        for base in bases:
            stated.setdefault(base.lower(), set()).add(relation)
    if caller == "relates":
        for base in (_FILES[file] or [b.lower() for b in bases])[:1]:
            stated.setdefault(base, set()).add("merge")
    return stated


@pytest.mark.parametrize("file", _FILES)
@pytest.mark.parametrize("caller", _CALLER_STEPS)
def test_what_stands_is_what_is_linked(tmp_path: Path, file: str, caller: str) -> None:
    """And each source of a record states what the record says it does."""
    seen: Counter[str] = Counter()
    for case in _cases(file, caller):
        model = met(tmp_path, read_model(*_FILES[file]), *case.steps)
        linked = _linked(model)
        said = _really_states(file, case.tags, caller, case.card)
        stated = _relations_stated(case, file, caller)
        two = [base for base in linked if len(stated.get(base, ())) > 1]
        records = conflicts_of(model)
        fields = [record.field for record in records]
        assert fields.count("base_model_relation") == len(two), case[:4]
        for record in records:
            field = record.field
            seen[field] += 1
            assert not cm.conflict_problems(record), case[:4]
            assert _says(record) <= said, case[:4]
            stands: set[str] = set(linked)
            if field == "base_model_relation":
                note = record.candidates[0].claim.note or ""
                stands = linked[_named(note.rpartition(" ")[2])]
            assert _standing(record) == sorted(stands), case[:4]
    assert seen["base_model"], "no conflict met: the grid tests nothing"
    assert seen["base_model_relation"], "no conflict of relations met"
