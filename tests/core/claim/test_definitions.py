# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every word of every registry of the claim model has a definition of one
sentence (release gate RG-N3), and the user page of the terms says the same.

See also: :mod:`tests.test_docs_provenance_terms` (the rows of the page).
"""

from __future__ import annotations

import re

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.definitions import DEFINITIONS
from tests._docs_scan import REPO_ROOT

pytestmark = pytest.mark.platform  # it reads a page

#: Every vocabulary but the technique registry and the stand-ins, whose
#: entries define themselves.
_REGISTRIES: dict[str, tuple[str, ...]] = {
    **{k: v for k, v in cm.VOCABULARIES.items() if k != "stand-in-technique"},
    "reason-class": cm.REASON_CLASSES,
}
#: The end of one sentence followed by the start of another.
_BREAK = re.compile(r"[.!?][\"')]?\s+[\"'`(]*[A-Z]")


def test_each_word_of_each_registry_has_a_definition_and_no_other() -> None:
    assert {k: set(v) for k, v in DEFINITIONS.items()} == {
        k: set(v) for k, v in _REGISTRIES.items()
    }


def test_a_definition_is_one_sentence() -> None:
    for vocabulary, words in DEFINITIONS.items():
        for word, text in words.items():
            assert text == text.strip() and text.endswith("."), (vocabulary, word)
            assert not _BREAK.search(text), (vocabulary, word)
            assert text.isascii() and "\n" not in text, (vocabulary, word)


def test_a_definition_says_something_and_no_two_say_the_same() -> None:
    texts = [text for words in DEFINITIONS.values() for text in words.values()]
    texts += [technique.definition for technique in cm.TECHNIQUES]
    assert [text for text in texts if len(text.split()) < 3] == []
    assert sorted({text for text in texts if texts.count(text) > 1}) == []


def test_a_technique_has_a_definition_of_one_sentence() -> None:
    assert len(cm.TECHNIQUES) > 30
    for technique in cm.TECHNIQUES:
        text = technique.definition
        assert text.strip(), technique.name
        assert not _BREAK.search(text), technique.name


def test_the_terms_page_starts_a_row_with_the_definition() -> None:
    """One wording, not two that drift apart."""
    page = REPO_ROOT / "docs" / "metadata-provenance-terms.md"
    by_heading = {
        "`Kind`": "source-kind",
        "`Asserter`": "asserter",
        "`Method`": "method-class",
        "`Basis`": "basis",
        "`Outcome`": "outcome",
        "`Reason-Class`": "reason-class",
        "`Change`": "change-kind",
    }
    parts = re.split(r"^## (.+)\n", page.read_text(encoding="utf-8"), flags=re.M)
    sections = dict(zip(parts[1::2], parts[2::2], strict=True))
    seen = 0
    for heading, vocabulary in by_heading.items():
        for line in sections[heading].splitlines():
            if not line.startswith("| `"):
                continue
            word, meaning = (cell.strip() for cell in line.split("|")[1:3])
            plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", meaning)
            wanted = DEFINITIONS[vocabulary][word.strip("`")]
            assert plain.startswith(wanted), (vocabulary, word)
            seen += 1
    assert seen == sum(len(DEFINITIONS[v]) for v in by_heading.values())
