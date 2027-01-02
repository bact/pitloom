# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A changed word in a licence text, found by the real LicenseID with its
database: other readers' edits, and changes made at even places in the texts of
nine licences.

See also: test_license_changed_words.py (each bound of the rule) and
license_word_edits.py (the edits).
"""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any, cast

import pytest
from licenseid import LicenseDetector, get_default_db_path

from pitloom.extract._license_changed_words import word_check
from pitloom.extract._license_statement import (
    ID,
    NEAR_MISS,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from tests._root_licence import APACHE_TEXT, MIT_TEXT
from tests.assemble._license_texts import BSD4
from tests.extract.license_statement_rows import comparison, detector_of, row, text_run
from tests.extract.license_word_edits import (
    CHANGED,
    CHANGED_UNSEEN,
    SAME,
    SAME_DROPPED,
    Edit,
)

pytestmark = pytest.mark.platform


@pytest.fixture(name="detector", scope="module")
def _detector() -> LicenseDetector:
    if not Path(get_default_db_path()).exists():
        pytest.skip("licenseid database not built -- run 'licenseid update'")
    return LicenseDetector()


def _text_of(detector: LicenseDetector, licence: str) -> str:
    """The words of *licence*'s own terms, as the database holds them."""
    details = detector.db.get_license_details(licence)
    # a column of the database that LicenseID does not declare
    words = cast("dict[str, object]", details).get("core_text")
    assert isinstance(words, str) and words
    return words


def _read(text: str) -> LicenseStatement:
    found = read_statement(text, StatementSource("LICENSE", "LICENSE"))
    assert found is not None
    return found


def _ids(edits: tuple[Edit, ...]) -> list[str]:
    return [f"{number}-{edit[0]}" for number, edit in enumerate(edits)]


def _edited(detector: LicenseDetector, edit: Edit) -> LicenseStatement:
    licence, words, others = edit
    text = f" {_text_of(detector, licence)} "
    assert f" {words} " in text
    return _read(text.replace(f" {words} ", f" {others} ", 1))


@pytest.mark.parametrize("edit", CHANGED, ids=_ids(CHANGED))
def test_a_changed_term_is_not_the_licence(
    detector: LicenseDetector, edit: Edit
) -> None:
    found = _edited(detector, edit)
    assert found.outcome != ID and found.expression is None


@pytest.mark.parametrize(
    ("given", "licence", "fields", "changed"),
    [
        ("3.1-3.5", "3 2 and", {}, False),
        ("3.1-3.5", "3 2 or", {}, True),
        ("3.1, 3.5", "3 2 and", {}, True),
        ("3.a-3.5", "3 2 and", {}, True),
        ("3.1-b.5", "3 2 and", {}, True),
        ("3.1-3.5", "3 2 and", {"start": None}, True),
        ("3.1-3.5", "3 2 and", {"kind": "replaced", "file_words": "not"}, True),
    ],
    ids="range word no-range no-first no-last no-place other-words".split(),
)
def test_a_range_of_numbers(
    given: str, licence: str, fields: dict[str, Any], changed: bool
) -> None:
    detector: Any = detector_of([row("MIT")])
    run = text_run(licence, **{"start": 3, "end": 3, **fields})
    detector.compare.return_value = comparison([run])
    assert word_check(detector, given, "MIT").is_changed is changed


@pytest.mark.parametrize("edit", SAME, ids=_ids(SAME))
def test_other_words_that_change_no_term_are_the_licence(
    detector: LicenseDetector, edit: Edit
) -> None:
    assert _edited(detector, edit).outcome == ID


def test_what_the_rule_gets_wrong_is_known(detector: LicenseDetector) -> None:
    """docs/licence-files.md tells these: a term where a name may stand is not
    found; a typo and a name the template has no place for are."""
    assert [e for e in CHANGED_UNSEEN if _edited(detector, e).outcome != ID] == []
    assert [e for e in SAME_DROPPED if _edited(detector, e).outcome == ID] == []


#: A word of a term, and another that turns it.
_TURNED = {
    "all": "some",
    "any": "any educational",
    "free": "at a fee",
    "granted": "denied",
    "may": "may not",
    "must": "need not",
    "not": "",
    "provided": "even if",
    "shall": "shall not",
    "without": "with",
}
_LICENCES = (
    *("MIT", "ISC", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "MPL-2.0"),
    *("GPL-3.0-only", "LGPL-3.0-only", "PSF-2.0"),
)
_FEE = "use for commercial purposes requires a paid licence".split()


def _changes(text: str) -> list[str]:
    """*text* with one change each: a word turned, a limit put in, a sentence's
    length of words left out; each at four even places inside it."""
    words = text.split()
    turned = [n for n, word in enumerate(words) if word in _TURNED and n > 30]
    first = turned[:: max(len(turned) // 4, 1)][:4]
    even = [len(words) * part // 5 for part in range(1, 5)]
    made = [[*words[:n], _TURNED[words[n]], *words[n + 1 :]] for n in first]
    made += [[*words[:n], *_FEE, *words[n:]] for n in even]
    made += [[*words[:n], *words[n + 9 :]] for n in even]
    return [" ".join(change) for change in made]


@pytest.mark.parametrize("licence", _LICENCES)
def test_a_change_at_any_place_is_found(
    detector: LicenseDetector, licence: str
) -> None:
    text = _text_of(detector, licence)
    assert _read(text).outcome == ID
    changes = _changes(text)
    assert len(changes) >= 10
    assert [n for n, one in enumerate(changes) if _read(one).outcome == ID] == []


@pytest.mark.parametrize("whole", [MIT_TEXT, APACHE_TEXT], ids=["mit", "apache"])
@pytest.mark.parametrize("layout", ["crlf", "one-line", "commented", "html"])
def test_another_layout_is_the_licence(
    detector: LicenseDetector, whole: bytes, layout: str
) -> None:
    del detector
    text = whole.decode()
    laid_out = {
        "crlf": text.replace("\n", "\r\n"),
        "one-line": " ".join(text.split()),
        "commented": re.sub("^", "# ", text, flags=re.MULTILINE),
        "html": f"<html><body><pre>{html.escape(text)}</pre></body></html>",
    }[layout]
    assert laid_out != text
    assert _read(laid_out).outcome == ID


#: ``MIT-open-group``, which ends where a name may stand, without that name.
_OPEN_GROUP = """Copyright 1995, 1998 The Open Group

Permission to use, copy, modify, distribute, and sell this software and its
documentation for any purpose is hereby granted without fee, provided that the above
copyright notice appear in all copies and that both that copyright notice and this
permission notice appear in supporting documentation.

The above copyright notice and this permission notice shall be included in all copies
or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE OPEN GROUP BE LIABLE
FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR
OTHER DEALINGS IN THE SOFTWARE.

Except as contained in this notice, the name of The Open Group shall not be used in
advertising or otherwise to promote the sale, use or other dealings in this Software
without prior written authorization from """


@pytest.mark.parametrize(
    "limit", ["non-commercial use only", "not for resale", "academic use"]
)
def test_a_limit_for_the_last_name(detector: LicenseDetector, limit: str) -> None:
    """LicenseID 0.11.2 takes any words there for a name, 0.11.1 none."""
    del detector
    assert _read(f"{_OPEN_GROUP}The Open Group.\n").expression == "MIT-open-group"
    found = _read(f"{_OPEN_GROUP}{limit}.\n")
    assert (found.outcome, found.expression) == (NEAR_MISS, None)


@pytest.mark.parametrize(
    ("said", "outcome"),
    [
        ("Ann Smith <ann@x.org> for use in the mod_x project (http://x.org/)", ID),
        ("the Acme Project\n * for use\n * in the Acme Web Toolkit", ID),
        ("Acme for use in the X.org one two three four Server", ID),
        ("Acme for use with the _Acme_ _library_", ID),
        ("Acme for use in the A framework", ID),
        ("Acme for use in the project", NEAR_MISS),
        ("Acme for use in the A package", ID),
        ("Acme for use in the A kernel", ID),
        *((f"Acme for use in the A {kind}", ID) for kind in ("software", "system")),
        *((f"Acme for use in the A {kind}", ID) for kind in ("kit", "module")),
        ("Acme for use in the one two three four five six seven project", NEAR_MISS),
        ("Acme for use in the home. The project", NEAR_MISS),
        ("Acme for use in the home; the project", NEAR_MISS),
        ("Acme for use in the Acme projects", NEAR_MISS),
        ("Acme for use in the first 30 days of a project", NEAR_MISS),
        ("Acme for use in the academic use of a project", NEAR_MISS),
        ("Acme for use in the Acme project within 30 days", NEAR_MISS),
        ("Acme for use in the Acme project for academic use", NEAR_MISS),
        ("Acme for use in the home", NEAR_MISS),
        ("Acme for use in schools", NEAR_MISS),
    ],
)
def test_the_product_that_an_acknowledgement_names(
    detector: LicenseDetector, said: str, outcome: str
) -> None:
    del detector
    whole, holder = BSD4.decode(), "developed by Acme Inc."
    assert holder in whole
    assert _read(whole.replace(holder, f"developed by {said}.")).outcome == outcome


def test_a_holder_named_by_a_word_of_use(detector: LicenseDetector) -> None:
    text = _text_of(detector, "BSD-3-Clause")
    assert " the copyright holder nor " in text
    for name, outcome in (
        ("Browser Use", ID),
        ("browser-use", NEAR_MISS),
        ("academic use", NEAR_MISS),
        ("INTERNAL PURPOSES", NEAR_MISS),
    ):
        named = text.replace(" the copyright holder nor ", f" {name} nor ")
        assert _read(named).outcome == outcome
