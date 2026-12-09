# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One segment set in a claim string after it was written
(:mod:`pitloom.core.claim.text_edit`): the ``Container`` of its source and
``cut`` in its ``Change``, every other segment kept byte for byte.

See also: tests/core/test_ai_metadata.py (a cut name),
tests/extract/scanner/test_scanner_source_name.py (a file in a wheel).
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.text_edit import contained_claim_text, cut_claim_text

_SOURCE = cm.SourceRef(label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT, location="k")
_READ = cm.Claim(field="f", source=_SOURCE, asserter=cm.ORIGINATOR, basis=cm.DECLARED)
_TAIL = " | Asserter: originator | Basis: declared"
_HEAD = "Source: m.gguf | Kind: artifact-content | Location: k"


def _text(
    source: cm.SourceRef = _SOURCE,
    change: cm.ChangeSteps | None = None,
    note: str | None = None,
) -> cm.ClaimText:
    claim = dataclasses.replace(_READ, source=source, change=change, note=note)
    return cm.claim_text(claim)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (_text(), f"{_HEAD} | Container: w.whl{_TAIL}"),
        (
            _text(source=cm.SourceRef(label="m.gguf", container="old.whl")),
            f"Source: m.gguf | Container: w.whl{_TAIL}",
        ),
        (
            _text(source=cm.SourceRef(label="m.gguf")),
            f"Source: m.gguf | Container: w.whl{_TAIL}",
        ),
    ],
    ids=["inserted", "replaced", "no-location"],
)
def test_the_container_is_set_in_its_place(text: cm.ClaimText, expected: str) -> None:
    held = contained_claim_text(text, "m.gguf", "w.whl")
    assert held == expected and isinstance(held, cm.ClaimText)
    assert not cm.parse_claim_string(held, field="f").problems


@pytest.mark.parametrize(
    "text",
    [
        _text(source=cm.SourceRef(label="n.gguf", kind=cm.KIND_ARTIFACT_CONTENT)),
        cm.ClaimText("Source: m.gguf | Bogus: x"),
    ],
    ids=["another-source", "does-not-read"],
)
def test_a_text_of_another_source_or_that_does_not_read_is_kept(
    text: cm.ClaimText,
) -> None:
    assert contained_claim_text(text, "m.gguf", "w.whl") is text


def test_a_text_that_does_not_read_is_not_cut() -> None:
    text = cm.ClaimText("Source: m.gguf | Bogus: x")
    assert cut_claim_text(text) is text


@pytest.mark.parametrize(
    ("facets", "expected"),
    [
        ({}, f"{_HEAD}{_TAIL} | Change: cut"),
        (
            {"change": cm.ChangeSteps(kinds=(cm.CHANGE_SPLIT,))},
            f"{_HEAD}{_TAIL} | Change: split, cut",
        ),
        ({"note": "n"}, f"{_HEAD}{_TAIL} | Change: cut | Note: n"),
    ],
    ids=["appended", "after-a-step", "before-a-later-key"],
)
def test_cut_is_the_last_step_of_the_change(
    facets: dict[str, Any], expected: str
) -> None:
    cut = cut_claim_text(_text(**facets))
    assert cut == expected and isinstance(cut, cm.ClaimText)
    assert not cm.parse_claim_string(cut, field="f").problems


def test_a_text_already_cut_is_kept() -> None:
    text = _text(change=cm.ChangeSteps(kinds=(cm.CHANGE_CUT,)))
    assert cut_claim_text(text) is text


def test_a_numbered_key_is_placed_by_its_stem() -> None:
    """``Resolution-1`` stands after ``Change``: a container goes before it."""
    text = cm.ClaimText(f"{_HEAD}{_TAIL} | Resolution-1: r")
    assert contained_claim_text(text, "m.gguf", "w.whl") == (
        f"{_HEAD} | Container: w.whl{_TAIL} | Resolution-1: r"
    )
