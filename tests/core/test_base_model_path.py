# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.base_model_path: a card's local path and the
GGUF entry llama.cpp's gguf-py writes from it (owner ruling R-03).

See also: :mod:`tests.core.test_base_model_fold` (the fold that joins
them) and :mod:`tests.assemble.test_ai_base_models_routes` (every route).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_fold import fold_bases
from pitloom.core.base_model_path import (
    WrittenEntry,
    fold_paths,
    is_local_path,
    written_entry,
)

if TYPE_CHECKING:
    from pitloom.core.base_model_display import Statement

_HUB = "https://huggingface.co"

#: Card texts of each branch of gguf-py's transform.
_TEXTS = [
    "./m",
    "/data/m",
    "../org/m",
    "~/x/y",
    "data/m",
    "a b",
    "./m-v1.0",
    "m",
    "/",
    f"{_HUB}/org/m-v1",
    f"{_HUB}//data/m",
    "https://e.org/x",
    "ssh://h/x",
    "m/",
    "//m",
    "~/m",
    ".hidden/m",
    "./M",
    "./\u00fcn\u00ef",
    "./--",
    "./ m",
    " ./m",
    "./m ",
    ".\\m",
    "..\\org\\m",
    "C:/x/m",
    "C:\\x\\m",
    "~user/m",
    "file:///x/m",
    "\\\\srv\\share\\m",
]


def _as_read(entry: dict[str, str]) -> WrittenEntry:
    """A gguf-py entry as the GGUF reader reads it: a blank value none."""
    return WrittenEntry(
        *((entry.get(k) or "").strip() or None for k in WrittenEntry._fields)
    )


def test_the_entry_gguf_py_writes_from_a_card_text() -> None:
    """Drift guard: the transform is gguf-py's own, on every branch."""
    metadata = pytest.importorskip("gguf.metadata")
    card = {"base_model": list(_TEXTS)}
    written = metadata.Metadata.apply_metadata_heuristic(
        metadata.Metadata(), model_card=card
    ).base_models
    assert [written_entry(text) for text in _TEXTS] == [_as_read(e) for e in written]


@pytest.mark.parametrize(
    ("text", "entry"),
    [
        ("./m", ("M", None, None)),
        ("/data/m", ("Data/M", None, f"{_HUB}//data/m")),
        ("../org/m", ("Org/M", None, None)),
        ("data/m", ("M", "Data", f"{_HUB}/data/m")),
    ],
)
def test_the_entries_the_ruling_names(text: str, entry: tuple[str | None, ...]) -> None:
    assert written_entry(text) == WrittenEntry(*entry)


@pytest.mark.parametrize(
    ("text", "path"),
    [
        ("./m", True),
        ("../org/m", True),
        ("/data/m", True),
        ("~/m", True),
        ("data/m", False),
        ("m", False),
        (".m", False),
        (f"{_HUB}/m", False),
        ("/", True),
        (".\\m", True),
        ("..\\org\\m", True),
        ("C:/x/m", True),
        ("c:\\m", True),
        ("~user/m", True),
        ("~user\\m", True),
        ("file:///x/m", True),
        ("FILE:x/m", True),
        ("\\\\srv\\share\\m", True),
        ("\\m", True),
        ("org/model", False),
        (f"{_HUB}/org/model", False),
        ("D:m", False),
        (".hidden/m", False),
    ],
)
def test_a_local_path(text: str, path: bool) -> None:
    assert is_local_path(text) is path


def _display(
    name: str, organization: str | None = None, repo: str | None = None
) -> Statement:
    detail = BaseDetail(True, None, organization, repo=repo is not None, repo_url=repo)
    return (name, detail)


@pytest.mark.parametrize(
    ("statements", "joined", "apart"),
    [
        ([("./m", None), _display("M")], {0, 1}, {}),
        ([("../m", None), _display("M")], {0, 1}, {}),
        (
            [("/data/m", None), _display("Data/M", None, f"{_HUB}//data/m")],
            {0, 1},
            {},
        ),
        # Not exactly the entry: a name in another case, an organisation
        # or a repo_url gguf-py does not write from it.
        ([("./m", None), _display("m")], set(), {0: None}),
        ([("./m", None), _display("M", "Org")], set(), {0: None}),
        ([("/data/m", None), _display("Data/M")], set(), {0: None}),
        # Another card text gives the same entry: none joins.
        ([("./m", None), ("../m", None), _display("M")], set(), {0: 1, 1: 0}),
        ([("./m", None), ("m", None), _display("M")], set(), {0: 1}),
        # No GGUF entry: nothing to join, nothing said.
        ([("./m", None), ("org/a", None)], set(), {}),
        # A GGUF entry at a Hub page, no display name: none a path gives.
        (
            [("./m", None), ("org/m", BaseDetail(False, None, "Org", repo=True))],
            set(),
            {0: None},
        ),
        # A display name and no path.
        ([("m", None), _display("M")], set(), {}),
    ],
    ids=[
        "dot",
        "dot-dot",
        "absolute",
        "name-case",
        "organization",
        "repo-url",
        "two-paths",
        "path-and-id",
        "no-entry",
        "hub-entry",
        "no-path",
    ],
)
def test_a_path_joins_the_entry_written_from_it_alone(
    statements: list[Statement], joined: set[int], apart: dict[int, int | None]
) -> None:
    found = fold_paths(statements)
    assert set(found.keys) == joined
    assert len(set(found.keys.values())) <= 1
    assert found.apart == apart


@pytest.mark.parametrize(
    ("raw", "name", "joined"),
    [(" ./m", "./M", True), (" ./m", "M", False), ("./m", "M", True)],
    ids=["spaced", "spaced-stripped-entry", "plain"],
)
def test_the_entry_is_written_from_the_text_as_stated(
    raw: str, name: str, joined: bool
) -> None:
    """``gguf-py`` does not strip a card's text: `` ./m`` gives ``./M``, so
    only that entry is the one written from it."""
    statements = [(raw.strip(), None), _display(name)]
    found = fold_paths(statements, [raw, name])
    assert bool(found.keys) is joined
    assert fold_bases(statements, [raw, name]).groups[0].members == (
        (0, 1) if joined else (0,)
    )


def test_the_fold_joins_a_path_and_its_entry_in_either_order() -> None:
    for statements in ([("./m", None), _display("M")], [_display("M"), ("./m", None)]):
        fold = fold_bases(statements)
        assert [g.members for g in fold.groups] == [(0, 1)]
        assert not fold.apart


def test_a_path_whose_entry_is_two_releases_stays_apart() -> None:
    """Owner ruling R-03 (2026-12-21): a path joins an entry only when
    ``gguf-py``'s transform of it is exactly one GGUF entry (repeats of one
    statement are one); two releases are two, so it stays a base model of
    its own, their count said."""
    releases: list[Statement] = [
        ("M", BaseDetail(True, version)) for version in ("v1", "v2")
    ]
    fold = fold_bases([*releases, ("./m", None)])
    assert [g.members for g in fold.groups] == [(0,), (1,), (2,)]
    assert not fold.shared
    assert list(fold.apart) == [(2, None)]
    assert list(fold.several) == [(2, 2)]
    repeated = fold_bases([releases[0], releases[0], ("./m", None)])
    assert [g.members for g in repeated.groups] == [(0, 1, 2)]
    assert not repeated.several
