# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences the words of a text name
(:mod:`pitloom.extract._license_words`)."""

from __future__ import annotations

import functools
import time
from pathlib import Path
from typing import Any

import pytest
from licenseid import LicenseDetector

from pitloom.extract import _license_relation, _license_text_match, _license_words
from pitloom.extract._license_declared import tells_another_licence
from pitloom.extract._license_resolve import (
    clear_resolution_cache,
    shared_resolution,
)
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_words import _names, listed_in


def _read(text: str) -> LicenseStatement:
    found = read_statement(text, StatementSource("license"))
    assert found is not None
    return found


@pytest.fixture(name="no_database")
def _no_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = functools.partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    monkeypatch.setattr(_license_text_match, "LicenseDetector", real)


@pytest.mark.parametrize(
    ("text", "operands"),
    [
        ("MIT or BSD", ["MIT", "BSD"]),
        ("(MIT OR )", ["MIT", ""]),
        ("OR MIT", ["", "MIT"]),
        ("MIT OR OR BSD", ["MIT", "", "BSD"]),
        ("MIT and/or BSD", ["MIT", "BSD"]),
        ("GPLv3 or (at your option) any later version", ["GPLv3"]),
        ("MIT", ["MIT"]),
        ("Android", ["Android"]),
    ],
)
def test_what_a_broken_expression_joins(text: str, operands: list[str]) -> None:
    assert _license_words.operands_of(text) == operands


@pytest.mark.usefixtures("no_database")
@pytest.mark.parametrize(
    ("text", "licence", "named"),
    [
        ("BSD", "BSD License", True),
        ("Apache License, Version 2.0", "Apache Software License", True),
        ("The License", "BSD License", False),
        ("GPL", "BSD License", False),
        ("GPL", "GNU General Public License v3 (GPLv3)", True),
        ("GPL v2", "GNU General Public License v3 (GPLv3)", False),
        ("MIT/X11", "MIT License", True),
        ("X11", "MIT License", False),
        ("either MIT", "MIT License", True),
        ("Dual", "MIT License", False),
    ],
)
def test_the_words_of_a_name_with_no_database(
    text: str, licence: str, named: bool
) -> None:
    assert _license_words.names_licence_of(text, _read(licence)) is named


@pytest.mark.usefixtures("no_database")
@pytest.mark.parametrize(
    ("text", "joins"),
    [
        ("MIT or BSD", True),
        ("MIT or BSD or ISC", True),
        ("MIT or Zlib", False),
        ("MIT BSD", False),
    ],
)
def test_the_licences_a_text_joins_with_no_database(text: str, joins: bool) -> None:
    listed = [_read("MIT License"), _read("BSD License")]
    assert _license_words.joins_licences(_read(text), listed) is joins


def test_the_names_are_those_of_the_list_as_it_is(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A list rebuilt in the process is read again; one unchanged is not."""
    detector = LicenseDetector()
    rows = detector.db.get_all_names_and_ids()
    monkeypatch.setattr(_license_words, "_last_names", [])
    first = _names(detector)
    assert _names(detector) is first
    more = [*rows, {"license_id": "ZZTOP-1.0", "name": "Z", "is_deprecated": False}]
    monkeypatch.setattr(detector.db, "get_all_names_and_ids", lambda: more)
    assert "ZZTOP" not in first.capitals
    assert "ZZTOP" in _names(detector).capitals


def test_the_terms_are_forgotten_with_the_resolutions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The terms of an expression are resolved once, until the resolutions
    are forgotten."""
    asked: list[str] = []

    def resolution(expression: str) -> Any:
        asked.append(expression)
        return shared_resolution(expression)

    monkeypatch.setattr(_license_relation, "shared_resolution", resolution)
    clear_resolution_cache()
    statement = _read("MIT OR ISC")
    counts = []
    for forget in (False, False, True):
        if forget:
            clear_resolution_cache()
        asked.clear()
        assert len(_license_relation.each_term(statement)) == 2
        counts.append(len(asked))
    assert counts[1] < counts[0] == counts[2]


@pytest.mark.parametrize(
    ("declared", "another"), [("GPL", False), ("GPL-3.0-only", True)]
)
def test_an_exception_is_more_than_an_expression_only(
    declared: str, another: bool
) -> None:
    """``GPL`` has no expression, so nothing to say that it lacks one."""
    words = _read("GPL with a linking exception")
    assert tells_another_licence(words, [_read(declared)]) is another


def test_a_long_word_takes_no_long_time() -> None:
    """One word as long as a licence text may be, where a URL is looked for."""
    started = time.monotonic()
    assert not list(listed_in("x" * 200_000))
    assert time.monotonic() - started < 5
