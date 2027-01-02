# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence text is matched once, however many files hold it.

See also: :mod:`tests.extract.test_license_detect` (what a match says).
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from licenseid import LicenseDetector

from pitloom.extract import _license_text_match, _license_texts_held
from pitloom.extract._license_texts_held import KEPT_ANSWERS, whole_texts
from tests._other_thread import TableReadTwice

pytestmark = pytest.mark.platform  # a database file, by its path and times


@pytest.fixture(autouse=True)
def _nothing_kept(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(_license_texts_held, "_kept", type(_license_texts_held._kept)())
    yield


# pylint: disable-next=too-few-public-methods
class _Detector:
    """Answers ``texts`` with *answer*, and counts the texts it is asked of."""

    def __init__(self, database: object, answer: list[str] | None) -> None:
        self.db = SimpleNamespace(db_path=database)
        self.answer = answer
        self.asked: list[str] = []

    def texts(self, text: str) -> list[str] | None:
        self.asked.append(text)
        return None if self.answer is None else list(self.answer)


def _ask(detector: _Detector, text: str) -> list[str] | None:
    return whole_texts(cast(LicenseDetector, detector), text)


@pytest.fixture(name="database")
def _database(tmp_path: Path) -> Path:
    path = tmp_path / "licenses.db"
    path.write_bytes(b"one")
    return path


@pytest.mark.parametrize("answer", [["MIT", "0BSD"], [], None])
def test_a_text_is_asked_of_once(database: Path, answer: list[str] | None) -> None:
    detector = _Detector(database, answer)
    first = _ask(detector, "same")
    assert first == answer
    if first is not None:
        first.append("changed by a caller")
    assert _ask(detector, "same") == (None if answer is None else answer)
    assert _ask(_Detector(str(database), ["no"]), "same") != ["no"]
    _ask(detector, "other")
    assert detector.asked == ["same", "other"]


def test_a_database_replaced_is_asked_again(database: Path) -> None:
    detector = _Detector(database, ["MIT"])
    _ask(detector, "same")
    database.write_bytes(b"longer")
    _ask(detector, "same")
    stamp = database.stat().st_mtime_ns + 10**9
    os.utime(database, ns=(stamp, stamp))
    _ask(detector, "same")
    assert len(detector.asked) == 3


@pytest.mark.parametrize("missing", [None, 5, "no/such.db", "nul\0name"])
def test_no_database_file_keeps_nothing(missing: object) -> None:
    detector = _Detector(missing, ["MIT"])
    assert _ask(detector, "same") == _ask(detector, "same") == ["MIT"]
    assert len(detector.asked) == 2


def test_the_answer_used_longest_ago_goes_first(database: Path) -> None:
    detector = _Detector(database, None)
    for number in range(KEPT_ANSWERS):
        _ask(detector, str(number))
    _ask(detector, "0")
    _ask(detector, "new")
    assert len(_license_texts_held._kept) == KEPT_ANSWERS
    del detector.asked[:]
    _ask(detector, "0")
    _ask(detector, "1")
    assert detector.asked == ["1"]


def test_the_detector_keeps_its_answers_too(monkeypatch: pytest.MonkeyPatch) -> None:
    made: list[dict[str, Any]] = []

    def build(**settings: Any) -> object:
        made.append(settings)
        return object()

    monkeypatch.setattr(_license_text_match, "LicenseDetector", build)
    _license_text_match._get_detector()
    assert made == [{"keep_answers": KEPT_ANSWERS}]


def test_an_answer_another_thread_drops_is_still_given(
    database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer used longest ago is asked for as another thread's new one
    takes its place."""
    kept = TableReadTwice()
    monkeypatch.setattr(_license_texts_held, "_kept", kept)
    monkeypatch.setattr(_license_texts_held, "KEPT_ANSWERS", 1)
    detector = _Detector(database, ["MIT"])
    _ask(detector, "first")
    kept.let_in(lambda: _ask(detector, "second"))
    assert _ask(detector, "first") == ["MIT"]
    assert kept.others() == ["MIT"]
    assert detector.asked == ["first", "second"]
    assert len(kept) == 1
