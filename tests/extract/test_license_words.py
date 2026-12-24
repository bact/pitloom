# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences the words of a text name
(:mod:`pitloom.extract._license_words`)."""

from __future__ import annotations

import functools
from pathlib import Path

import pytest
from licenseid import LicenseDetector

from pitloom.extract import _license_relation, _license_text_match, _license_words
from pitloom.extract._license_resolve import clear_resolution_cache
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)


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


@pytest.mark.parametrize(
    ("text", "known", "unknown"),
    [("(MIT AND (", True, True), ("MIT OR Foo", False, True), ("MIT", False, False)],
)
def test_an_operand_that_is_missing_needs_no_database(
    text: str, known: bool, unknown: bool, request: pytest.FixtureRequest
) -> None:
    """*known*: told with no database; *unknown*: with one."""
    assert _license_words.has_unknown_operand(_read(text)) is unknown
    request.getfixturevalue("no_database")
    _license_text_match._get_detector.cache_clear()
    assert _license_words.has_unknown_operand(_read(text)) is known


@pytest.mark.usefixtures("no_database")
@pytest.mark.parametrize(
    ("text", "licence", "named"),
    [
        ("BSD", "BSD License", True),
        ("Apache License, Version 2.0", "Apache Software License", True),
        ("The License", "BSD License", False),
        ("GPL", "BSD License", False),
    ],
)
def test_the_words_of_a_name_with_no_database(
    text: str, licence: str, named: bool
) -> None:
    assert _license_words.names_licence_of(text, _read(licence)) is named


def test_the_names_are_those_of_the_list_as_it_is(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A list rebuilt in the process is read again; one unchanged is not."""
    detector = _license_text_match._get_detector()
    rows = detector.db.get_all_names_and_ids()
    monkeypatch.setattr(_license_words, "_last_names", [])
    first = _license_words._names(detector)
    assert _license_words._names(detector) is first
    more = [*rows, {"license_id": "ZZTOP-1.0", "name": "Z", "is_deprecated": False}]
    monkeypatch.setattr(detector.db, "get_all_names_and_ids", lambda: more)
    assert "ZZTOP" not in first.capitals
    assert "ZZTOP" in _license_words._names(detector).capitals


def test_the_terms_are_forgotten_with_the_resolutions() -> None:
    _license_relation.each_term(_read("MIT OR ISC"))
    assert _license_relation._terms_read.cache_info().currsize
    clear_resolution_cache()
    assert not _license_relation._terms_read.cache_info().currsize
