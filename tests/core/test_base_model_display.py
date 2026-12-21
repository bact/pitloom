# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.base_model_display: the one identity every route
compares a stated base model by (its keys, version and organization), the
fold of a model's statements into its base models, and the name and
locator of one.

See also: :mod:`tests.core.test_base_model_key` (the keys of a text) and
:mod:`tests.assemble.test_ai_base_models_routes` (every route, compared).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import (
    BaseDetail,
    BaseIdentity,
    fold_bases,
    joined_identity,
    same_base,
    statement_key,
)
from pitloom.core.base_models import model_bases

if TYPE_CHECKING:
    from pitloom.core.base_model_display import Statement

_A = frozenset({"a"})


@pytest.mark.parametrize(
    ("first", "second", "same"),
    [
        (BaseIdentity(_A), BaseIdentity(_A, "v1", "O"), True),
        (BaseIdentity(_A, "v1"), BaseIdentity(_A, "v1"), True),
        (BaseIdentity(_A, "v1"), BaseIdentity(_A, "v2"), False),
        (BaseIdentity(_A, None, "O"), BaseIdentity(_A, None, "P"), False),
        (BaseIdentity(_A, "v1", "O"), BaseIdentity(_A, "v1", "P"), False),
        (BaseIdentity(_A, "v1"), BaseIdentity(_A, None, "O"), True),
        (BaseIdentity(_A), BaseIdentity(frozenset({"b"})), False),
        (BaseIdentity(_A, None, "Meta"), BaseIdentity(_A, None, "META"), True),
        (BaseIdentity(_A, "V1"), BaseIdentity(_A, "v1"), False),
        (BaseIdentity(_A, None, "\u212a"), BaseIdentity(_A, None, "k"), False),
    ],
    ids=[
        "unknown",
        "same-version",
        "two-versions",
        "two-organizations",
        "organization-only",
        "each-one",
        "no-key",
        "organization-case",
        "version-case",
        "organization-not-ascii",
    ],
)
def test_two_identities_name_one_model(
    first: BaseIdentity, second: BaseIdentity, same: bool
) -> None:
    """A version or organization left out is unknown, in either order."""
    assert same_base(first, second) is same
    # pylint: disable-next=arguments-out-of-order
    assert same_base(second, first) is same


@pytest.mark.parametrize(
    ("display", "card", "same"),
    [
        ("Gpt2", "gpt2", True),
        ("GPT2", "gpt2", True),  # gguf-py's name for the id GPT2
        ("Gpt2", "GPT2", True),
        ("gpt2", "gpt2", False),  # no spelling of the id gives it
        ("GPT2", "https://huggingface.co/gpt2", True),
        ("\u212aey", "key", False),  # the Kelvin sign is no K
        ("Gpt-2", "gpt-2", False),  # gguf-py writes no hyphen
    ],
    ids=["title", "upper", "card-upper", "lower", "url", "kelvin", "hyphen"],
)
def test_a_display_name_meets_each_spelling_of_its_id(
    display: str, card: str, same: bool
) -> None:
    """A one-part display name meets the card's Hub id in any ASCII letter
    case the Hub takes as that id, but only as gguf-py writes a name."""
    fold = fold_bases([(display, BaseDetail(True)), (card, None)])
    assert (len(fold.groups) == 1) is same


@pytest.mark.parametrize(
    ("organization", "card", "same"),
    [
        ("Microsoft", "MICROSOFT/PHI-2", True),
        ("MICROSOFT", "microsoft/phi-2", True),
        ("microsoft", "microsoft/phi-2", False),  # gguf-py writes no such owner
    ],
    ids=["title", "upper", "lower"],
)
def test_a_display_name_meets_its_owner_in_any_case(
    organization: str, card: str, same: bool
) -> None:
    display = ("Phi 2", BaseDetail(True, organization=organization))
    assert (len(fold_bases([display, (card, None)]).groups) == 1) is same


def test_a_joined_identity_keeps_what_either_states() -> None:
    joined = joined_identity(
        BaseIdentity(_A, None, "O"), BaseIdentity(frozenset({"b"}), "v1")
    )
    assert joined == BaseIdentity(frozenset({"a", "b"}), "v1", "O")
    assert joined_identity(BaseIdentity(_A, "v1"), BaseIdentity(_A, "v2")).version == (
        "v1"
    )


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
    ],
    ids=["none", "display-first", "id-first", "two-releases", "two-models"],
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


@pytest.mark.parametrize(
    ("text", "detail", "key"),
    [
        (
            "https://huggingface.co//data/m",
            BaseDetail(False, repo=True),
            ("https://huggingface.co//data/m", None),
        ),
        (
            "https://huggingface.co/datasets/o/d",
            BaseDetail(False, repo=True),
            ("https://huggingface.co/datasets/o/d", None),
        ),
        (
            "https://huggingface.co/org/m",
            BaseDetail(False, repo=True),
            ("org/m", "https://huggingface.co/org/m"),
        ),
        (
            "https://github.com/org/m",
            BaseDetail(False, repo=True),
            ("https://github.com/org/m", "https://github.com/org/m"),
        ),
        (
            "https://huggingface.co/datasets/o/d",
            None,
            (
                "https://huggingface.co/datasets/o/d",
                "https://huggingface.co/datasets/o/d",
            ),
        ),
        (
            "https://huggingface.co/datasets/x",
            BaseDetail(False),
            ("https://huggingface.co/datasets/x", "https://huggingface.co/datasets/x"),
        ),
        (
            "https://huggingface.co/org/m/tree/v1",
            BaseDetail(False, repo=True),
            ("org/m@v1", "https://huggingface.co/org/m/tree/v1"),
        ),
        ("Gpt2", BaseDetail(True), ("Gpt2", None)),
        ("Gpt2", BaseDetail(True, url="https://e.org/g"), ("Gpt2", "https://e.org/g")),
    ],
    ids=[
        "repo-url-of-a-path",
        "repo-url-of-a-dataset",
        "repo-url-of-a-model",
        "repo-url-elsewhere",
        "card-url",
        "url-on-the-hub",
        "repo-url-at-a-revision",
        "display",
        "display-url",
    ],
)
def test_the_name_and_locator_of_a_statement(
    text: str, detail: BaseDetail | None, key: tuple[str, str | None]
) -> None:
    """A ``repo_url`` on a Hub host that names no Hub model is no page of
    the model: no locator; a ``url`` entry's, or a ``repo_url`` at a
    revision of a model, keeps its own."""
    assert statement_key(text, detail) == key


def test_a_model_s_bases_leave_out_a_blank_and_its_own() -> None:
    model = AiModelMetadata(
        name="org/m",
        base_models=[" ", "Org/M", " org/a ", "Org/A"],
        base_model_details={1: BaseDetail(True)},
    )
    bases = model_bases(model, "org/m")
    assert bases.own == [1]
    assert bases.stated == [(2, ("org/a", None)), (3, ("Org/A", None))]
    assert [g.members for g in bases.fold.groups] == [(0, 1)]
