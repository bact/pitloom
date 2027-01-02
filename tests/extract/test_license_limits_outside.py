# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence's whole text with a limit beside it: no licence is read from the file, and
none is concluded.

See also: test_license_further_terms.py (a limit beside a notice or a name).
"""

from __future__ import annotations

import time
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import cast

import pytest
from licenseid import LicenseDetector

from pitloom.extract import _license_texts_held as held
from pitloom.extract._license_changed_words import WordCheck
from pitloom.extract._license_further_terms import read_with_terms
from pitloom.extract._license_limits import restricts
from pitloom.extract._license_statement import StatementSource
from tests._root_licence import (
    APACHE_TEXT,
    LGPL3_TEXT,
    MIT_TEXT,
    ROUTES,
    Sources,
    said,
)

pytestmark = pytest.mark.platform

_MIT = MIT_TEXT.decode().replace("\r\n", "\n")
_APACHE = APACHE_TEXT.decode().replace("\r\n", "\n")
_LGPL3 = LGPL3_TEXT.decode().replace("\r\n", "\n")
_LIMIT = "Not for commercial use."
_HOLDER = "Copyright (c) 2015 Hynek Schlawack and the attrs contributors"
_MORE = "\nThe models were trained by Ann on text of her own. Tell us what you make.\n"


def _read(text: str) -> str | None:
    found = read_with_terms(text, StatementSource("LICENSE", "LICENSE"))
    assert found is not None
    return found.expression


#: Each file by where ``@`` stands in it, and the licence it is without a limit there.
_PLACES: dict[str, tuple[str, str]] = {
    "after": (f"{_MIT}\n@\n", "MIT"),
    "before": (f"@\n\n{_MIT}", "MIT"),
    "end-of-paragraph": (f"{_MIT.rstrip()} @\n", "MIT"),
    "among-other-words": (f"{_MIT}{_MORE}@\n{_MORE}", "MIT"),
    "comment": ("# " + f"{_MIT}\n@".replace("\n", "\n# "), "MIT"),
    "page": (f"<html><pre>{_MIT}</pre><p>@</p></html>", "MIT"),
    "after-copies": (f"{_MIT}\n{_MIT}\n{_MIT}\n@\n", "MIT"),
    "apache": (f"{_APACHE}\n@\n", "Apache-2.0"),
    "apache-copyright": (f"{_APACHE}\n\nCopyright 2020 Ann. @\n", "Apache-2.0"),
    "lgpl": (f"{_LGPL3}\n@\n", "LGPL-3.0"),
    # where the comparison of the text itself finds it
    "copyright-line": (_MIT.replace(_HOLDER, f"{_HOLDER}. @"), "MIT"),
    "below-copyright": (_MIT.replace(_HOLDER, f"{_HOLDER}\n@"), "MIT"),
    "name-place": (
        _APACHE.replace("[name of copyright owner]", "Ann. @"),
        "Apache-2.0",
    ),
}


@pytest.mark.parametrize("place", _PLACES)
def test_a_limit_at_each_place_of_a_file(place: str) -> None:
    text, licence = _PLACES[place]
    assert "@" in text
    assert _read(text.replace("@", "")) == licence
    assert _read(text.replace("@", _LIMIT)) is None


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("is_stated", [True, False], ids=["stated", "unstated"])
@pytest.mark.parametrize("limit", ["", _LIMIT], ids=["clean", "limit"])
def test_each_route(tmp_path: Path, route: str, is_stated: bool, limit: str) -> None:
    files = {"LICENSE": f"{_MIT}{_MORE}{limit}\n".encode()}
    sources = Sources(files=files)
    if is_stated:
        sources = Sources('license = "MIT"\n', "License-Expression: MIT\n", files)
    found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == ([] if limit else ["MIT"])
    assert ("MIT" in found.declared) == (is_stated or not limit)


def test_a_licence_text_in_the_metadata() -> None:
    source = StatementSource("license")
    for limit, licence in (("", "MIT"), (_LIMIT, None)):
        found = read_with_terms(f"{_MIT}\n{limit}", source)
        assert found is not None
        assert found.expression == licence
        assert not limit or (found.written or "").endswith(limit)


@pytest.mark.parametrize(
    "words",
    [
        "Permission is hereby granted, without written agreement and without license or"
        " royalty fees, to use, copy, modify, and distribute this software.",
        "allowing anyone to use the code as they wish, including making proprietary"
        " derivatives",
        "You're free to use it for commercial and noncommercial application, modify and"
        " redistribute it",
        "All rights not covered below are reserved.",
        "It allows reuse within proprietary software, provided all copies keep this.",
        "Permissions: Commercial use, Modifications, Distribution, Private use",
        "for use in jurisdictions that may not recognize the public domain",
        "You must not alter any of the Copyright or License text in that file.",
        "You cannot use the name of the IJG or The libjpeg-turbo Project or the"
        " contributors thereof in advertising, publicity, etc.",
        "JDH SHALL NOT BE LIABLE TO LICENSEE OR ANY OTHER USERS OF MATPLOTLIB",
        "The name of the author may not be used to endorse or promote products derived"
        " from this software without specific prior written permission.",
        "The name of Ann shall not be used in advertising or publicity pertaining to"
        " distribution of the software without specific, written prior permission.",
        "Permission to use, copy, modify, and distribute this software for"
        " non-commercial or commercial purposes and without fee is hereby granted",
        # the Unlicense, and the dedication of docutils to the public domain
        "Anyone is free to copy, modify, publish, use, compile, sell, or distribute"
        " this software, either in source code form or as a compiled binary, for any"
        " purpose, commercial or non-commercial, and by any means.",
        "the Work may be freely reproduced, distributed, transmitted, used, modified,"
        " built upon, or otherwise exploited by anyone for any purpose, commercial or"
        " non-commercial, and in any way",
        "This tool is based on United States law and may not be applicable outside the"
        " US.",
    ],
    ids=(
        "swig proj vnc reserved reuse summary domain ijg-text ijg-name liable"
        " endorse publicity both-uses unlicense anyone us-law"
    ).split(),
)
def test_words_that_restrict_nothing(words: str) -> None:
    """Each as it is written; a limit beside it is seen, and so is one in like words."""
    assert not restricts(words)
    assert restricts(f"{words} {_LIMIT}")


@pytest.mark.parametrize(
    "words",
    [
        "permission is hereby granted, without written agreement and without license or"
        " royalty fees, to use, copy, modify, and distribute this software",
        "allowing anyone to use the code as they wish, including making proprietary"
        " derivatives",
        "you're free to use it for commercial and noncommercial application, modify and"
        " redistribute it",
        "all rights not covered below are reserved",
        "it allows reuse within proprietary software, provided all copies keep this",
        "Permissions: commercial use, modifications, distribution, private use",
        "in jurisdictions that may not recognize the public domain",
        "Permission to use, copy, modify, and distribute this software for"
        " non-commercial or commercial purposes and without fee is hereby granted",
        "anyone is free to copy, modify, publish, use, compile, sell, or distribute"
        " this software, either in source code form or as a compiled binary, for any"
        " purpose, commercial or non-commercial, and by any means",
        "the Work may be freely reproduced, distributed, transmitted, used, modified,"
        " built upon, or otherwise exploited by anyone for any purpose, commercial or"
        " non-commercial, and in any way",
        "This tool is based on United States law and may not be applicable outside the"
        " US",
    ],
    ids=(
        "swig proj vnc reserved reuse summary domain both-uses unlicense anyone us-law"
    ).split(),
)
def test_words_that_allow_in_a_sentence_that_denies(words: str) -> None:
    """They count as harmless only where no word of their sentence denies."""
    assert not restricts(f"Nobody is liable. {words}.\n\nNone.")
    for denial in ("Nobody may say that", "It is never true that", "Except for Acme,"):
        assert restricts(f"{denial} {words}.")
    assert restricts(f"{words}, unless Acme objects.")


@pytest.mark.parametrize(
    "words",
    [
        "A licence is needed for commercial and noncommercial application.",
        "You must not alter any of the files.",
        "If your products have more than 100 million monthly active users, ask us.",
        "Above 20 million US dollars in monthly revenue, ask us.",
        "With an annual revenue of 1 million, ask us.",
        'You shall prominently display "Acme" on the user interface.',
        "Any use of this model must continue to identify it by its original name.",
        "You shall not be paid for it.",
        "It may not be used to endorse or promote products.",
        "It may not be used in publicity without permission.",
        "It is not for non-commercial or commercial purposes.",
        "You cannot use the name of the IJG or the software.",
        "Use without written agreement is a breach.",
        "All rights not covered by this license are reserved.",
        "Making proprietary derivatives needs a fee.",
        "Modifications, private use",
        "It is not for any purpose, commercial or non-commercial.",
        "This licence may not be applicable to you.",
        # what allows, denied
        "You are not free to use it for commercial and noncommercial application,"
        " modify and redistribute.",
        "No permission is hereby granted without written agreement and without license"
        " or royalty fees, to use, copy, modify, and distribute this software.",
        "No permission to use, copy, modify, and distribute this software for"
        " non-commercial or commercial purposes and without fee is hereby granted",
        "No one may distribute this software for non-commercial or commercial purposes"
        " and without fee.",
        "No part may be used by anyone for any purpose, commercial or non-commercial.",
        "You may not distribute this as a compiled binary for any purpose, commercial"
        " or non-commercial, and by any means.",
        "Nobody may use the code as they wish, including making proprietary"
        " derivatives.",
        "This is not allowing anyone to use the code as they wish, including making"
        " proprietary derivatives.",
    ],
)
def test_like_words_that_do(words: str) -> None:
    assert restricts(words)


# pylint: disable-next=too-few-public-methods
class _Detector:
    """A detector that no method of is asked, as the functions that do are replaced."""


def _limited(
    monkeypatch: pytest.MonkeyPatch,
    text: str,
    checks: dict[str, WordCheck],
    whole: list[str],
) -> bool:
    """What is said of *text*, read as MIT, whose licences *whole* are found as in
    *checks*, by the first letter of the text asked about."""

    def words(_detector: object, asked: str, licence: str) -> WordCheck:
        return checks.get(f"{asked[:1]}:{licence}", WordCheck(problem="none"))

    monkeypatch.setattr(held, "whole_texts", lambda *_: whole)
    monkeypatch.setattr(held, "checked_words", words)
    detector = cast(LicenseDetector, _Detector())
    return held.is_limited_outside(detector, text, ["MIT"], lambda one, _: "!" in one)


_FIRST = WordCheck(place=(0, 1))
_CHANGED = WordCheck(file="!", place=(0, 2))


@pytest.mark.parametrize(
    ("text", "checks", "whole", "expected"),
    [
        ("a!", {"a:MIT": _FIRST}, [], True),
        ("ab", {"a:MIT": _FIRST}, [], False),  # no limit at all
        ("a!", {}, [], False),  # no place told
        ("a!b", {"a:MIT": _CHANGED}, [], False),  # read as MIT, so its words are
        ("a!", {"a:ISC": _CHANGED}, ["ISC"], True),
        ("a!", {"a:MIT": _FIRST, "a:ISC": _CHANGED}, ["ISC"], True),
        (
            "a!",
            {"a:MIT": _FIRST, "a:ISC": WordCheck(place=(1, 2))},
            ["ISC"],
            False,
        ),
    ],
    ids="limit clean no-place own-words changed-alone changed-beside other".split(),
)
def test_what_is_left_out_of_a_text(
    monkeypatch: pytest.MonkeyPatch,
    text: str,
    checks: dict[str, WordCheck],
    whole: list[str],
    expected: bool,
) -> None:
    assert _limited(monkeypatch, text, checks, whole) is expected


def test_a_text_over_the_budget_is_taken_as_limited(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    small = replace(held.FILE_CAP, limit=3)
    monkeypatch.setattr(held, "CompareBudget", partial(held.CompareBudget, small))
    assert _limited(monkeypatch, "a!", {"a:MIT": _FIRST}, [])
    assert _limited(monkeypatch, "a!bcd", {"a:MIT": WordCheck(place=(0, 2))}, [])


@pytest.mark.parametrize("unit", [f"{_MIT}\n", "may not ", "<a ", "<b>may not</b> "])
def test_a_long_file_is_read_in_a_bounded_time(unit: str) -> None:
    text = f"{_MIT}\n{unit * (100_000 // len(unit))}{_LIMIT}"
    started = time.monotonic()
    assert _read(text) is None
    assert time.monotonic() - started < 30
