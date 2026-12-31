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
from tests.extract.license_statement_rows import TEXT, comparison, detector_of, row
from tests.extract.license_statement_rows import filled_run as _filled
from tests.extract.license_statement_rows import text_run as _run

# Files, and the state of one: run on every operating system.
pytestmark = pytest.mark.platform

_COPYRIGHT = "copyright c year copyright holders"


@pytest.mark.parametrize(
    ("run", "changed"),
    [
        (_run("free of charge", "for a small fee"), True),
        (_run("", "never"), True),
        (_run("not", ""), True),
        # beside the terms, or where the template lets words be left out
        (_run("", "never", place="before"), False),
        (_run("", "never", place="after"), False),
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
        (_run("", "and associated documentation"), False),
        (_run("", "and documentation"), False),
        (_run("", "of the software as well as documentation"), False),
        (_run("software", "and documentation"), True),
        # articles and plurals
        (_run("", "the"), False),
        (_run("", "or"), True),
        (_run("this copy", "the copies"), True),
        (_run("this copy", "a copys"), False),
        (_run("rights", "right"), False),
        (_run("copy", "copyx"), True),
        (_run("2", "2s"), True),
        # British and American endings
        (_run("sublicense", "sublicence"), False),
        (_run("recognized", "recognised"), False),
        (_run("sublicense", "sublicensee"), True),
        (_run("recognized", "recognise"), True),
        (_run("recognizes recognize", "recognises recognise"), False),
        (_run("recognizing organization", "recognising organisation"), False),
        (_run("the copy", "copy one"), True),
    ],
)
def test_words_among_the_terms(run: TextRun, changed: bool) -> None:
    assert is_changed_run(run) is changed


_FRANKLIN = "51 franklin street fifth floor"
_FSF = "https www fsf org licenses"
_MASS_AVENUE = "675 massachusetts avenue cambridge ma 02139"


@pytest.mark.parametrize(
    ("run", "changed"),
    [
        (_run(_FRANKLIN, "59 temple place suite 330"), False),
        (_run("02110 1301", "02111 1307"), False),
        (_run("street", "st"), False),
        (_run(_FRANKLIN, _MASS_AVENUE), False),
        (_run(_FRANKLIN, "675 mass ave cambridge"), False),
        (_run(_FRANKLIN, "31 milk street 960789 boston"), False),
        (_run("usa", ""), False),
        # added, only as a whole address
        (_run("", "usa"), True),
        (_run("", "boston massachusetts usa"), True),
        (_run("", "60 floor"), True),
        (_run("", _MASS_AVENUE), False),
        # words an address shares with a term
        (_run("51", "59"), True),
        (_run("place", ""), True),
        (_run(_FRANKLIN, "59 temple place or for a fee"), True),
        (_run("for a fee", "suite 330"), True),
        # a link
        (_run("", "https://example.org/a"), False),
        (_run("", "http://example.org/a"), False),
        (_run("", "(https://example.org/a),"), False),
        (_run("", "[https://example.org/a]"), False),
        (_run("https example com", "https://example.org/a"), False),
        (_run("http example net a", "https://example.org/a"), False),
        (_run("https is free of charge", "https://example.org/a"), True),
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
        (_run("b", "2"), True),
        (_run("b c", "d"), True),
        (_run("", "_"), False),
        # years: added, not another
        (_run("", "1999 2024"), False),
        (_run("", "2019 1"), True),
        (_run("", "1850"), True),
        (_run("2007", "2024"), True),
    ],
)
def test_a_matter_of_form_is_no_change(run: TextRun, changed: bool) -> None:
    assert is_changed_run(run) is changed


def _above(text: str | None, **fields: object) -> TextRun:
    more = {"place": "before", "copyright": True, "file_text": text}
    return _run("", text or "x", **{**more, **fields})


def _notice(text: str, **fields: object) -> TextRun:
    return _filled(_COPYRIGHT, text, **{"copyright": True, "accepted": True, **fields})


@pytest.mark.parametrize(
    ("run", "changed"),
    [
        (_filled("holders", "Acme for a fee", accepted=True), True),
        (_filled("holders use", "Acme use", accepted=True), False),
        # words a template's own text may hold
        (_filled("holders", "Acme Limited may not", accepted=True), False),
        (_filled("holders", "Acme Limited", accepted=False, open=True), True),
        (_filled("holders never", "Acme never", accepted=False, open=True), False),
        (_filled("holders", "Acme may", accepted=False, open=True), True),
        (_filled("holders", "Acme not", accepted=False, open=True), True),
        (_filled("holders", "Acme non", accepted=False, open=True), True),
        # too many words for a name, where the template does not take them
        (_filled("one", "x " * 13, accepted=False, open=True), False),
        (_filled("one", "x " * 14, accepted=False, open=True), True),
        (_filled("one", "x " * 14, accepted=True), False),
        # a place for the template's own few words only
        (_filled("software", "materials", accepted=True, open=False), False),
        (_filled("software", "software in object form", accepted=False), True),
        # a copyright notice: a word of a name
        (_notice("Copyright May 2025 Agent Paid Ltd"), False),
        (_filled("isc copyright year owner", "2025 Agent Paid", accepted=True), False),
        (_filled("isc copyright year owner", "2025 Ann, not", accepted=True), True),
        # the holder's name in a clause, where ``may not`` stands beside it
        (_filled("the copyright holder", "Ann may not", accepted=True), False),
        (_notice("Copyright 2025 Ann. Not for production"), True),
        (_notice("Copyright 2025 Ann. For non production use"), True),
        (_notice("Copyright 2025 Acme Paid Licence Required"), True),
        (_notice("Copyright 2025 Acme Commercial Use"), True),
        # and one given apart, above the terms
        (_above("Copyright (c) 2025 Ann, for students only"), True),
        (_above("(c) Ann, not for sale"), True),
        (_above("2025 Ann, no use"), True),
        (_above("Copyright \xa9 Ann, no use"), True),
        (_above("Copyright (c) 2025 Ann except where noted"), False),
        (_above("Copyright (c) 2025 Ann"), False),
        (_above("Copyright (c) 2025 Ann unless otherwise noted"), False),
        (_above("copyright protection is not available"), False),
        (_above(None, file_words="c 2025 ann only"), False),
        (_above("Copyright (c) 2025 Ann, no use", place="after"), False),
        (_above("Copyright (c) 2025 Ann, no use", copyright=False), False),
        (_notice("Copyright (c) 2025 Agent Paid Ltd"), False),
        (_notice("Copyright (c) 2025 AT&T-1 \tPrice"), False),
        (_notice("Copyright (c) 2025 J. Price"), False),
        (_notice("Copyright (c) 2025 Agent Paid Sale Ltd"), True),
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


@pytest.mark.parametrize(
    "word",
    "charge charges commercial commercially cost except fee fees forbidden must "
    "never no noncommercial noncommercially nor only paid pay permission permit "
    "permitted price prohibit prohibited rental resale resell restricted sale sell "
    "shall sold unless".split(),
)
def test_each_word_of_limit_counts_where_a_name_may_stand(word: str) -> None:
    assert is_changed_run(_filled("holders", f"Acme {word}", accepted=True))


@pytest.mark.parametrize("word", "days purpose purposes use uses within".split())
@pytest.mark.parametrize("taken", [True, False])
def test_a_word_of_use_counts_but_with_one_capital(word: str, taken: bool) -> None:
    """Not in a holder's name, nor in a copyright notice, where it may be one's."""

    def is_changed(name: str, **fields: object) -> bool:
        return is_changed_run(_filled("x", name, accepted=taken, open=True, **fields))

    assert is_changed(f"Acme {word}")
    assert is_changed(f"Acme {word}", file_text=None)
    assert not is_changed(f"Acme {word.capitalize()}")
    assert is_changed(f"ACADEMIC {word.upper()}")
    assert is_changed(f"Acme _{word}_")
    assert is_changed(f"Acme {word.capitalize()} (for {word})")
    assert not is_changed(f"THE {word.capitalize()} AUTHORS")
    assert not is_changed_run(_notice(f"Copyright 2025 Acme {word}"))


@pytest.mark.parametrize("word", ["Charge", "Commercial", "Cost", "Fee", "Pay"])
@pytest.mark.parametrize("last", ["Permit", "Price", "Resale", "Sale", "Sell"])
def test_a_word_of_limit_may_be_a_name(word: str, last: str) -> None:
    assert not is_changed_run(_notice(f"Copyright 2025 Ann {word}"))
    assert not is_changed_run(_notice(f"Copyright 2025 Ann {last}"))


def _detector(text: str, words: str | None, licence: str = "") -> LicenseDetector:
    """One that finds *words* of *text* in place of *licence*."""
    detector = detector_of([row("MIT")])
    start = text.index(words) if words else 5
    run = _run(licence, words or "", start=start, end=start + len(words or ""))
    runs = [_run("", "the"), run, _run("", "later")]
    cast("Any", detector).compare.return_value = comparison(runs)
    return detector


@pytest.mark.parametrize(
    ("text", "words", "shown"),
    [
        ("to use, for\n # a fee, now", "for\n # a fee", "for # a fee"),
        ("fee now", "fee", "fee"),
        ("now fee;", "fee;", "fee"),
        # the rest of the words at both ends
        ("see https://h.org/ab now", "org", "https://h.org/ab"),
        # a credential anywhere: none of the words
        ("see https://u:pw@h.org/a for a fee", "for a fee", ""),
        ("for https://h.org/?token=\nhunter2SECRET fee", "fee", ""),
        ("for https://user: hunter2SECRET@h.org\n\n a fee", "fee", ""),
        ("for Authorization:\n # Basic hunter2SECRET fee", "fee", ""),
        ("for https://h.org/?access_\n# token=hunter2SECRET fee", "fee", ""),
        ("for https:// user:hunter2SECRET@h.org a fee", "fee", ""),
        ("for https://h.org/?code=a&code_verifier = hunter2SECRET fee", "fee", ""),
    ],
    ids=[
        "lines",
        "start",
        "end",
        "whole-word",
        "secret",
        "two-lines",
        "spaced",
        "comment",
        "wrapped",
        "one",
        "beside",
    ],
)
def test_the_first_words_that_differ_are_given_as_written(
    text: str, words: str, shown: str
) -> None:
    found = word_check(_detector(text, words, "free"), text, "MIT")
    assert found[:2] == ("free", shown) and found.is_changed


def test_the_words_about_a_limit_in_a_name_are_shown() -> None:
    names = "Ann Lee, " * 12
    text = f"(c) 2025 {names}and others; commercial use costs a fee, {names}"
    detector: Any = detector_of([row("MIT")])
    run: dict[str, Any] = {**_notice(text, start=0, end=len(text))}
    detector.compare.return_value = comparison([run])
    assert word_check(detector, text, "MIT")[:2] == (
        None,
        "Ann Lee, and others; commercial use costs a fee, Ann",
    )
    # the text about it only as far as the words of the difference go
    text = "Ann Lee (c) 2025 Ann, no use and more"
    run.update(start=8, end=28, file_text=text[8:28], file_words="c 2025 ann no use")
    assert word_check(detector, text, "MIT").file == "(c) 2025 Ann, no use"
    # too many words for a name, none of them a limit
    text = "y y " + "word " * 30
    run.update(start=4, end=len(text), file_text=text[4:], file_words=text[4:])
    run.update(accepted=False, copyright=False, open=True)
    assert word_check(detector, text, "MIT")[:2] == (_COPYRIGHT, text[4:].strip())


def test_words_that_are_missing_or_have_no_place() -> None:
    # two: "not", and the "later" that is always added
    found = word_check(_detector("a b", None, "not"), "a b", "MIT")
    assert (found[:2], found.size) == (("not", None), 2)
    detector = _detector("a b", "b", "not")
    runs = [_run("not", "b", start=None, end=None, file_text=None)]
    cast("Any", detector).compare.return_value = comparison(runs)
    assert word_check(detector, "a b", "MIT")[:2] == ("not", "")


@pytest.fixture(name="read")
def _read_fixture(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Any]:
    """Reads the text of a file with one detector, its answers kept."""
    (tmp_path / "db").write_bytes(b"one")
    # pylint: disable-next=protected-access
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


def test_a_text_is_matched_and_compared_once_with_its_own_id(read: Any) -> None:
    detector: Any = detector_of([row("GPL-2.0-only", variant_stated=False)])
    assert [read(detector).outcome for _ in range(3)] == [ID] * 3
    detector.detect.assert_called_once_with(TEXT)
    detector.compare.assert_called_once_with(TEXT, "GPL-2.0-only")
    read(detector, TEXT + "more")
    assert (detector.detect.call_count, detector.compare.call_count) == (2, 2)
    detector.detect.return_value = [row("MIT")]
    read(detector, TEXT + "else")
    detector.compare.assert_called_with(TEXT + "else", "MIT")


def test_a_guessed_variant_is_not_named(read: Any) -> None:
    detector: Any = detector_of([row("GPL-2.0-only", variant_stated=False)])
    runs = [_run("not", "")]
    detector.compare.return_value = comparison(runs)
    found = read(detector)
    assert (found.outcome, found.candidates) == (NEAR_MISS, ("GPL-2.0",))


@pytest.mark.parametrize(
    "match",
    [
        row("MIT", exact=True),
        row("MIT", method="name"),
        row("MIT", similarity=None, texts=None),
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
    detector.compare.return_value = comparison(None, status)
    found = read(detector)
    assert (found.outcome, found.expression) == (ID, "MIT")
    assert found.words == WordCheck(problem=status)


def test_a_text_too_long_for_its_spaces_is_compared_without_them(read: Any) -> None:
    detector: Any = detector_of([row("MIT")])
    short = TEXT + "a b\nc\n\nd for a fee e"
    at = short.index("for")
    run = _run("free", "for a fee", start=at, end=at + 9)
    detector.compare.side_effect = lambda text, _: (
        comparison([run]) if text == short else comparison(None, "too long")
    )
    found = read(detector, TEXT + "a \t b\n c \n \n\n d for  a fee" + " " * 9 + "e")
    assert found.outcome == NEAR_MISS
    assert found.words[:2] == ("free", "for a fee")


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


_COMMENTS = {
    "roff": '.\\" {}',
    "rst": ".. {}",
    "html": "<!-- {}",
    "colons": ":: {}",
    "pascal": "(* {}",
    "bullet": "\N{BULLET} {}",
    "rem": "REM {}",
    "m4": "dnl {}",
    "two": "REM * {}",
    "glued": "#{}",
    "glued-roff": '.\\"{}',
    "c": "/* {}   */",
    "c-glued": "/* {}*/",
    "html-lines": "<!-- {} -->",
    "box": "* {}  *",
    "goes-on": "{}\\",
    "break": "{}<br>",
    "break-in-c": "/* {}<BR />*/",
    "strings": '"{}\\n",',
    "slashes": "//{}//",
    "stars": "/* {}**/ \\",
    "table": "|{}|",
}
_PARTED = {
    "header": ("for Authorization: Basic", "hunter2SECRET fee"),
    "host": ("for https://user:hunter2SECRET", "@h.org fee"),
    "name": ("for https://h.org/?access_", "token=hunter2SECRET fee"),
    "value": ("for https://h.org/?token", "=hunter2SECRET fee"),
}


@pytest.mark.parametrize("sign", _COMMENTS.values(), ids=_COMMENTS)
@pytest.mark.parametrize("parted", _PARTED.values(), ids=_PARTED)
def test_a_credential_parted_by_any_comment_sign_is_not_shown(
    sign: str, parted: tuple[str, str]
) -> None:
    lines = ["Permission is granted", *parted, "", "to any person"]
    text = "\n".join(map(sign.format, lines))
    found = word_check(_detector(text, "fee", "free"), text, "MIT")
    assert found[:2] == ("free", "")


@pytest.mark.parametrize("sign", _COMMENTS.values(), ids=_COMMENTS)
def test_the_words_of_a_commented_text_are_shown(sign: str) -> None:
    lines = ["Permission is granted", "for a fee now", "", "to any person"]
    text = "\n".join(map(sign.format, lines))
    found = word_check(_detector(text, "a fee", "free"), text, "MIT")
    assert found[:2] == ("free", "a fee")


@pytest.mark.parametrize(("more", "shown"), [(0, "fee"), (1, "")])
def test_the_words_of_a_very_long_text_are_not_shown(more: int, shown: str) -> None:
    text = "a fee ".ljust(50_000 + more, "b")
    found = word_check(_detector(text, "fee", "free"), text, "MIT")
    assert found[:2] == ("free", shown)
