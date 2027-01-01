# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A word of limit that a licence file adds in a part which the licence lets be left
out: the ``how to apply`` after the terms of a GNU licence or of Apache-2.0.

See also: test_license_changed_words.py (the other bounds of the rule).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from licenseid import LicenseDetector, get_default_db_path
from licenseid.comparetypes import TextRun

from pitloom.extract._license_changed_words import is_changed_run, word_check
from pitloom.extract._license_optional_words import with_appendix, without_harmless
from pitloom.extract._license_statement import (
    ID,
    NEAR_MISS,
    StatementSource,
    read_statement,
)
from tests._root_licence import MIT_TEXT
from tests.extract.license_statement_rows import text_run

pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).parents[1] / "fixtures" / "license-texts"
_GPL2 = (_TEXTS / "pylint-4.1.1-LICENSE").read_text(encoding="utf-8")
_APACHE = (_TEXTS / "types-setuptools-84.2.0.20261122-LICENSE").read_text(
    encoding="utf-8"
)
_NUMPY = (_TEXTS / "numpy-2.5.5-LICENSE").read_text(encoding="utf-8")
_GNU = {
    "GPL-2.0-only": _GPL2,
    "GPL-3.0-only": _NUMPY[_NUMPY.index("GNU GENERAL PUBLIC LICENSE") :],
    "LGPL-2.1-only": (_TEXTS / "astroid-4.3.2-LICENSE").read_text(encoding="utf-8"),
}
_VERSION_WORDS = "affero any but general gnu lesser library not".split()
_LATER = "or at your option any later version"


def _run(licence: str, file: str, **fields: object) -> TextRun:
    return text_run(licence, file, **{"place": "optional", **fields})


@pytest.mark.parametrize(
    ("run", "changed"),
    [
        (_run("", "never"), True),
        (_run("your work", "commercial use forbidden"), True),
        (_run("", "academic use"), True),
        (_run("", "you may not copy it"), True),
        (_run("", "not for resellers"), True),
        # which version, beside more words
        (_run("", "only this program is distributed"), False),
        (_run("", "only by members"), True),
        (_run("", "only members may use it"), True),
        (_run("", "members only"), True),
        (_run("", "free software foundation only"), False),
        (_run("", "this and no later version this is"), False),
        (_run("", "general public license only this is"), False),
        (_run("", "version 2 1 only of it"), False),
        (_run("", "of the license only it is"), False),
        (_run("", "gplv2 only it is"), False),
        (_run("", "it is lgpl 2 1 only"), False),
        (_run("", "it is v2 only"), False),
        (_run("", "but no other version applies"), False),
        (_run("", "it has no other versions"), False),
        (_run("", "xgpl only it is"), True),
        (_run("", "personal license only"), True),
        (_run("", "evaluation version only"), True),
        (_run("", "it is under the license only"), False),
        # a sentence beside the notice
        (_run("", "it uses zlib you must have python 3"), False),
        (_run("", "you must not copy it"), True),
        (_run("", "you shall not copy it"), True),
        (_run("", "in no event shall acme be liable"), False),
        (_run("", "no commercial work"), True),
        (_run("", "authors bob price"), False),
        *((_run("", f"it is version 2 {word} only"), False) for word in _VERSION_WORDS),
        (_run("it may not", "you may not for"), False),
        (_run("", "version 2 only for research purposes"), True),
        (_run("", "version 2 only for students"), True),
        (_run("", "version 2 but not for companies"), True),
        (_run("", "version 2 only by members"), True),
        (_run("", "version 2 only to members"), True),
        (_run("", "it is agpl only"), False),
        (_run("", "it is for no later version"), False),
        (_run("", "it is for any version"), False),
        (_run("", "a purpose"), True),
        # a name is one in the line of the holder only
        (_run("", "see agent paid", file_text="See Agent Paid"), True),
        (_run("", "personal purposes"), True),
        (_run("", "you may not license it"), True),
        # no limit, or another's word
        (_run("an idea", "a brief idea"), False),
        (_run("", "acme limited"), False),
        (_run("", "acme does not waive it"), False),
        (_run("", "may contain"), False),
        (_run("", "unless required by law"), False),
        (_run("", "except as stated"), False),
        (_run("for no fee", "for a fee"), False),
        # taken away
        (_run("only", ""), False),
        (_run("only", "", kind="omitted"), False),
        # a notice keeps its own rule
        (_run("", "copyright 2024 acme only", copyright=True), False),
        # which versions may be used
        (_run(_LATER, "only"), False),
        (_run("or at your option any", "and no"), False),
        (_run("", "only"), False),
        (_run(_LATER, "for noncommercial use only"), True),
        # elsewhere than in an optional part
        (_run("", "never", place="after"), False),
    ],
)
def test_a_word_of_limit_in_an_optional_part(run: TextRun, changed: bool) -> None:
    assert is_changed_run(run) is changed


@pytest.fixture(name="detector", scope="module")
def _detector() -> LicenseDetector:
    if not Path(get_default_db_path()).exists():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    return LicenseDetector()


def _with(text: str, pattern: str, words: str) -> str:
    found, count = re.subn(pattern, lambda _: words, text, count=1)
    assert count == 1
    return found


_VERSIONS = r"either\s+version\s+2\s+of\s+the\s+License,\s+or\s+[^.]+\."


@pytest.mark.parametrize(
    ("words", "outcome"),
    [
        ("version 2 of the License only.", ID),
        ("version 2 only of the License.", ID),
        ("only version 2 of the License.", ID),
        ("version 2 of the License, and no later version.", ID),
        ("version 2 of the License (GPLv2 only).", ID),
        ("version 2 of the License (GPL-2.0-only).", ID),
        ("version 2 of the License, but no other version.", ID),
        ("version 2 of the License for non-commercial use only.", NEAR_MISS),
        # a sentence of its own, which LicenseID places after the terms
        ("version 2 of the License. For academic use only.", NEAR_MISS),
        ("version 2 of the License. It is for a student.", ID),
    ],
)
def test_the_notice_of_a_gnu_licence(
    detector: LicenseDetector, words: str, outcome: str
) -> None:
    del detector
    text = _with(_GPL2, _VERSIONS, words)
    found = read_statement(text, StatementSource("LICENSE", "LICENSE"))
    assert found is not None
    assert found.outcome == outcome


@pytest.mark.parametrize("licence", ["GPL-2.0-only", "LGPL-2.1-only"])
@pytest.mark.parametrize(
    ("holder", "outcome"),
    [
        ("Agent Paid Ltd", ID),
        ("Browser Use", ID),
        ("Browser Use <hello@browser-use.example>", ID),
        ("Agent Paid Ltd <https://agent-paid.example>", ID),
        ("\xc9lan Paid Ltd", ID),
        ("\xe9lan Paid", NEAR_MISS),
        ("Ann Lee, No Resale", NEAR_MISS),
        ("Ann Lee. Not Commercial", NEAR_MISS),
        ("Academic Use Only", NEAR_MISS),
        ("Ann, for academic\n    use", NEAR_MISS),
        ("Agent Paid Ltd, for academic use only", NEAR_MISS),
        ("Agent Ltd, not for sale", NEAR_MISS),
        ("Agent Ltd, paid copies", NEAR_MISS),
    ],
)
def test_the_holder_in_the_notice_of_a_gnu_licence(
    detector: LicenseDetector, licence: str, holder: str, outcome: str
) -> None:
    del detector
    text = _with(_GNU[licence], r"<year>\s+<name of author>", f"2020  {holder}")
    found = read_statement(text, StatementSource("LICENSE", "LICENSE"))
    assert found is not None
    assert found.outcome == outcome


@pytest.mark.parametrize("link", ["https://acme.example/use", "its use page"])
def test_the_words_shown_are_about_the_limit_not_a_link(
    detector: LicenseDetector, link: str
) -> None:
    far = "page of makers with many more words that say hardly anything " * 3
    added = f"\nSee {link} {far}for non-commercial use only.\n\n"
    text = _with(_GNU["GPL-3.0-only"], r"(?=\n *Also add information on how)", added)
    found = word_check(detector, text, "GPL-3.0-only")
    assert found.file is not None
    assert ("non-commercial" in found.file) is link.startswith("https")


def test_a_limit_as_its_own_sentence(detector: LicenseDetector) -> None:
    """In the ``how to apply``; not after the end of the licence."""
    said = "\nYou may not sell this software.\n"
    notice = _with(_APACHE, r"(?=\n +Copyright [\[{]yyyy)", said)
    found = word_check(detector, notice, "Apache-2.0")
    assert found.is_changed and found.licence is None
    for text in (notice.replace(said, "\nThis is a notice.\n"), f"{_GPL2}{said}"):
        licence = "GPL-2.0-only" if text.startswith(_GPL2) else "Apache-2.0"
        assert not word_check(detector, text, licence).is_changed


#: What may stand between that line and the notice.
_AFTER = [
    "Copyright (C) 2020 Ann Lee,\n  Bob Ray and others",
    "Copyright (C) 2020 Ann\nWritten by Ann Lee.\nAll rights reserved.",
    "\nCopyright (C) 2020 Ann\n\nCopyright (C) 2021 Bob",
    f"Copyright (C) 2020 Ann {'Example ' * 60}",
]


def _program(text: str, line: str) -> str:
    return _with(text, r"<one\s+line\s+to\s+give[^>]*>", line)


@pytest.mark.parametrize("licence", ["GPL-2.0-only", "GPL-3.0-only", "LGPL-2.1-only"])
@pytest.mark.parametrize(
    ("line", "is_changed"),
    [
        ("Foo, a tool for use in web servers", False),
        ("foo: a header only library", False),
        ("Foo, a permission manager", False),
        ("Foo, a brief tool to track cost", False),
        ("Foo - a program to count the cost\n    of cloud use", False),
        ("Foo, a server that never stops", False),
        ("Foo, a shell to use only what you need", False),
        ("Foo: files must not be lost", False),
        *((f"Foo, a tool for use in servers\n{after}", False) for after in _AFTER),
        ("Foo, for use in servers\nCopyright (C) 2020 Ann\nFor use at Acme.", True),
        ("Foo, only for members", True),
        ("Foo, not for resellers", True),
        ("Foo, no commercial work", True),
        ("Foo, for non-commercial work", True),
        ("Foo must not be used at work", True),
        ("Foo, you may not sell it", True),
        ("Foo, for academic use only", True),
        ("Foo, for research purposes only", True),
        ("Foo - commercial use is forbidden", True),
        ("Foo, resale prohibited", True),
        ("Foo, never to be sold", True),
        ("Foo\n    Copyright (C) 2020 Ann\n\n    Not for sale.", True),
    ],
)
def test_the_line_that_says_what_the_program_does(
    detector: LicenseDetector, licence: str, line: str, is_changed: bool
) -> None:
    text = _program(_GNU[licence], line)
    assert word_check(detector, text, licence).is_changed is is_changed


@pytest.mark.parametrize("sign", [" * ", "# "])
@pytest.mark.parametrize(
    ("line", "is_changed"),
    [("Foo, a general purpose library", False), ("Foo, for academic use only", True)],
)
def test_the_line_of_the_program_in_a_comment(
    detector: LicenseDetector, sign: str, line: str, is_changed: bool
) -> None:
    text = _program(_GNU["GPL-3.0-only"], line)
    commented = "".join(f"{sign}{given}\n" for given in text.splitlines())
    assert word_check(detector, commented, "GPL-3.0-only").is_changed is is_changed


def test_a_line_above_a_notice_with_no_copyright_line(
    detector: LicenseDetector,
) -> None:
    """It is not the one that says what the program does."""
    line = "It is of use to members.\n"
    notice = r"<one\s+line\s+to\s+give[^>]*>\s+Copyright[^\n]*\n"
    for words, is_changed in (
        (line, True),
        (f"{line}\nCopyright 2020 Ann\n\nThis file is part of Foo.\n\n", False),
        (f"{line}Copyright 2020 Ann\na\nb\nc\n", False),
        (f"{line}Copyright 2020 Ann\na\nb\nc\nd\n", True),
    ):
        text = _with(_GPL2, notice, words)
        assert word_check(detector, text, "GPL-2.0-only").is_changed is is_changed


@pytest.mark.parametrize(
    ("line", "is_changed"),
    [
        ("Home page: https://acme.example/commercial-licence", False),
        ("See <https://acme.example/terms/use>.", False),
        ("See www.acme.example/use or acme.example/commercial-use.", False),
        ("Report bugs to <use@example.org>, git@example.org:only/foo.git.", False),
        ("Write to mailto:use@example.org.", False),
        ("See `https://acme.example/use` or **HTTPS://acme.example/use**.", False),
        ("See \"www.acme.example/use\", 'ftp://acme.example/use'.", False),
        ("Commercial/work,www.acme.example is asked for.", True),
        ("It is for 2.0/commercial work.", True),
        ("See https://acme.example/use for academic use only.", True),
        ("https://acme.example/a (not for sale)", True),
    ],
)
def test_a_link_in_an_optional_part(
    detector: LicenseDetector, line: str, is_changed: bool
) -> None:
    """Says nothing of the licence, whatever its words are; what is beside it does."""
    said = "This program is distributed in the hope"
    for text, before, licence in (
        (_GNU["GPL-3.0-only"], said, "GPL-3.0-only"),
        (
            _APACHE,
            'Licensed under the Apache License, Version 2.0 (the "',
            "Apache-2.0",
        ),
    ):
        changed = text.replace(before, f"{line}\n\n{before}")
        assert changed != text
        assert word_check(detector, changed, licence).is_changed is is_changed


def _twice(text: str, words: str) -> str:
    return f"{text}\n\nCopyright 2020 Foo Authors\n\n{words}\n"


def test_the_notice_given_for_each_holder(detector: LicenseDetector) -> None:
    """Of the licence itself: words added in one of them, or in each, count."""
    start = _APACHE.index("Licensed under the Apache License, Version 2.0")
    notice = _APACHE[start : _APACHE.index("limitations under the License.") + 30]
    text = _APACHE[: start + len(notice)]
    assert not word_check(detector, _twice(text, notice), "Apache-2.0").is_changed
    limited = notice.replace("limitations", "limitations, for academic use only,")
    assert limited != notice
    once = text.replace(notice, limited)
    header = f"{limited}\n\n{once}"
    for changed in (_twice(once, notice), _twice(once, limited), header):
        found = word_check(detector, changed, "Apache-2.0")
        assert found.is_changed and found.file is not None and "academic" in found.file


def test_another_licence_given_twice_is_not_the_licence(
    detector: LicenseDetector,
) -> None:
    terms = _APACHE[: _APACHE.index("APPENDIX: How to apply")]
    text = f"{terms}\n---\n\n{MIT_TEXT.decode()}\n---\n\n{MIT_TEXT.decode()}"
    assert word_check(detector, text, "Apache-2.0").is_changed


def test_another_licence_in_place_of_the_appendix(detector: LicenseDetector) -> None:
    """The line shows the words about the limit, not the whole passage."""
    terms = _APACHE[: _APACHE.index("APPENDIX: How to apply")]
    assert not word_check(detector, terms, "Apache-2.0").is_changed
    text = f"{terms}\n---\n\n{MIT_TEXT.decode()}"
    found = word_check(detector, text, "Apache-2.0")
    assert found.is_changed and found.licence is None
    assert found.file is not None
    assert "Permission is" in found.file and len(found.file) < 80


_TWELVE = "one two three four five six seven eight nine ten eleven twelve"


@pytest.mark.parametrize(
    ("passage", "start", "place", "kept"),
    [
        # given twice, its first the licence's own
        (_TWELVE, 0, "optional", ""),
        # too short to tell
        (_TWELVE.removesuffix(" twelve"), 0, "optional", None),
        # words added at both places stay, and all of a passage that is half added
        (f"{_TWELVE} end", 5, "optional", "one two three four five"),
        (f"{_TWELVE} end", 7, "optional", None),
        # elsewhere than in an optional part
        (_TWELVE, 0, "inside", None),
    ],
)
def test_the_words_of_a_passage_given_twice(
    passage: str, start: int, place: str, kept: str | None
) -> None:
    """Those that the licence has at one place are cut from the run at the other."""
    text = f"{passage}. New: {passage}"
    at = text.rindex(passage)
    run = _run("", passage, start=at, end=len(text), place=place)
    first = _run("", "", start=0, end=len(" ".join(passage.split()[:start])))
    cut = without_harmless([first, run], text)[1]
    assert cut["file_words"] == (run["file_words"] if kept is None else kept)


@pytest.mark.parametrize(
    ("end", "place"), [(9, "optional"), (10, "after"), (None, "after")]
)
def test_what_is_added_before_the_end_is_of_the_appendix(
    end: int | None, place: str
) -> None:
    run = _run("", "never", start=4, end=end, place="after")
    assert with_appendix([run], 10)[0]["place"] == place
    assert with_appendix([run], None) == [run]


@pytest.mark.parametrize(
    ("above", "kept"),
    [
        # it is no added limit over a copyright line, and is not known without one
        ("Acme, a parser.\nCopyright (C) 2020 Ann\n\n", ""),
        ("Acme, a parser.\n", "acme a parser"),
    ],
)
def test_the_line_of_the_program_at_the_start_of_the_file(
    above: str, kept: str
) -> None:
    text = f"{above}This program is free software: you can redistribute it"
    run = _run("", "acme a parser", start=0, end=15)
    assert without_harmless([run], text)[0]["file_words"] == kept


def test_a_run_of_no_known_place_is_as_it_was() -> None:
    """LicenseID gives none for a text in HTML."""
    run = _run("", "never", start=None, end=None)
    assert without_harmless([run], "never use it") == [run]


_TAG = "<h1>Foo</h1>\n\n{}"
_PAGE = "<html><body><pre>{}</pre></body></html>"


@pytest.mark.parametrize("page", [_TAG, _PAGE], ids=["tag", "page"])
@pytest.mark.parametrize(
    ("licence", "words", "is_changed"),
    [
        ("GPL-3.0-only", "for non-commercial use only", True),
        ("GPL-3.0-only", "Only people of Acme may use it.", True),
        ("Apache-2.0", "for academic use only", True),
        ("Apache-2.0", "For research purposes.", True),
        ("Apache-2.0", "You may not sell it.", True),
        ("Apache-2.0", "", False),
        ("Apache-2.0", "Commercial support is available.", False),
        ("Apache-2.0", "For personal and commercial projects.", False),
    ],
)
def test_a_limit_added_in_an_html_file(
    detector: LicenseDetector, page: str, licence: str, words: str, is_changed: bool
) -> None:
    """LicenseID tells no place of it: the whole phrase is looked for, not a word."""
    text = {**_GNU, "Apache-2.0": _APACHE}[licence]
    place = text.lower().rindex("warrant")  # in the ``how to apply``
    text = f"{text[:place]}{words} {text[place:]}"
    text = text.replace("<", "&lt;").replace(">", "&gt;")
    assert word_check(detector, page.format(text), licence).is_changed is is_changed


@pytest.mark.parametrize(
    "fields",
    [{"place": "before"}, {"kind": "replaced"}, {"start": 0, "end": 5}],
    ids=["before", "replaced", "placed"],
)
def test_what_is_not_added_with_no_place_stays(fields: dict[str, object]) -> None:
    given = {"kind": "added", "place": "after", "start": None, "end": None, **fields}
    run = _run("", "academic use only", **given)
    assert with_appendix([run], None) == [run]
