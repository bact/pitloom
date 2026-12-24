# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The table of how a list of licences is read, and what reading one gives.

See also: tests/assemble/test_licence_list_readers.py (each reader follows
its row), tests/test_licence_list_lint.py (no reader joins on its own).
"""

from __future__ import annotations

import importlib
from dataclasses import replace
from datetime import date
from urllib.parse import urlsplit

import pytest

from pitloom.core.licence_list import (
    AND,
    FIRST,
    LIST_READINGS,
    NOT_READ,
    ONE,
    OR,
    PLANNED,
    READ,
    SEPARATE,
    UNSTATED,
    ListReading,
    Reading,
    read_list,
)

_ROW = LIST_READINGS["citation-cff"]
_ROWS = pytest.mark.parametrize("row", LIST_READINGS.values(), ids=LIST_READINGS)

#: The hosts of the specifications a row may link to: each format's own.
_HOSTS = frozenset(
    {
        "cran.r-project.org",
        "doc.rust-lang.org",
        "docs.conda.io",
        "docs.mlcommons.org",
        "docs.npmjs.com",
        "getcomposer.org",
        "github.com",
        "go.dev",
        "huggingface.co",
        "maven.apache.org",
        "packaging.python.org",
        "peps.python.org",
        "python-poetry.org",
        "reuse.software",
        "schema.org",
        "setuptools.pypa.io",
        "spdx.github.io",
        "www.debian.org",
    }
)


@_ROWS
def test_a_row_is_complete(row: ListReading) -> None:
    """A reading other than the format's own is somebody's decision, a link
    is to a known publisher, and a format with none says so in words."""
    assert (row.applied == row.reading) == (row.ruling is None)
    assert row.by_specification == (row.ruling is None)
    assert row.kind and row.source and row.field and row.spec.title
    date.fromisoformat(row.spec.read)
    if row.spec.url is None:
        assert row.spec.words.startswith("There is no official specification")
        assert row.spec.version is None
    else:
        url = urlsplit(row.spec.url)
        assert (url.scheme, url.hostname in _HOSTS) == ("https", True)
    if row.reading in (AND, OR, ONE) and row.status != READ:
        assert row.spec.words


@_ROWS
def test_a_row_names_its_reader(row: ListReading) -> None:
    assert row.status in (READ, NOT_READ, PLANNED)
    assert (row.status == READ) == (row.reader is not None)
    if row.reader is not None:
        module, _, name = row.reader.rpartition(".")
        assert callable(getattr(importlib.import_module(module), name))


@pytest.mark.parametrize(
    ("applied", "items", "statements", "joined"),
    [
        (OR, ["MIT", "Apache-2.0", "MIT"], ("MIT", "Apache-2.0"), "MIT OR Apache-2.0"),
        (AND, ["MIT", "ISC"], ("MIT", "ISC"), "MIT AND ISC"),
        (OR, ["MIT", "MIT"], ("MIT",), "MIT"),
        (OR, [], (), None),
        (SEPARATE, ["MIT", "ISC"], ("MIT", "ISC"), None),
        (UNSTATED, ["MIT", "ISC"], ("MIT", "ISC"), None),
        (UNSTATED, ["MIT"], ("MIT",), "MIT"),
        (UNSTATED, [], (), None),
        (FIRST, ["MIT", "ISC"], ("MIT",), "MIT"),
        (ONE, ["MIT", "ISC"], ("MIT", "ISC"), None),
    ],
)
def test_reading_a_list(
    applied: Reading, items: list[str], statements: tuple[str, ...], joined: str | None
) -> None:
    listed = replace(_ROW, applied=applied).read(iter(items))
    assert (listed.statements, listed.joined) == (statements, joined)


def test_an_item_that_is_an_expression_keeps_its_own_terms() -> None:
    items = ["MIT OR ISC", "MIT", "GPL-2.0-only WITH Classpath-exception-2.0"]
    row = replace(_ROW, applied=AND, item_expression=True)
    assert row.read(items).joined == f"(MIT OR ISC) AND MIT AND {items[2]}"
    # one item is that item
    assert row.read(items[:1]).joined == "MIT OR ISC"
    plain = replace(row, item_expression=False)
    assert plain.read(items[:2]).joined == "MIT OR ISC AND MIT"


@pytest.mark.parametrize(
    ("kind", "items", "assumed"),
    [
        ("trove-classifiers", ["MIT", "ISC"], True),
        ("trove-classifiers", ["MIT"], False),  # nothing to join
        ("citation-cff", ["MIT", "ISC"], False),  # the format's words
        ("codemeta-json", ["MIT", "ISC"], False),  # a choice, but none joined
    ],
)
def test_a_join_no_format_asks_for_is_assumed(
    kind: str, items: list[str], assumed: bool
) -> None:
    listed = read_list(kind, items)
    assert listed.row is LIST_READINGS[kind]
    assert listed.assumed is assumed


def test_an_unknown_kind_is_refused() -> None:
    with pytest.raises(KeyError):
        read_list("no-such-kind", ["MIT"])
