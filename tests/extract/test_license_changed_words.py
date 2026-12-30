# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rule on one difference in words between a text and its licence, a case on
each side of every bound; and how the answer is asked for, kept and shown.

See also: test_license_changed_words_texts.py (the rule on real texts) and
test_license_near_miss.py (the near miss made of it).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from licenseid import DatabaseNotReadyError, LicenseDetector
from licenseid.comparetypes import TextRun
from licenseid.errors import InvalidInputError

from pitloom.extract import _license_texts_held
from pitloom.extract._license_changed_words import (
    WordCheck,
    is_changed_run,
    word_check,
)
from pitloom.extract._license_statement import (
    ID,
    NEAR_MISS,
    NOTICE,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from tests.extract.license_statement_rows import TEXT, detector_of, row

_COPYRIGHT = "copyright c year copyright holders"


def _run(licence: str = "", file: str = "", **fields: object) -> TextRun:
    """A difference among the terms, unless *fields* say otherwise."""
    kind = "replaced" if licence and file else "missing" if licence else "added"
    found: dict[str, object] = {
        "kind": kind,
        "place": "inside",
        "start": 0,
        "end": len(file),
        "file_text": file,
        "file_words": file.lower() or None,
        "license_text": licence or None,
        "copyright": False,
        "accepted": None,
        "open": None,
    }
    return cast("TextRun", {**found, **fields})


def _filled(licence: str, file: str, **fields: object) -> TextRun:
    return _run(licence, file, kind="filled", place="variable", **fields)


@pytest.mark.parametrize(
    ("run", "changed"),
    [
        (_run("free of charge", "for a small fee"), True),
        (_run("", "never"), True),
        (_run("not", ""), True),
        # beside the terms, or where the template lets words be left out
        (_run("", "never", place="before"), False),
        (_run("", "never", place="after"), False),
        (_run("", "never", place="optional"), False),
        (_run("", "never", place="unknown"), False),
        (_run("not", "", kind="omitted"), False),
        # the same letters
        (_run("distribute", "dis tribute"), False),
        # numbers alone: missing, not added nor another
        (_run("2 1", ""), False),
        (_run("", "2"), True),
        (_run("30", "3"), True),
        (_run("2 years", ""), True),
        # phrases often added, never in place of others
        (_run("", "including the next paragraph"), False),
        (_run("software", "and documentation"), True),
        # articles and plurals
        (_run("", "the"), False),
        (_run("", "or"), True),
        (_run("this copy", "the copies"), True),
        (_run("this copy", "a copys"), False),
        (_run("rights", "right"), False),
        (_run("copy", "copyx"), True),
        (_run("2", "2s"), True),
        (_run("the copy", "copy one"), True),
    ],
)
def test_words_among_the_terms(run: TextRun, changed: bool) -> None:
    assert is_changed_run(run) is changed


_FRANKLIN = "51 franklin street fifth floor"
_FSF = "https www fsf org licenses"


@pytest.mark.parametrize(
    ("run", "changed"),
    [
        (_run(_FRANKLIN, "59 temple place suite 330"), False),
        (_run("02110 1301", "02111 1307"), False),
        (_run("street", "st"), False),
        (_run("usa", ""), False),
        (_run("", "usa"), False),
        # words an address shares with a term
        (_run("51", "59"), True),
        (_run("place", ""), True),
        (_run(_FRANKLIN, "59 temple place or for a fee"), True),
        (_run("for a fee", "suite 330"), True),
        # a link
        (_run("", "https://example.org/a"), False),
        (_run("", "<https://example.org/a>."), False),
        (_run("", "www.example.org"), False),
        (_run("", "example.org/a"), False),
        (_run(_FSF, "https://gnu.org/x"), False),
        (_run(_FSF, "59 temple place"), False),
        (_run(_FSF, ""), False),
        (_run("", "https://example.org/a for a fee"), True),
        (_run("", "example.org"), True),
        (_run("free of charge", "https://example.org/a"), True),
        (_run("", "https example org a", file_text=None), True),
        # one letter
        (_run("", "b"), False),
        (_run("i", ""), False),
        (_run("", "b c"), True),
        (_run("b", "c"), True),
        # years: added, not another
        (_run("", "2019 2024"), False),
        (_run("", "2019 1"), True),
        (_run("", "1850"), True),
        (_run("2007", "2024"), True),
    ],
)
def test_a_matter_of_form_is_no_change(run: TextRun, changed: bool) -> None:
    assert is_changed_run(run) is changed


def _notice(text: str, **fields: object) -> TextRun:
    return _filled(_COPYRIGHT, text, **{"copyright": True, "accepted": True, **fields})


@pytest.mark.parametrize(
    ("run", "changed"),
    [
        (_filled("holders", "Acme and others", accepted=True), False),
        (_filled("holders", "Acme for a fee", accepted=True), True),
        # words a template's own text may hold
        (_filled("holders", "Acme Limited may not", accepted=True), False),
        (_filled("holders", "Acme Limited", accepted=False), True),
        (_filled("holders never", "Acme never", accepted=False), False),
        # too many words for a name, where the template does not take them
        (_filled("one", "x " * 13, accepted=False), False),
        (_filled("one", "x " * 14, accepted=False), True),
        (_filled("one", "x " * 14, accepted=True), False),
        # a copyright notice: a word of a name
        (_notice("Copyright (c) 2025 Agent Paid Ltd"), False),
        (_notice("Copyright (c) 2025 Agent paid Ltd"), True),
        (_notice("Copyright (c) 2025 Agent. Paid use"), True),
        (_notice("Copyright (c) 2025 Agent Paid Ltd, paid use"), True),
        (_notice("Copyright (c) 2025 Agent Paid Ltd, no sale"), True),
        (_notice("Copyright (c) 2025 Students Only"), True),
        (_notice("copyright 2025 agent paid ltd", file_text=None), True),
        (_filled("holders", "Agent Paid Ltd", accepted=True), True),
        (_notice("(c) 2025 " + "Name " * 20, accepted=False), False),
    ],
)
def test_words_where_a_name_may_stand(run: TextRun, changed: bool) -> None:
    assert is_changed_run(run) is changed


def _detector(text: str, words: str | None, licence: str = "") -> LicenseDetector:
    """One that finds *words* of *text* in place of *licence*."""
    detector = detector_of([row("MIT")])
    start = text.index(words) if words else 5
    run = _run(licence, words or "", start=start, end=start + len(words or ""))
    runs = [_run("", "the"), run, _run("", "later")]
    cast("Any", detector).compare.return_value = {"status": "compared", "runs": runs}
    return detector


@pytest.mark.parametrize(
    ("text", "words", "shown"),
    [
        ("to use, for\n # a fee, now", "for\n # a fee", "for # a fee"),
        ("fee now", "fee", "fee"),
        ("now fee", "fee", "fee"),
        # the rest of the word, so that a password's user is seen
        ("see https://u:pw@h.org/a now", "pw", "https://u:pw@h.org/a"),
    ],
    ids=["lines", "start", "end", "url"],
)
def test_the_first_words_that_differ_are_given_as_written(
    text: str, words: str, shown: str
) -> None:
    found = word_check(_detector(text, words, "free"), text, "MIT")
    assert found == WordCheck("free", shown) and found.is_changed


def test_words_that_are_missing_or_have_no_place() -> None:
    assert word_check(_detector("a b", None, "not"), "a b", "MIT") == (
        "not",
        None,
        None,
    )
    detector = _detector("a b", "b", "not")
    runs = [_run("not", "b", start=None, end=None, file_text=None)]
    cast("Any", detector).compare.return_value = {"status": "compared", "runs": runs}
    assert word_check(detector, "a b", "MIT") == ("not", "", None)


@pytest.fixture(name="read")
def _read_fixture(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Any]:
    """Reads the text of a file with one detector, its answers kept."""
    (tmp_path / "db").write_bytes(b"one")
    monkeypatch.setattr(_license_texts_held, "_kept", type(_license_texts_held._kept)())

    def read(detector: Any, text: str = TEXT) -> LicenseStatement:
        detector.db = SimpleNamespace(db_path=tmp_path / "db")
        monkeypatch.setattr(
            "pitloom.extract._license_text_match._detector", lambda **_: detector
        )
        found = read_statement(text, StatementSource("LICENSE", "LICENSE"))
        assert found is not None
        return found

    yield read


def test_a_text_is_compared_once_with_its_own_id(read: Any) -> None:
    detector: Any = detector_of([row("GPL-2.0-only", variant_stated=False)])
    assert [read(detector).outcome for _ in range(3)] == [ID] * 3
    detector.compare.assert_called_once_with(TEXT, "GPL-2.0-only")
    read(detector, TEXT + "more")
    assert detector.compare.call_count == 2


@pytest.mark.parametrize(
    "match",
    [
        row("MIT", exact=True),
        row("MIT", method="name"),
        row("MIT", similarity=None),
        row("MIT", texts=None),
        row("MIT", similarity=1.0, coverage=0.1, texts=None),
    ],
    ids=["exact", "name", "offer", "not-whole", "notice"],
)
def test_nothing_else_is_compared(read: Any, match: Any) -> None:
    detector: Any = detector_of([match])
    found = read(detector)
    assert found.outcome in (ID, NEAR_MISS, NOTICE)
    assert found.words is None
    detector.compare.assert_not_called()


@pytest.mark.parametrize("status", ["too long", "limit reached", "not located"])
def test_a_text_that_is_not_compared_is_read_as_before(read: Any, status: str) -> None:
    detector: Any = detector_of([row("MIT")])
    detector.compare.return_value = {"status": status, "runs": None}
    found = read(detector)
    assert (found.outcome, found.expression) == (ID, "MIT")
    assert found.words == WordCheck(problem=status)


@pytest.mark.parametrize(
    ("error", "outcome"),
    [
        (InvalidInputError("not an id"), ID),
        (DatabaseNotReadyError("gone"), "not-read"),
    ],
    ids=["expression", "database"],
)
def test_an_expression_has_no_one_text(
    read: Any, error: Exception, outcome: str
) -> None:
    detector: Any = detector_of([row("Apache-2.0 WITH LLVM-exception")])
    detector.compare.side_effect = error
    found = read(detector)
    assert found.outcome == outcome
    assert found.words == (WordCheck(problem="no text") if outcome == ID else None)
