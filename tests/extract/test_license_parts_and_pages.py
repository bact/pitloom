# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Another licence of a part, by its name or its page, and a value of several
licences beside the classifiers, on every route.

See also: test_license_short_files.py and test_license_value_names.py.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.extract._license_creative_commons import with_creative_commons_ids
from pitloom.extract._license_words_beside import tells_licence_beside
from pitloom.logging_config import CODE_ATTR
from tests._root_licence import (
    APACHE_TEXT,
    LGPL3_TEXT,
    MIT_TEXT,
    ROUTES,
    Said,
    Sources,
    folded,
    said,
)

pytestmark = pytest.mark.platform

_CC = "https://creativecommons.org/licenses"
_TROVE = "License :: OSI Approved :: "
_APACHE, _MIT = f"{_TROVE}Apache Software License", f"{_TROVE}MIT License"
_LGPL = f"{_TROVE}GNU Library or Lesser General Public License (LGPL)"
_GPL = f"{_TROVE}GNU General Public License (GPL)"
_CODE = "Code is released under the MIT license."


def _sources(value: str, troves: list[str], files: dict[str, bytes]) -> Sources:
    return Sources(
        f'license = {{text = "{value}"}}\nclassifiers = {troves}\n'.replace("'", '"'),
        f"License: {value}\n" + "".join(f"Classifier: {one}\n" for one in troves),
        files,
    )


@pytest.mark.parametrize(
    ("licence", "text", "expected"),
    [
        ("MIT", f"{_CODE} Weights: {_CC}/by-nc/4.0/", False),
        ("MIT", f"Code: MIT\nWeights: {_CC}/by-nc-nd/4.0/legalcode", False),
        ("CC-BY-SA-4.0", f"Data: {_CC}/by-nc-sa/4.0/ Code: {_CC}/by-sa/4.0/", False),
        ("MIT", "MIT. See https://www.gnu.org/licenses/gpl-3.0.html", False),
        ("MIT", "MIT. See https://opensource.org/licenses/MIT", True),
        ("MIT", "MIT. See https://github.com/acme/demo", True),
        ("LGPL-3.0-only", "LGPL v3: https://www.gnu.org/licenses/gpl-3.0.html", True),
        ("CC-BY-4.0", f"{_CC}/by/4.0/deed.en", True),
        ("CC-BY-4.0", f"{_CC}/by/3.0/", False),
        ("CC-BY-4.0", "CC-BY 4.0 NC", False),
        ("CC-BY-SA-4.0", "CC BY 4.0, SA", True),
        ("MIT", f"{_CODE} Weights: Llama 2 Community License Agreement", False),
        ("MIT", f"{_CODE} The dataset has the Gemma terms of use.", False),
        ("MIT", "The code and the weights are under the MIT License.", True),
        ("MIT", f"{_CODE} The weights have the same license.", True),
        ("MIT", f"{_CODE} The weights are at https://example.org/w", True),
        ("MIT", "MIT\n" + "Weights: the MIT License\n" * 20, True),
        ("MIT", "MIT\n" + "Weights: the MIT License\n" * 21, False),
    ],
    ids=(
        "nc-page nc-nd-page two-pages gnu-page own-page no-page lgpl-page deed"
        " version-page nc-after sa-after weights data both same link few many"
    ).split(),
)
def test_a_part_or_a_page(licence: str, text: str, expected: bool) -> None:
    assert tells_licence_beside(text, [licence], []) is expected


def test_the_terms_after_the_version_of_a_creative_commons_licence() -> None:
    found = with_creative_commons_ids("CC BY 4.0 - Non-Commercial, No Derivatives")
    assert found == "CC-BY-NC-ND-4.0"


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("value", ["MIT/Apache", "MIT+Apache"])
def test_a_value_of_two_licences_beside_the_classifiers_of_both(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, value: str
) -> None:
    """``Apache``, which a classifier without an id names too, is no other licence."""
    files = {"LICENSE-MIT": MIT_TEXT, "LICENSE-APACHE": APACHE_TEXT}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, _sources(value, [_MIT, _APACHE], files)))
    assert {"MIT", "Apache-2.0"} <= set(found.declared)
    assert found.concluded == []
    codes = {getattr(one, CODE_ATTR, None) for one in caplog.records}
    assert "metadata-conflict" not in codes


@pytest.mark.parametrize("route", ROUTES)
def test_a_value_passed_over_is_said_and_an_sdist_says_it_no_differently(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str
) -> None:
    sources = _sources("LGPL+GPL", [_LGPL, _GPL], {"LICENSE": LGPL3_TEXT})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    other = said(ROUTES["directory"](tmp_path / "other", sources))
    assert found == other
    if route not in ("hook", "dependency"):
        assert any("'LGPL+GPL'" in one.getMessage() for one in caplog.records)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("text", "trove", "expected"),
    [
        ("Released under the MIT License.", _APACHE, True),
        ("This is under the MIT License.\\nSee LICENSE for it.", _APACHE, True),
        ("Licensed under the Apache License.", _MIT, True),
        ("MIT non-commercial", _MIT, False),
        ("Ask us first.\\nCall Ann for a copy.", _MIT, False),
    ],
    ids="mit two-lines apache limit own".split(),
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_text_in_the_metadata_that_is_the_licence_file(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    text: str,
    trove: str,
    expected: bool,
) -> None:
    """One that names another licence than the classifier is in conflict with it; its
    further terms alone are those of the file."""
    data = text.replace("\\n", "\n")
    sources = Sources(
        f'license = {{text = "{text}"}}\nclassifiers = ["{trove}"]\n',
        "License: " + data.replace("\n", "\n        ") + f"\nClassifier: {trove}\n",
        {"LICENSE": data.encode()},
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    codes = {getattr(one, CODE_ATTR, None) for one in caplog.records}
    assert found.concluded == []
    assert ("metadata-conflict" in codes) is expected
    assert bool(found.conflicts) is expected
    if not expected:
        assert found == Said(["MIT"], [], None, [])


def test_two_other_statements_beside_the_text_of_the_file(tmp_path: Path) -> None:
    """The classifiers of an sdist's two files differ, whatever the text says."""
    text = "Ask us first.\nThen wait for the answer.\nThat is all."
    sources = Sources(
        f'license = {{text = """{text}"""}}\nclassifiers = ["{_APACHE}"]\n',
        folded(text.encode()) + f"Classifier: {_MIT}\n",
        {"LICENSE": text.encode()},
    )
    found = said(ROUTES["sdist"](tmp_path, sources))
    assert (found.declared, found.concluded) == (["MIT"], [])
    assert found.conflicts == [["Apache Software License", text, "MIT"]]


def test_a_value_that_both_files_of_an_sdist_have_is_no_conflict(
    tmp_path: Path,
) -> None:
    sources = _sources("MIT / Apache 2.0", [_MIT, _APACHE], {})
    found = said(ROUTES["sdist"](tmp_path, sources))
    assert found == Said(["MIT / Apache 2.0"], [], None, [])
