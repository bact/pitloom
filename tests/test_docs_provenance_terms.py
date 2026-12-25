# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift-guard: ``docs/metadata-provenance-terms.md`` lists every registered
key and word of a claim, one row each, in the order of the code.

A key or word added to, renamed in or removed from
:mod:`pitloom.core.claim` fails here until the page follows.

See also: :mod:`tests.test_docs_provenance_reasons` (the ``Reason`` table,
which this page links and does not copy) and :mod:`tests.test_docs_links`
(the links resolve).
"""

from __future__ import annotations

import re

import pytest

import pitloom.core.claim as cm
from tests._docs_scan import REPO_ROOT

_DOCS = REPO_ROOT / "docs"
_NAME = "metadata-provenance-terms.md"
_KEYS = "Keys of a claim"
_UNWRITTEN = "*Not written by Pitloom"
#: The rows with that mark. A writer of one takes it off here and on the
#: page.
_MARKED = {
    *("Budget", "Count", "Written", "Resolution", "Expansion", "Superseded"),
    *("linked-document", "session", "ai-agent", "lower-bound"),
    *("respelled", "expanded", "escaped"),
}
#: The words of each table of the page, by its heading.
_TABLES: dict[str, tuple[str, ...]] = {
    _KEYS: cm.KEY_ORDER,
    "`Kind`": cm.SOURCE_KINDS,
    "`Asserter`": cm.ASSERTERS,
    "`Method`": cm.METHOD_CLASSES,
    "`Basis`": cm.BASES,
    "`Outcome`": cm.OUTCOMES,
    "`Reason-Class`": cm.REASON_CLASSES,
    "`Change`": cm.CHANGE_KINDS,
}


def _sections() -> dict[str, str]:
    """The text under each ``##`` heading of the page, by heading."""
    text = (_DOCS / _NAME).read_text(encoding="utf-8")
    parts = re.split(r"^## (.+)\n", text, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def _rows(section: str) -> list[list[str]]:
    """The cells of each body row of the one table of *section*."""
    lines = [line for line in section.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in line.split("|")[1:-1]] for line in lines[2:]]


def test_the_page_has_these_tables_and_no_other() -> None:
    """A new table is added to the guard, too."""
    assert list(_sections()) == list(_TABLES)


@pytest.mark.parametrize("heading", _TABLES, ids=lambda h: h.strip("`"))
def test_every_registered_word_has_one_row(heading: str) -> None:
    """The first cells are the registered words, in the code's order; each
    row says something and links the page that says more, but for a word
    Pitloom does not write, which may have none (``-``)."""
    rows = _rows(_sections()[heading])
    assert [row[0] for row in rows] == [f"`{word}`" for word in _TABLES[heading]]
    for word, meaning, more in rows:
        assert meaning, word
        linked = re.search(r"\]\([^)]+\)", more) is not None
        assert linked or (more == "-" and _UNWRITTEN in meaning), word


def test_marked_words_are_the_known_ones() -> None:
    """No row gains or loses the mark unseen."""
    rows = [row for section in _sections().values() for row in _rows(section)]
    marked = {word.strip("`") for word, meaning, _ in rows if _UNWRITTEN in meaning}
    assert marked == _MARKED


def test_reserved_basis_is_named() -> None:
    """A reserved word is on the page, outside the table of usable ones."""
    text = _sections()["`Basis`"]
    assert cm.VOCABULARIES["basis-reserved"]
    for word in cm.VOCABULARIES["basis-reserved"]:
        assert f"`{word}`" in text


def test_page_is_in_the_nav_and_first_in_the_topic_list() -> None:
    """A reader finds the page from the site's menu and the main page."""
    nav = (REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert re.search(rf": {re.escape(_NAME)}$", nav, re.M)
    main = (_DOCS / "metadata-provenance.md").read_text(encoding="utf-8")
    topics = main.split("split by topic:", 1)[1]
    first = re.search(r"\]\(([^)#]+)", topics)
    assert first is not None
    assert first[1] == _NAME
