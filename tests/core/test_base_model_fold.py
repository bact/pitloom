# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.base_model_fold: a model's statements folded
into its base models, in time linear in their count (a library caller's
list is not cut by a reader's cap).

See also: :mod:`tests.core.test_base_model_display` (the identity of one
statement) and tests/_linear_time.py (the measure).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_fold import fold_bases
from tests._linear_time import assert_linear_time

if TYPE_CHECKING:
    from pitloom.core.base_model_display import Statement

#: The time a run takes depends on the operating system's clock and
#: scheduler (tests/_linear_time.py): run on every OS.
pytestmark = pytest.mark.platform

_GPT2: Statement = ("Gpt2", BaseDetail(True))


@pytest.mark.parametrize(
    ("statements", "groups", "shared"),
    [
        ([], [], []),
        ([_GPT2, ("gpt2", None)], [((0, 1), 1)], []),
        ([("gpt2", None), _GPT2], [((0, 1), 0)], []),
        (
            [("Gpt2", BaseDetail(True, "v1")), ("Gpt2", BaseDetail(True, "v2"))]
            + [("gpt2", None)],
            [((0,), 0), ((1,), 1)],
            [(2, (0, 1))],
        ),
        ([("org/a", None), ("org/b", None)], [((0,), 0), ((1,), 1)], []),
        (
            [("org/a", None), ("org/b", None), ("org/a", None)],
            [((0, 2), 0), ((1,), 1)],
            [],
        ),
        (
            [("Gpt2", BaseDetail(True, "v1")), ("Gpt2", BaseDetail(True, "v2"))]
            + [("gpt2", None), ("gpt2", None)],
            [((0,), 0), ((1,), 1)],
            [(2, (0, 1)), (3, (0, 1))],
        ),
        # gguf-py takes a version's letter case from the id's spelling.
        (
            [
                ("Mistral 7B Instruct V0.2", BaseDetail(True, "V0.2", "Org")),
                ("Mistral 7b Instruct v0.2", BaseDetail(True, "v0.2", "Org")),
                ("org/mistral-7b-instruct-v0.2", None),
            ],
            [((0, 1, 2), 2)],
            [],
        ),
    ],
    ids=[
        "none",
        "display-first",
        "id-first",
        "two-releases",
        "two-models",
        "repeated",
        "repeated-shared",
        "version-case",
    ],
)
def test_statements_fold_into_base_models(
    statements: list[Statement],
    groups: list[tuple[tuple[int, ...], int]],
    shared: list[tuple[int, tuple[int, ...]]],
) -> None:
    """Each joins the one base model it names, led by the Hub id in either
    order; one that names several joins none."""
    fold = fold_bases(statements)
    assert [(g.members, g.lead) for g in fold.groups] == groups
    assert list(fold.shared) == shared


_PAGE_A, _PAGE_B, _PAGE_C = (
    f"https://huggingface.co/{o}/llama" for o in ("a", "b", "c")
)


@pytest.mark.parametrize(
    ("statements", "groups", "ties"),
    [
        (
            [("Llama", BaseDetail(True, url=_PAGE_A))]
            + [("Llama", BaseDetail(True, url=_PAGE_B)), ("Llama", BaseDetail(True))],
            [((0, 2), 0), ((1,), 1)],
            [(2, (0, 1))],
        ),
        (
            [("Llama", BaseDetail(True)), ("Llama", BaseDetail(True, url=_PAGE_B))]
            + [("Llama", BaseDetail(True, url=_PAGE_A)), ("Llama", BaseDetail(True))],
            [((0, 2, 3), 2), ((1,), 1)],
            [(0, (0, 1))],
        ),
        (
            [("Llama", BaseDetail(True, url=_PAGE_A)), ("Llama", BaseDetail(True))],
            [((0, 1), 0)],
            [],
        ),
        (
            [("Llama", BaseDetail(True, url=_PAGE_A))]
            + [("Llama", BaseDetail(True, "v1", url=_PAGE_B))]
            + [("Llama", BaseDetail(True))],
            [((0, 2), 0), ((1,), 1)],
            [],
        ),
        # The other page names two releases: no base model of its own.
        (
            [("Llama", BaseDetail(True, url=_PAGE_A))]
            + [("Llama", BaseDetail(True, url=_PAGE_B)), ("Llama", BaseDetail(True))]
            + [("Llama", BaseDetail(True, v, url=_PAGE_B)) for v in ("v1", "v2")],
            [((0, 2), 0), ((3,), 3), ((4,), 4)],
            [],
        ),
        # Its own page, the one it joins, names two releases: the shared
        # line says it, no tie (the base model it joined is none).
        (
            [("Llama", BaseDetail(True)), ("Llama", BaseDetail(True, url=_PAGE_A))]
            + [("Llama", BaseDetail(True, url=_PAGE_B))]
            + [("Llama", BaseDetail(True, url=_PAGE_C))]
            + [("Llama", BaseDetail(True, v, url=_PAGE_A)) for v in ("v1", "v2")],
            [((2,), 2), ((3,), 3), ((4,), 4), ((5,), 5)],
            [],
        ),
    ],
    ids=[
        "tie",
        "tie-repeated",
        "one-page",
        "other-detail",
        "page-shared",
        "own-shared",
    ],
)
def test_a_statement_of_no_page_naming_several_pages_is_a_tie(
    statements: list[Statement],
    groups: list[tuple[tuple[int, ...], int]],
    ties: list[tuple[int, tuple[int, ...]]],
) -> None:
    """Owner ruling R-07: it joins the page its sort order reaches first
    (whatever the order given), and is reported once, the first of a
    repeated run; one page, or pages of another detail, are no tie."""
    fold = fold_bases(statements)
    assert [(g.members, g.lead) for g in fold.groups] == groups
    assert list(fold.ties) == ties


@pytest.mark.parametrize(
    ("third", "located", "locus"),
    [
        (("Mistral", BaseDetail(True, url=_PAGE_A)), 2, frozenset({"a/llama"})),
        (("mistral", None), 2, frozenset({"mistral"})),
        (("Mistral", BaseDetail(True)), None, None),
    ],
    ids=["display-url", "card-id", "no-locator"],
)
def test_a_shared_statement_s_locator_is_kept_on_each_release(
    third: Statement, located: int | None, locus: frozenset[str] | None
) -> None:
    """Owner ruling R-07: a statement naming two releases adds no base
    model, and each release whose lead states no locator takes its
    locator, and its page."""
    releases = [("Mistral", BaseDetail(True, v)) for v in ("v1", "v2")]
    fold = fold_bases([*releases, third])
    assert list(fold.shared) == [(2, (0, 1))]
    assert [g.located for g in fold.groups] == [located, located]
    assert [g.identity.locus for g in fold.groups] == [locus, locus]


_META = ("Llama", BaseDetail(True, None, "Meta", "https://e.org/other/llama"))


@pytest.mark.parametrize(
    ("others", "located", "unkept"),
    [
        ([("meta/llama", None), _META], 2, [(3, 2)]),
        ([_META, ("meta/llama", None)], 3, [(2, 3)]),
        ([("meta/llama", None), ("Meta/Llama", None)], 3, []),
        ([_META], 2, []),
    ],
    ids=["hub-id-first", "hub-id-last", "one-page", "one"],
)
def test_a_shared_locator_not_taken_is_said(
    others: list[Statement], located: int, unkept: list[tuple[int, int]]
) -> None:
    """Of two statements naming both releases at different pages, the one
    :func:`~pitloom.core.base_model_fold.lead_index` ranks first gives
    their locator (a Hub id), the other's is on none (*unkept*, with the
    one taken); one page spelt twice leaves none out."""
    releases = [("Llama", BaseDetail(True, v, "Meta")) for v in ("v1", "v2")]
    fold = fold_bases([*releases, *others])
    assert [g.located for g in fold.groups] == [located, located]
    assert list(fold.unkept) == unkept


def test_a_locator_another_base_model_is_at_is_not_unkept() -> None:
    """A statement naming two base models whose locator one of them is at
    (its own lead's) is not said as on none, though the other takes
    another statement's."""
    meta, page_a = (f"https://huggingface.co/{o}/llama" for o in ("meta", "a"))
    fold = fold_bases(
        [
            ("Llama 2", BaseDetail(True, None, "Meta", meta)),
            ("Llama", BaseDetail(True, "v1", "A", page_a)),
            ("Llama 2", BaseDetail(True, url=meta)),
            ("Llama 2", BaseDetail(True, "v1")),
            ("Llama 2", BaseDetail(True, url=page_a)),
        ]
    )
    assert list(fold.shared) == [(2, (0, 2)), (4, (1, 2))]
    assert [g.located for g in fold.groups] == [None, None, 4]
    assert not fold.unkept


#: What each word of a text states, by case: one statement, or several.
_EACH: dict[str, Callable[[str], list[Statement]]] = {
    # Each another model.
    "distinct": lambda word: [(word, None)],
    # One Hub id, and a display name of it, repeated as they are (the word
    # is left out on purpose: every statement repeats one of the two).
    "repeated": lambda word: [("org/a", None), ("Gpt2", BaseDetail(True))],
    # Two releases and a name that names both (the second pass's shared).
    "releases": lambda word: [
        (word, BaseDetail(True, "v1")),
        (word, BaseDetail(True, "v2")),
        (word, BaseDetail(True)),
    ],
    # Many releases of one name: each in a bucket of its own.
    "many-releases": lambda word: [("Llama", BaseDetail(True, word))],
    # Pages of one name, each its own model (no two pages join).
    "many-pages": lambda word: [
        ("Llama", BaseDetail(True, url=f"https://huggingface.co/{word}/m"))
    ],
    # Pages of one name and a name of no page that names each (a tie).
    "tie": lambda word: [
        ("Llama", BaseDetail(True, url=f"https://huggingface.co/{word}/m")),
        ("Llama", BaseDetail(True)),
    ],
    # Two releases and a name with a locator that names both.
    "located": lambda word: [
        (word, BaseDetail(True, "v1")),
        (word, BaseDetail(True, "v2")),
        (word, BaseDetail(True, url=f"https://huggingface.co/o/{word}")),
    ],
    # A release, and statements of it that leave out more (the second
    # pass's joins).
    "partial": lambda word: [
        (word, BaseDetail(True, "v1", "O")),
        (word, BaseDetail(True, "v1")),
        (word, BaseDetail(True)),
    ],
}


def _words(size: int) -> str:
    """Words of *size* characters or so, each its own."""
    return " ".join(f"m{i}" for i in range(size // 7))


@pytest.mark.parametrize("case", sorted(_EACH))
def test_a_long_list_of_base_models_folds_in_linear_time(case: str) -> None:
    """Sixty-four (or sixteen) times the statements take about as many
    times as long; comparing every two would take that factor squared."""

    def fold(text: str) -> None:
        statements = [s for word in text.split() for s in _EACH[case](word)]
        assert fold_bases(statements).groups

    assert_linear_time(fold, _words, 20_000)
