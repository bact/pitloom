# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file in HTML, whose words LicenseID gives no place for: what is added
in a part that may be left out is looked for in its plain text.

See also: test_license_changed_words_optional.py (the same in a plain text).
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest
from licenseid import LicenseDetector, get_default_db_path
from licenseid.comparetypes import TextComparison
from licenseid.errors import InvalidInputError

from pitloom.extract._license_changed_words import WordCheck, word_check
from pitloom.extract._license_closest import Part, if_closest
from pitloom.extract._license_html_text import parseable, plain_text
from pitloom.extract._license_statement import (
    NEAR_MISS,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_texts_held import checked_words
from tests._root_licence import MIT_TEXT

pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).parents[1] / "fixtures" / "license-texts"
_NUMPY = (_TEXTS / "numpy-2.5.5-LICENSE").read_text(encoding="utf-8")
_GPL = "GPL-3.0-only"
_MIT = MIT_TEXT.decode()
_TEXT = {
    _GPL: _NUMPY[_NUMPY.index("GNU GENERAL PUBLIC LICENSE") :],
    "Apache-2.0": (_TEXTS / "types-setuptools-84.2.0.20261122-LICENSE")
    .read_text(encoding="utf-8")
    .split("= = = = =")[1],
    "MIT": _MIT,
}


def test_the_words_of_a_cdata_section() -> None:
    assert "for students only" in plain_text("<p>a</p><![CDATA[for students only]]>b")


@pytest.mark.parametrize(
    ("page", "text"),
    [
        ("<p>a</p><p>b <b>c</b>d<br/>e</p>", "a b cd e"),
        ("a <i>b</i>, &lt;c&gt; &amp; d", "a b, <c> & d"),
        ("<script>x</script>a<style>y</style>b", "a b"),
        ("a <for students only> b", "a for students only b"),
        ("a <https://acme.example/x> b", "a https://acme.example/x b"),
        ("a<!-- not for sale -->b", "a not for sale b"),
        ("a<?for students only>b", "a for students only b"),
        ("a <script async src='use.js'></script>b", "a script async b"),
        ("a <b title='for use'>b</b>", "a b"),
        ("a < b <c", "a < b <c"),
        ("<p>a</p> <for students only", "a <for students only"),
    ],
)
def test_plain_text(page: str, text: str) -> None:
    assert " ".join(plain_text(page).split()) == text


@pytest.fixture(name="detector", scope="module")
def _detector() -> LicenseDetector:
    if not Path(get_default_db_path()).exists():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    return LicenseDetector()


_TAG = "<h1>Foo</h1>\n\n{}"
_PAGE = "<html><body><pre>{}</pre></body></html>"


def _page(page: str, text: str) -> str:
    return page.format(html.escape(text))


@pytest.mark.parametrize("page", [_TAG, _PAGE], ids=["tag", "page"])
@pytest.mark.parametrize(
    ("words", "is_changed"),
    [
        ("for non-commercial use only", True),
        ("Only people of Acme may use it.", True),
        ("For students only.", True),
        ("", False),
        ("Example", False),
    ],
)
@pytest.mark.parametrize("licence", ["Apache-2.0", _GPL])
def test_a_limit_added_in_an_html_file(
    detector: LicenseDetector, licence: str, page: str, words: str, is_changed: bool
) -> None:
    text = _TEXT[licence]
    place = re.search(
        "Licensed under the|This program is distributed in the hope", text
    )
    assert place is not None
    text = f"{text[: place.start()]}{words} {text[place.start() :]}"
    found = word_check(detector, _page(page, text), licence)
    assert found.is_changed is is_changed
    assert (found.file, found.place) == ("" if is_changed else None, None)


@pytest.mark.parametrize("licence", ["Apache-2.0", _GPL, "MIT"])
def test_words_below_the_licence_on_a_page(
    detector: LicenseDetector, licence: str
) -> None:
    """They are of no part of it, as in a plain text."""
    text = _TEXT[licence]
    page = f"{_page(_TAG, text)}\n<ul><li>Commercial use</li><li>Private use</li></ul>"
    page += "<p>The Acme name may not be used without permission.</p>"
    assert not word_check(detector, page, licence).is_changed


def test_harmless_words_in_the_notice_of_a_page(detector: LicenseDetector) -> None:
    text = re.sub(
        r"<one line to give[^>]*>", "Foo, a tool for use in servers", _TEXT[_GPL]
    )
    assert "Foo, a tool" in text
    page = _page(_PAGE, text)
    assert not word_check(detector, page, _GPL).is_changed


def test_a_changed_term_of_a_page_counts_as_it_is(detector: LicenseDetector) -> None:
    text = _MIT.replace("free of charge", "for a small fee")
    assert word_check(detector, _page(_PAGE, text), "MIT").licence == "free of charge"


@pytest.mark.parametrize("gives", [None, InvalidInputError("text", "empty")])
def test_a_page_whose_plain_text_cannot_be_compared(
    monkeypatch: pytest.MonkeyPatch, detector: LicenseDetector, gives: object
) -> None:
    """What the page itself gave stands."""
    compare = detector.compare
    asked: list[str] = []

    def answer(text: str, licence: str) -> TextComparison:
        asked.append(text)
        if len(asked) == 1:
            return compare(text, licence)
        if isinstance(gives, Exception):
            raise gives
        return {**compare(text, licence), "runs": None}

    monkeypatch.setattr(detector, "compare", answer)
    assert not word_check(detector, _page(_PAGE, _MIT), "MIT").is_changed
    assert len(asked) == 2


@pytest.mark.parametrize(
    ("limit", "expression", "outcome"),
    [("", "MIT", "id"), ("for students only,", None, NEAR_MISS)],
)
def test_a_character_number_of_too_many_digits(
    limit: str, expression: str | None, outcome: str
) -> None:
    """A parser of HTML raises on it: the file is read as one without it is."""
    text = MIT_TEXT.decode().replace("to deal", f"{limit} to deal", 1)
    number = f"&#{'1' * 5000};"
    page = f"<p>{text}</p><p>{number}</p>"
    assert len(parseable(page)) == len(page)
    assert parseable("&#169; &#x41;") == "&#169; &#x41;"
    assert "1" * 5000 in plain_text(page)
    for given in (page, f"{text}\n\n{number}\n"):
        found = read_statement(given, StatementSource("LICENSE", "LICENSE"))
        assert found is not None
        assert (found.expression, found.outcome) == (expression, outcome)


def test_the_closest_licence_beside_a_number_of_too_many_digits() -> None:
    changed = MIT_TEXT.decode().replace("to deal", "to play", 1)
    text = f"<p>{changed}</p><p>&#{'1' * 5000};</p>"

    def closest(detector: LicenseDetector) -> WordCheck | None:
        words = checked_words(detector, text, "MIT")
        return if_closest(detector, Part(text, len(text)), "MIT", words)

    found = ask_detector(closest, declared=True)
    assert found is not None and found.is_changed
