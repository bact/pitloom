# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file with the Commons Clause is read as no listed licence.

See also: test_license_own_words.py (the other words that restrict).
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from pitloom.extract._license_commons_clause import names_commons_clause
from pitloom.extract._license_statement import (
    ID,
    NO_MATCH,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_match import read_license_text
from tests._root_licence import APACHE_TEXT, MIT_TEXT, ROUTES, Sources, folded, said

pytestmark = pytest.mark.platform

_MIT = MIT_TEXT.decode()
_APACHE = APACHE_TEXT.decode()
_CLAUSE = (
    '"Commons Clause" License Condition v1.0\n\n'
    "The Software is provided to you by the Licensor under the License, as defined "
    "below, subject to the following condition.\n\n"
    "Without limiting other conditions in the License, the grant of rights under the "
    "License will not include, and the License does not grant to you, the right to "
    "Sell the Software.\n"
)
_TAG = "SPDX-License-Identifier: "


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("MIT with Commons Clause", True),
        ("the \u201cCommons\n * Clause\u201d condition", True),
        ("LicenseRef-Commons-Clause-1.0", True),
        ("COMMONS_CLAUSE", True),
        ("__Commons Clause__, _Commons Clause_", True),
        ("__Creative Commons Clause__, _creative_ commons clause", False),
        ("uncommons clause", False),
        ("a Creative Commons clause", False),
        ("a creative-commons clause", False),
        ("the commons has a clause", False),
        ("MIT + CommonsClause", True),
        ("Commons <!-- x --> Clause", True),
        ("<b>Creative</b> <b>Commons</b> clause, creative&nbsp;commons clause", False),
        ("Commons&nbsp;Clause, Commons&#160;Clause", True),
        ('<b>Commons</b> <b class="c">Clause</b>', True),
        ("commons clauses", False),
        (_MIT, False),
    ],
)
def test_what_names_the_clause(text: str, names: bool) -> None:
    assert names_commons_clause(text) is names


@pytest.mark.parametrize(
    ("text", "outcome", "expression"),
    [
        (f"{_MIT}\n{_CLAUSE}", NO_MATCH, None),
        (f"{_CLAUSE}\n{_MIT}", NO_MATCH, None),
        (f"MIT License with the Commons Clause\n\n{_MIT}", NO_MATCH, None),
        (f"{_APACHE}\n{_CLAUSE}", NO_MATCH, None),
        (_CLAUSE, NO_MATCH, None),
        (f"{_TAG}MIT\n\n{_CLAUSE}", NO_MATCH, None),
        (
            f"{_TAG}MIT AND LicenseRef-Commons-Clause\n\n{_MIT}\n{_CLAUSE}",
            ID,
            "MIT AND LicenseRef-Commons-Clause",
        ),
        (f"{_MIT}\n{_CLAUSE}\n{_APACHE}", NO_MATCH, None),
        (f"{_MIT}\nIcons: a Creative Commons clause of their own.\n", ID, "MIT"),
    ],
    ids=(
        "below above title apache alone tag tag-of-the-clause two-texts creative"
    ).split(),
)
def test_a_text_with_the_clause(
    text: str, outcome: str, expression: str | None
) -> None:
    found = read_statement(text, StatementSource("LICENSE", "LICENSE"))
    assert found is not None
    assert (found.outcome, found.expression) == (outcome, expression)
    assert read_license_text(text).expression == expression


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("stated", "bundled"), [("MIT", ""), ("", ""), ("MIT", _APACHE)]
)
def test_none_is_concluded_on_any_route(
    tmp_path: Path, route: str, stated: str, bundled: str
) -> None:
    text = f"{_MIT}\n{_CLAUSE}\n{bundled}"
    sources = Sources(
        f'license = "{stated}"\n' if stated else "",
        f"License-Expression: {stated}\n" if stated else "",
        {"LICENSE": text.encode()},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert found.declared == [stated or text.strip()]
    assert not found.concluded


_CLASSIFIER = "License :: OSI Approved :: MIT License"


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("has_file", [True, False], ids=["file", "classifier"])
@pytest.mark.parametrize(
    ("value", "is_concluded"),
    [
        (f"{_MIT}\n{_CLAUSE}", False),
        ("MIT License with the following:\nnon-commercial use only", False),
        ("Ask Ann\nfor the terms", False),
        ("Commons Clause", False),
        ("MIT License\nsee LICENSE", True),
        ("See the LICENSE file\nfor details.", True),
        ("MIT License\nfor students only", False),
    ],
    ids="clause limit unknown clause-alone name file students".split(),
)
def test_a_licence_text_in_the_metadata(
    tmp_path: Path, route: str, has_file: bool, value: str, is_concluded: bool
) -> None:
    """A value of several lines may be further terms, as a file may. A build writes the
    text of a file in such a header, and beside another file none is concluded."""
    sources = Sources(
        f'license = {{text = """{value}"""}}\n'
        + ("" if has_file else f'classifiers = ["{_CLASSIFIER}"]\n'),
        folded(value.encode()) + ("" if has_file else f"Classifier: {_CLASSIFIER}\n"),
        {"LICENSE": MIT_TEXT} if has_file else {},
    )
    found = said(ROUTES[route](tmp_path, sources))
    if route not in ("directory", "hook") and has_file:
        is_concluded = False
    assert found.concluded == (["MIT"] if is_concluded else [])
    assert (value.strip() in found.declared) is not is_concluded


def test_a_long_text_takes_no_longer() -> None:
    start = time.monotonic()
    for unit in (
        "commons ",
        "commons-",
        "commons<b ",
        "commons<b>",
        "&nbsp;",
        "creative ",
    ):
        names_commons_clause(f"commons{unit * 100_000}")
    assert time.monotonic() - start < 10
