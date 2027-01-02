# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence file with a changed text of the licence stated beside the whole text
of another: a near miss, on each route; and what must not become one.

See also: test_license_text_of_all_stated.py (several whole texts) and
tests/extract/test_license_compare_budget.py (what is compared, and its cap).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.extract import _license_root_changed
from pitloom.messages.files import Cap
from tests._code_records import coded
from tests._root_licence import APACHE_TEXT, MIT_TEXT, ROUTES, Sources, said
from tests.assemble._license_texts import BSD1, BSD2, BSD3, BSD4, ISC, MIT_0

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_SENTENCE = b"The Software may not be used for commercial purposes."


def _stated(value: str, files: dict[str, bytes]) -> Sources:
    return Sources(f'license = "{value}"\n', f"License-Expression: {value}\n", files)


def _with(text: bytes, old: bytes, new: bytes) -> bytes:
    changed = text.replace(old, new, 1)
    assert changed != text
    return changed


#: The text of MIT, and a clause.
_X11 = (
    MIT_TEXT
    + b"""
Except as contained in this notice, the name of the X Consortium shall not be used
in advertising or otherwise to promote the sale, use or other dealings in this
Software without prior written authorization from the X Consortium.
"""
)
_MANY = b"Ann Example, Bob Example, Carol Example, Dan Example and all others\n"
_NO_FEE = b"""The Software shall not be used to train machine learning models, nor shall
it be used in any product that is sold for a fee, without the prior written permission
of the author.

"""


def _line(text: bytes) -> bytes:
    return b" ".join(text.split())


_CHANGED_MIT = _with(
    MIT_TEXT, b"The above copyright", _SENTENCE + b"\n\nThe above copyright"
)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("is_first", [False, True], ids=["after", "before"])
def test_a_changed_text_beside_one_other_is_not_concluded(
    tmp_path: Path, route: str, is_first: bool, caplog: pytest.LogCaptureFixture
) -> None:
    pair = [_CHANGED_MIT, ISC]
    text = b"\n\n".join(pair if is_first else reversed(pair))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, _stated("MIT", {"LICENSE": text})))
    assert (found.declared, found.concluded) == (["MIT"], [])
    (line,) = [m for c, m in coded(caplog) if c == "license-ambiguous/near-miss"]
    assert "closest to MIT" in line and _SENTENCE.decode().rstrip(".") in line
    assert "holds the text of none" not in caplog.text


@pytest.mark.parametrize("is_first", [False, True], ids=["after", "before"])
@pytest.mark.parametrize(
    ("stated", "text", "beside"),
    [
        ("BSD-3-Clause", _with(BSD3, b"must retain", b"must not retain"), BSD1),
        ("BSD-3-Clause", _with(BSD3, b"must retain", b"must not retain"), ISC),
        ("BSD-3-Clause", _with(BSD3, b"must retain", b"must not retain"), MIT_TEXT),
        ("BSD-3-Clause", _with(BSD3, b"must retain", b"must not retain"), MIT_0),
        ("BSD-3-Clause", _with(BSD3, b"are permitted", b"are not permitted"), BSD2),
        ("BSD-2-Clause", _with(BSD2, b"are permitted", b"are not permitted"), BSD4),
        # where a name may stand, which only LicenseID's own reading marks
        ("BSD-3-Clause", _with(BSD3, b"Neither the name", b"The name"), ISC),
        ("BSD-3-Clause", _with(BSD3, b"Neither the name", b"The name"), BSD1),
        ("MIT OR ISC", _CHANGED_MIT, ISC),
        ("BSD-2-Clause OR MIT", BSD2, _CHANGED_MIT),
        # a term added where JSON has one
        ("MIT", _with(MIT_TEXT, b"THE SOFTWARE IS", _NO_FEE + b"THE SOFTWARE IS"), ISC),
        # on one line, the words of the text above are counted with it
        (
            "BSD-3-Clause",
            _line(BSD2),
            _line(_with(BSD3, b"are permitted", b"are not permitted")),
        ),
        ("BSD-3-Clause", _line(BSD2), _line(_with(BSD3, b"Neither the", b"The"))),
        # LicenseID gives the other text as the licence of the whole file
        ("MIT", _CHANGED_MIT, APACHE_TEXT),
        # the other text is a changed one too
        (
            "ISC",
            _with(ISC, b"is hereby", b"is not hereby"),
            _with(BSD3, b"must", b"may"),
        ),
        # a part of the text is closer to that of MIT, which does not have the rest
        (
            "X11",
            _with(_with(_X11, b"is hereby", b"is not hereby"), b"shall not", b"shall"),
            ISC,
        ),
    ],
    ids="1 ISC MIT MIT-0 2 4 name-ISC name-1 one-of-two two-of-two term line line-name "
    "Apache changed X11".split(),
)
def test_one_word_changed_beside_a_like_text(
    tmp_path: Path, stated: str, text: bytes, beside: bytes, is_first: bool
) -> None:
    pair = [text, beside] if is_first else [beside, text]
    sources = _stated(stated, {"LICENSE": b"\n\n".join(pair)})
    assert said(ROUTES["directory"](tmp_path, sources)).concluded == []


@pytest.mark.parametrize(
    ("stated", "text"),
    [
        ("BSD-3-Clause", BSD2),
        ("BSD-3-Clause", BSD2 + b"\n\n" + ISC),
        ("BSD-2-Clause", BSD1 + b"\n\n" + BSD1),
        ("MIT", MIT_0),
        ("MIT", ISC + b"\n\n" + APACHE_TEXT),
        # the changed text is of code the package bundles
        ("MIT", ISC + b"\n\n" + _with(BSD3, b"must retain", b"must not retain")),
        ("BSD-3-Clause", _with(BSD2, b"must retain", b"must not retain") + ISC),
        ("BSD-2-Clause", _with(BSD3, b"must retain", b"must not retain") + ISC),
        ("MIT", _with(MIT_0, b"is hereby", b"is not hereby") + ISC),
        # the text of the one stated is part of the changed text
        ("MIT", _with(_X11, b"is hereby", b"is not hereby") + ISC),
        ("MIT", _with(_X11, b"shall not be", b"shall be") + ISC),
        ("MIT", _X11),
    ],
    ids="like like-and-other copies MIT-0 others bundled 2 3 bundled-MIT-0 X11-start "
    "X11-end X11".split(),
)
def test_another_licence_s_text_is_no_near_miss_of_the_one_stated(
    tmp_path: Path, stated: str, text: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        said(ROUTES["directory"](tmp_path, _stated(stated, {"LICENSE": text})))
    assert "license-ambiguous/near-miss" not in [c for c, _ in coded(caplog)]
    assert f"closest to {stated}" not in caplog.text


@pytest.mark.parametrize("route", ROUTES)
def test_a_changed_text_of_a_like_licence_leaves_no_conclusion(
    tmp_path: Path, route: str
) -> None:
    """It has words that restrict, and may be of the package or of code it bundles,
    whose own text is whole."""
    bundled = _with(BSD2, b"must retain", b"must not retain") + b"\n\n" + ISC
    sources = _stated("BSD-3-Clause", {"LICENSE": BSD3, "LICENSE-libs": bundled})
    assert said(ROUTES[route](tmp_path, sources)).concluded == []


@pytest.mark.parametrize("route", ROUTES)
def test_each_of_two_like_texts_is_whole(tmp_path: Path, route: str) -> None:
    """The text of X11 holds that of MIT, with a clause more."""
    sources = _stated("MIT AND X11", {"LICENSE.1": MIT_TEXT, "LICENSE.2": _X11})
    found = said(ROUTES[route](tmp_path, sources))
    assert (found.concluded, found.conflicts) == (["MIT AND X11"], [])


def test_a_copyright_line_above_a_changed_text_is_no_difference(tmp_path: Path) -> None:
    """A text that LicenseID ranks next (``BSD-2-Clause-pos-unchanged``) reaches the
    line above, and that of the licence does not."""
    text = BSD2.replace(b"AUTHOR", b"COPYRIGHT HOLDER").replace(b"Ann Example\n", _MANY)
    text = _with(text, b"2. ", _SENTENCE + b"\n2. ") + b"\n\n" + ISC
    sources = _stated("BSD-2-Clause", {"LICENSE": text})
    assert said(ROUTES["directory"](tmp_path, sources)).concluded == []


@pytest.mark.parametrize("stated", ["MIT OR BSL-1.0", "BSL-1.0 OR MIT"])
def test_the_line_names_the_licence_that_was_changed(
    tmp_path: Path, stated: str, caplog: pytest.LogCaptureFixture
) -> None:
    sources = _stated(stated, {"LICENSE": _CHANGED_MIT + b"\n\n" + ISC})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert said(ROUTES["directory"](tmp_path, sources)).concluded == []
    (line,) = [m for c, m in coded(caplog) if c == "license-ambiguous/near-miss"]
    assert "closest to MIT" in line


@pytest.mark.parametrize(
    ("new", "concluded"),
    [(b"must retain", ["BSD-2-Clause"]), (b"need not retain", [])],
    ids=["whole", "changed"],
)
def test_a_tie_whose_words_are_changed_is_not_settled(
    tmp_path: Path, new: bytes, concluded: list[str]
) -> None:
    """LicenseID ranks the changed text alike with ``BSD-2-Clause-pos-unchanged``."""
    text = BSD2.replace(b"must retain", new)
    sources = _stated("BSD-2-Clause", {"LICENSE": text})
    assert said(ROUTES["directory"](tmp_path, sources)).concluded == concluded


@pytest.mark.parametrize("text", [_CHANGED_MIT, MIT_TEXT], ids=["changed", "whole"])
@pytest.mark.parametrize("route", ROUTES)
def test_a_text_past_the_cap_leaves_none_concluded(
    tmp_path: Path,
    route: str,
    text: bytes,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A whole text of the licence stated that was not compared settles nothing."""
    text += b"\n\n" + ISC
    limit = len(text) // 2
    cap = Cap(limit, "character", "per-package-license-comparison")
    monkeypatch.setattr(_license_root_changed, "PACKAGE_CAP", cap)
    sources = _stated("MIT", {"LICENSE": text})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = ROUTES[route](tmp_path, sources)
    assert said(graph).concluded == []
    (line,) = [m for c, m in coded(caplog) if c == "over-cap"]
    assert line.endswith(
        "LICENSE: comparing its texts with that of MIT goes over the "
        f"{limit}-character per-package-license-comparison cap; not compared, none "
        "concluded"
    )
    assert "Reason: over-license-file-limit" in str(graph)
    assert "several-texts" not in [c for c, _ in coded(caplog)]
