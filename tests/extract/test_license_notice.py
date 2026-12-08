# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file by its name, a notice by its words, and rule X: a
notice that is the whole file declares its id (rulings of 2026-12-05 to
2026-12-08), on rows written by hand.

See also: test_license_statement_licenseid.py (the same rule with the
real LicenseID), license_statement_rows.py (the rows).
"""

from __future__ import annotations

import time
from typing import cast

# pylint: disable-next=unused-import
from unittest.mock import Mock  # the target of two casts

import pytest
from licenseid import Detection

from pitloom.extract._license_conclude import (
    SOLE_STATEMENT,
    STATEMENT_BLOCKS,
    Conclusion,
    conclude,
)
from pitloom.extract._license_notice import (
    is_licence_file_name,
    is_plain_notice,
    named_among,
    names_licence,
    without_copyright_lines,
)
from pitloom.extract._license_rules import STATED_TIE
from pitloom.extract._license_statement import (
    MATCHED,
    NEAR_MISS,
    NOTICE,
    TIE,
    LicenseStatement,
    read_statement,
)
from tests.extract.license_statement_rows import (
    APACHE_TIED,
    APACHE_WHOLE,
    FILE,
    GPL2_LATER_NOTICE,
    GRANT,
    TEXT,
    detector_of,
    read_rows,
    row,
    stated,
)

# Backslash paths, a byte order mark, tabs and line ends: every system.
pytestmark = pytest.mark.platform

_NAMES_APACHE = TEXT + "Licensed under the Apache License, Version 2.0\n"
_NAMES_BOTH = _NAMES_APACHE + "and the Functional Source License, Version 1.1\n"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("LICENSE", True),
        ("licence.txt", True),
        ("COPYING", True),
        ("COPYRIGHT.md", True),
        ("LICENSE-MIT", True),
        ("LICENSES.rst", True),
        ("pkg-1.0.dist-info/licenses/vendor/LICENSE.APACHE", True),
        ("vendor\\sub\\LICENSE", True),
        ("NOTICE", False),
        ("NOTICE.txt", False),
        ("AUTHORS", False),
        ("CHANGELOG.md", False),
        ("UNLICENSED", False),
        ("licenses.json", False),
        ("license.py", False),
        ("LICENSE/README", False),
        ("", False),
    ],
)
def test_a_licence_file_by_its_name(path: str, expected: bool) -> None:
    """``NOTICE`` is none (ruled 2026-12-08); only the last part counts."""
    assert is_licence_file_name(path) is expected


def test_the_copyright_lines_are_taken_out() -> None:
    text = "Copyright 2020 Jane Doe\n\nTerms.\n  \ufeffCopyright (c) 2021 Acme\nEnd."
    assert without_copyright_lines(text) == "\nTerms.\nEnd.\n"
    assert "Copyright" in text
    unchanged = "The terms.\nNo notice here.\n"
    assert without_copyright_lines(unchanged) is unchanged


_PLAIN = [
    "Copyright 2020 Jane Doe",
    "Copyright (c) 2010-2020, Google Inc. All rights reserved.",
    "Copyright 2014-2019 Grant Jenks.  ALL RIGHTS RESERVED",
    "Copyright (C) 2008-2011 INADA Naoki <songofacandy@gmail.com>",
    "Copyright (c) 2003-2011 - Gustavo Niemeyer <gustavo@niemeyer.net>",
    "Copyright (c) 2010 - 2023 Holger Krekel and others",
    "Copyright 2012 Google, Inc & contributors.",
    "Copyright 2020 ACME Corp. and contributors",
    "Copyright (c) Meta Platforms, Inc. and affiliates.",
    "Copyright (c) 2017 to present Pydantic Services Inc. and individual contributors.",
    "Copyright 2020 The Regents of the University of California",
    "Copyright (c) 2008-present J. R. Hacker and others",
    "Copyright (c) Jane Doe",
    "Copyright 2020 Jane Doe https://example.org/",
    "Copyright 2020 Jane Doe <https://example.org>.",
]
#: One reason each: a sentence that goes on, a word of a condition, a
#: word in small letters, a URL of a page, the length.
_NOT_PLAIN = [
    "Copyright 2020 Jane Doe; Acme Holdings",
    "Copyright 2020 Jane Doe: Acme Holdings",
    "Copyright 2020 Jane Doe | Acme Holdings",
    "Copyright 2020 Jane Doe. Acme Holdings",
    "Copyright 2020 Jane Doe / Acme Holdings",
    "Copyright 2020 Jane Doe -- Acme Holdings",
    "Copyright 2020 ACME CONFIDENTIAL",
    "Copyright 2020 Jane Doe NOT FOR RESALE",
    "Copyright 2020 Jane Doe All Rights Reserved Except Resale",
    "Copyright 2020 Jane Doe\tNo\tResale",
    "Copyright 2020 bell hooks",
    "Copyright (c) for sale 2020 Jane Doe",
    "Copyright 2020 Jane Doe <for sale here>",
    "Copyright 2020 Jane Doe https://example.org/terms.html",
    "Copyright 2020 Jane Doe <https://example.org/not-for-commercial-use>",
    "Copyright 2020 Jane Doe. Not for commercial use.",
    "Copyright 2020 Jane Doe. Not For Commercial Use.",
    "Copyright (c) 2020 ACME Corp; no military use permitted",
    "Copyright 2020 Jane Doe, not for commercial use",
    "Copyright 2020 Jane Doe, Non-Commercial Use Only",
    "Copyright 2020 Jane Doe. All rights reserved. No resale.",
    "Copyright 2020 " + "Jane Doe " * 32,
]


@pytest.mark.parametrize(
    ("line", "plain"),
    [*((line, True) for line in _PLAIN), *((line, False) for line in _NOT_PLAIN)],
)
def test_a_notice_line_that_holds_nothing_else(line: str, plain: bool) -> None:
    """Ruled 2026-12-08: a restriction on a copyright line stays in the
    text. The test errs towards "not plain"."""
    assert is_plain_notice(line) is plain
    text = f"{line}\nThe terms.\n"
    assert without_copyright_lines(text) == ("The terms.\n" if plain else text)


def test_a_plain_notice_is_a_test_of_shape_and_words() -> None:
    """Its limit, pinned so that a change is seen: a condition in words of
    no list, and in a script with no case, passes; the length is counted
    to the character."""
    assert is_plain_notice("Copyright 2020 Jane Doe Keep Out")
    # a sentence goes on only after the first year: the word and its colon
    assert is_plain_notice("Copyright: 2020 Jane Doe")
    assert not is_plain_notice("Copyright: Jane Doe")
    # a URL of a page is none, whatever its letters
    assert not is_plain_notice("Copyright HTTPS://EXAMPLE.ORG/TERMS 2020 Jane Doe")
    assert is_plain_notice("Copyright 2020 " + "J" * 285)
    assert not is_plain_notice("Copyright 2020 " + "J" * 286)


_SIGN = chr(0xA9)
#: Licence talk in any case: a word of a statement or a condition, a
#: short licence name, a token shaped like an id, a token with ``@``
#: that is no e-mail address.
_LICENCE_TALK = {
    "licensed-under": "Copyright 2020 ACME Inc. Licensed Under Apache",
    "released-under": "Copyright 2020 ACME Inc. Released Under MIT",
    "cc-id": "Copyright 2020 Jane Doe, CC-BY-NC-4.0",
    "id": "Copyright 2020 Jane Doe, Apache-2.0",
    "id-in-brackets": "Copyright 2020 Jane Doe (Apache-2.0)",
    "id-of-parts": "Copyright 2020 Jane Doe, OGL-UK-3.0",
    "id-capitals": "Copyright 2020 Jane Doe, EUPL1.2",
    "id-capitals-v": "Copyright 2020 Jane Doe, EUPLv1.2",
    "noncommercial": "Copyright 2020 Jane Doe, NonCommercial",
    "public-domain": "Copyright 2020 Jane Doe, Public Domain",
    "trade-secret": "Copyright 2020 Jane Doe, Trade Secret",
    "free-to-redistribute": "Copyright 2020 Jane Doe, Free To Redistribute",
    "nc": "(c) 2020 Jane Doe, NC",
    "nc-sign": f"{_SIGN} 2020 Jane Doe, NC",
    "at-no-dot": "Copyright 2020 Jane Doe GPL@3",
    "at-end-dot": "Copyright 2020 Jane Doe, GPL@3.",
    "at-no-local": "Copyright 2020 Jane Doe @example.org",
    "at-twice": "Copyright 2020 Jane Doe NC@ACME@example.org",
    "at-in-url": "Copyright 2020 Jane Doe https://jane@example.org/terms",
    "at-slash": "Copyright 2020 Jane Doe GPL/jane@example.org",
    "free-software": "Copyright 2020 Free Software Foundation, Inc.",
    "sa": "Copyright 2020 Nestle SA",
}
#: Holders the licence talk above must not catch.
_HOLDERS = {
    "digit-first": "Copyright 2020 3M Company",
    "number": "Copyright 2020 Studio 54 Ltd",
    "letters-digit": "Copyright 2020 Web3 Labs",
    "digit-hyphen": "Copyright 2020 7-Zip authors",
    "year-range": "Copyright 2019-2024 Jane Doe",
    "years": "Copyright 2020, 2021 Jane Doe",
    "capitals": "Copyright 2020 ACME Inc. and IBM Corp.",
    "nasa": "Copyright 2020 NASA",
    "llc-gmbh": "Copyright 2020 ACME LLC, ACME GmbH",
    "hyphen": "Copyright 2020 Jean-Paul Sartre",
    "foundation": "Copyright 2020 The Apache Software Foundation",
    "e-mail": "Copyright 2020 Jane Doe <jane@example.org>,",
    "sign": f"{_SIGN} 2020 Jane Doe",
}


@pytest.mark.parametrize(
    ("line", "plain"),
    [
        *((line, False) for line in _LICENCE_TALK.values()),
        *((line, True) for line in _HOLDERS.values()),
    ],
    ids=[*_LICENCE_TALK, *_HOLDERS],
)
def test_licence_talk_in_any_case_is_no_plain_notice(line: str, plain: bool) -> None:
    """Regression: a word in capitals, an id or a token with ``@`` passed
    as plain. A word of the list in a holder's name (``Free``, ``SA``)
    keeps the line too: a line kept costs less than a condition lost."""
    assert is_plain_notice(line) is plain


def test_a_text_with_no_notice_line_is_returned_as_given() -> None:
    """Line ends and the missing last newline are kept, byte for byte."""
    restricted = "Copyright 2020 Jane Doe; no resale"
    assert not is_plain_notice(restricted)
    for text in (f"{restricted}\r\nThe terms.", "The terms.\r\nNo notice."):
        assert without_copyright_lines(text) == text


@pytest.mark.parametrize("filler", [" ", "-", "a", "<", "a.b ", "; ", "x@y "])
def test_a_long_notice_line_costs_no_time(filler: str) -> None:
    """Regression: a line of 100 kB took 20 s; it is not read at all."""
    line = "Copyright 2020 " + filler * (100_000 // len(filler))
    started = time.monotonic()
    rest = without_copyright_lines(f"{line}\nThe terms.\n")
    assert time.monotonic() - started < 5
    # trailing spaces are no part of a notice: that line is plain, and goes
    assert rest.startswith("Copyright") is bool(filler.strip())


@pytest.mark.parametrize(
    ("licence_id", "text", "expected"),
    [
        ("Apache-2.0", "under the Apache License, Version 2.0 (the", True),
        ("Apache-2.0", "under the APACHE\n  LICENSE", True),
        ("Apache-2.0", "the license of Apache", False),
        ("Apache-2.0", "the Apache Software License", False),
        ("Apache-2.0", "", False),
        ("MIT", "the MIT License", True),
        ("MIT-0", "MIT No Attribution", True),
        ("Nope-1.0", "the Nope License", False),
    ],
)
def test_a_text_names_a_licence(licence_id: str, text: str, expected: bool) -> None:
    """The words of the name up to its version, in that order; an id the
    list does not know names nothing."""
    assert names_licence(detector_of([]), licence_id, text) is expected


def test_a_name_of_one_word_or_of_another_type_names_nothing() -> None:
    detector = detector_of([])
    details = cast("Mock", detector.db.get_license_details)
    details.side_effect = None
    for name in ("zlib", 3, None):
        details.return_value = {"norm_name": name}
        assert names_licence(detector, "Zlib", "the zlib licence") is False
    details.return_value = "zlib license"
    assert names_licence(detector, "Zlib", "the zlib license") is False


@pytest.mark.parametrize(
    ("text", "expected"),
    [(_NAMES_APACHE, "Apache-2.0"), (TEXT, None), (_NAMES_BOTH, None)],
    ids=["one", "none", "several"],
)
def test_the_one_licence_named_among_those_tied(
    text: str, expected: str | None
) -> None:
    """Never by the order of the rows (ruled 2026-12-08)."""
    for rows in (APACHE_TIED, APACHE_TIED[::-1]):
        found = named_among(detector_of([]), rows, text)
        assert (found and found["expression"]) == expected


def _notice(similarity: float, coverage: float) -> list[Detection]:
    return [row("Apache-2.0", similarity=similarity, coverage=coverage, texts=None)]


@pytest.mark.parametrize(
    ("similarity", "coverage", "declared"),
    [
        (1.0, 0.0539, "Apache-2.0"),
        (0.99, 0.1999, "Apache-2.0"),
        (0.9899, 0.0539, None),
        (0.9332, 0.0558, None),
        (1.0, 0.2, None),
        (1.0, 0.5118, None),
    ],
    ids=[
        "whole",
        "at-both-bounds",
        "similarity-under",
        "restriction",
        "coverage-at",
        "truncated-text",
    ],
)
def test_rule_x_a_notice_that_is_the_whole_file(
    similarity: float,
    coverage: float,
    declared: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``similarity`` at or over 0.99 and ``coverage`` under 0.2: each
    bound fails alone. Under either it names its licence and declares
    none."""
    found = read_rows(monkeypatch, _notice(similarity, coverage))
    assert (found.outcome, found.method) == (NOTICE, MATCHED)
    assert (found.expression, found.candidates) == (declared, ("Apache-2.0",))


def test_rule_x_reads_the_text_without_its_copyright_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The second reading is of the rest; a text with no notice line is
    read once."""
    detector = detector_of(APACHE_WHOLE)
    detect = cast("Mock", detector.detect)
    monkeypatch.setattr(
        "pitloom.extract._license_text_match._detector",
        lambda *, declared=False: detector,
    )
    text = "Copyright 2020 Jane Doe\n" + TEXT
    for given, asked in ((text, [text, TEXT]), (TEXT, [TEXT])):
        detect.reset_mock()
        found = read_statement(given, FILE)
        assert found is not None and found.expression == "Apache-2.0"
        assert [call.args[0] for call in detect.call_args_list] == asked


@pytest.mark.parametrize(
    ("text", "outcome", "declared"),
    [
        (_NAMES_APACHE, NOTICE, "Apache-2.0"),
        (TEXT, TIE, None),
        (_NAMES_BOTH, TIE, None),
    ],
    ids=["named", "none-named", "both-named"],
)
def test_rule_x_a_tie_is_broken_by_the_licence_the_text_names(
    text: str, outcome: str, declared: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Apache 2.0 header ties with ``FSL-1.1-ALv2`` (ruled
    2026-12-05, 2026-12-08): the text names one, whatever the order of
    the rows; a tie the name does not break stays a tie of fragments."""
    for rows in (APACHE_TIED, APACHE_TIED[::-1]):
        found = read_rows(monkeypatch, rows, text=text)
        assert (found.outcome, found.expression) == (outcome, declared)
        if declared is None:
            assert found.fragments == ("Apache-2.0", "FSL-1.1-ALv2")


def test_a_statement_that_names_only_other_licences_blocks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ruled 2026-12-07: a notice that is not the whole file, a tie and a
    near miss each block when no candidate agrees with what is stated,
    and the conclusion names the file; one candidate that agrees does
    not block; a statement with no candidate blocks nothing."""
    near = LicenseStatement(
        "LICENSE", MATCHED, NEAR_MISS, path="pkg/LICENSE", candidates=("MIT",)
    )
    tie = read_rows(monkeypatch, GRANT)
    assert (tie.outcome, tie.candidates) == (TIE, ("MIT", "MIT-0"))
    for weak, by in ((near, "pkg/LICENSE"), (tie, "LICENSE")):
        for statements in ([stated("ISC"), weak], [weak, stated("ISC")]):
            assert conclude(statements) == Conclusion(
                None, reason=STATEMENT_BLOCKS, blocked_by=by
            )
        agreed = conclude([stated("MIT"), weak])
        assert (agreed.expression, agreed.reason) == ("MIT", None)
    assert conclude([stated("MIT"), tie]).rule == SOLE_STATEMENT
    whole_tie = read_rows(monkeypatch, [row("MIT"), row("JSON", texts=["MIT"])])
    assert conclude([stated("MIT"), whole_tie]).rule == STATED_TIE
    silent = LicenseStatement("LICENSE", MATCHED, NEAR_MISS, path="LICENSE")
    assert conclude([stated("ISC"), silent]) == Conclusion("ISC", SOLE_STATEMENT)


def test_a_blocker_is_not_the_reason_when_the_claims_conflict() -> None:
    """Two stated licences that differ are the reason, not the file."""
    near = LicenseStatement("LICENSE", MATCHED, NEAR_MISS, candidates=("ISC",))
    found = conclude([stated("MIT"), stated("Apache-2.0"), near])
    assert (found.reason, found.blocked_by) == ("differs", None)


def test_a_blocker_is_held_against_the_licence_concluded() -> None:
    """Regression: a vaguer statement that agrees with the candidate does
    not lift the block: ``GPL-2.0`` stated, a text that says "or later",
    a near miss of ``GPL-2.0-only``."""
    later = LicenseStatement(
        "COPYING",
        MATCHED,
        "id",
        path="COPYING",
        expression="GPL-2.0-or-later",
        variant_stated=True,
    )
    near = LicenseStatement(
        "LICENSE", MATCHED, NEAR_MISS, path="LICENSE", candidates=("GPL-2.0-only",)
    )
    assert conclude([stated("GPL-2.0"), later]).expression == "GPL-2.0-or-later"
    for statements in ([stated("GPL-2.0"), later, near], [later, near]):
        found = conclude(statements)
        assert (found.expression, found.reason) == (None, STATEMENT_BLOCKS)
        assert found.blocked_by == "LICENSE"


def test_rule_x_does_not_follow_the_order_of_twins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression: of two rows of one text, the one whose variant the
    text states leads, whichever LicenseID gives first."""
    for rows in (GPL2_LATER_NOTICE, GPL2_LATER_NOTICE[::-1]):
        found = read_rows(monkeypatch, rows)
        assert (found.outcome, found.expression) == (NOTICE, "GPL-2.0-or-later")


def test_rule_x_declares_no_guessed_variant(monkeypatch: pytest.MonkeyPatch) -> None:
    """A whole notice of twins that have no bare id (the GFDL) and state
    no variant declares none: it stays a tie of the two."""
    rows = [
        row(
            f"GFDL-1.3-invariants-{variant}",
            similarity=1.0,
            coverage=0.05,
            variant_stated=False,
            same_text=[f"GFDL-1.3-invariants-{other}"],
            texts=None,
        )
        for variant, other in (("only", "or-later"), ("or-later", "only"))
    ]
    found = read_rows(monkeypatch, rows)
    assert (found.outcome, found.expression) == (TIE, None)
    assert found.candidates == (
        "GFDL-1.3-invariants-only",
        "GFDL-1.3-invariants-or-later",
    )


def test_rule_x_keeps_the_first_reading_when_the_second_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A notice still names its licence, and so can block, when LicenseID
    fails on the text without its copyright lines; a text of copyright
    lines only is not read again."""
    detector = detector_of(APACHE_WHOLE)
    detect = cast("Mock", detector.detect)
    monkeypatch.setattr(
        "pitloom.extract._license_text_match._detector",
        lambda *, declared=False: detector,
    )
    detect.side_effect = [list(APACHE_WHOLE), RuntimeError("no database")]
    found = read_statement("Copyright 2020 Jane Doe\n" + TEXT, FILE)
    assert found is not None and found.outcome == NOTICE
    assert (found.expression, found.candidates) == (None, ("Apache-2.0",))
    assert detect.call_count == 2
    detect.reset_mock(side_effect=True)
    only_notices = "".join(f"Copyright {year} Jane Doe\n" for year in range(2000, 2010))
    found = read_statement(only_notices, FILE)
    assert found is not None and (found.outcome, found.expression) == (NOTICE, None)
    assert detect.call_count == 1
