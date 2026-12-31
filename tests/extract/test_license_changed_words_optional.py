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
        *((_run("", f"it is version 2 {word} only"), False) for word in _VERSION_WORDS),
        (_run("it may not", "you may not for"), False),
        (_run("", "version 2 only for research purposes"), True),
        (_run("", "acme gives no license to it"), True),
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


def test_a_limit_as_its_own_sentence(detector: LicenseDetector) -> None:
    """In the ``how to apply``; not after the end of the licence."""
    said = "\nYou may not sell this software.\n"
    notice = _with(_APACHE, r"(?=\n +Copyright [\[{]yyyy)", said)
    found = word_check(detector, notice, "Apache-2.0")
    assert found.is_changed and found.licence is None
    for text in (notice.replace(said, "\nThis is a notice.\n"), f"{_GPL2}{said}"):
        licence = "GPL-2.0-only" if text.startswith(_GPL2) else "Apache-2.0"
        assert not word_check(detector, text, licence).is_changed


def test_another_licence_in_place_of_the_appendix(detector: LicenseDetector) -> None:
    """The line shows the words about the limit, not the whole passage."""
    terms = _APACHE[: _APACHE.index("APPENDIX: How to apply")]
    assert not word_check(detector, terms, "Apache-2.0").is_changed
    text = f"{terms}\n---\n\n{MIT_TEXT.decode()}"
    found = word_check(detector, text, "Apache-2.0")
    assert found.is_changed and found.licence is None
    assert found.file is not None
    assert "Permission is" in found.file and len(found.file) < 80
