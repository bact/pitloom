# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A limit beside the texts of several licences in one file leaves the licence stated
open; the words of another copy of one of those texts do not.

See also: tests/extract/test_license_limits_outside.py (a file with one licence).
"""

from __future__ import annotations

import importlib
import logging
import time
from dataclasses import replace
from functools import partial
from pathlib import Path

import pytest

from pitloom.extract import _license_texts_held as held
from pitloom.extract._license_further_terms import has_terms_outside
from pitloom.extract._license_limits import LIBRARY_WORDS, restricts
from pitloom.logging_config import detail_lines
from tests._installed_dependency import install, library_graph, package_id
from tests._root_licence import APACHE_TEXT, LGPL3_TEXT, MIT_TEXT, ROUTES, Sources, said

pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).parents[1] / "fixtures" / "license-texts"
_MIT = MIT_TEXT.decode().replace("\r\n", "\n")
_APACHE = APACHE_TEXT.decode().replace("\r\n", "\n")
_LGPL3 = LGPL3_TEXT.decode().replace("\r\n", "\n")
_GPL2 = (_TEXTS / "pylint-4.1.1-LICENSE").read_bytes().decode().replace("\r\n", "\n")
_BOTH = ["Apache-2.0", "MIT"]
_LIMIT = "Not for commercial use."
#: Each file by where ``@`` stands in it.
_PLACES = {
    "before": f"@\n\n{_MIT}\n\n{_APACHE}",
    "between": f"{_MIT}\n\n@\n\n{_APACHE}",
    "after": f"{_APACHE}\n\n{_MIT}\n\n@\n",
    "list": f"# Foo\n\n{_MIT}\n\n# Bar, a bundled part\n\n@\n\n{_APACHE}\n\n# End\n",
}
#: Words of the text of Apache-2.0.
_NOTICE = (
    "The contents of the NOTICE file are for informational purposes only and do not"
    " modify the License."
)


def _concluded(path: Path, route: str, stated: str, text: str) -> list[str]:
    """What a package with *text* as its LICENSE, which states *stated*, concludes."""
    path.mkdir()
    files = {"LICENSE": text.encode()}
    headers = f"License-Expression: {stated}\n"
    if route != "dependency":
        sources = Sources(f'license = "{stated}"\n', headers, files)
        found = said(ROUTES[route](path, sources))
    else:
        install(path / "site", headers, {"licenses/LICENSE": files["LICENSE"]})
        with pytest.MonkeyPatch.context() as patch:
            patch.syspath_prepend(str(path / "site"))
            importlib.invalidate_caches()
            graph = library_graph(path, read_files=True)
        found = said(graph, package_id(graph))
    assert found.declared == [stated]
    return found.concluded


@pytest.mark.parametrize("stated", ["MIT", "Apache-2.0 OR MIT"])
@pytest.mark.parametrize("route", [*ROUTES, "dependency"])
def test_a_limit_at_each_place(tmp_path: Path, route: str, stated: str) -> None:
    for name, text in _PLACES.items():
        clean, limited = (text.replace("@", words) for words in ("", _LIMIT))
        assert _concluded(tmp_path / f"{name}-0", route, stated, clean) == [stated]
        assert _concluded(tmp_path / f"{name}-1", route, stated, limited) == []


def test_the_line_says_why(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    text = _PLACES["after"].replace("@", _LIMIT)
    caplog.set_level(logging.INFO)
    for route, level in (("directory", logging.WARNING), ("dependency", logging.INFO)):
        caplog.clear()
        with detail_lines(True):
            _concluded(tmp_path / route, route, "MIT", text)
        lines = [r for r in caplog.records if "holds several" in r.getMessage()]
        assert [one.levelno for one in lines] == [level]
        assert "words beside them that may restrict use" in lines[0].getMessage()
        assert lines[0].getMessage().endswith("none concluded beside MIT")


@pytest.mark.parametrize(
    ("more", "is_limited"),
    [
        ("", False),
        (_NOTICE, False),
        (_NOTICE.replace("informational", "evaluation"), True),
        (_NOTICE.replace("do not modify", "must not sell"), True),
        (f"{_NOTICE} {_LIMIT}", True),
        # further copies than are cut out
        (f"{_APACHE}\n\n" * 6, False),
        (f"{_APACHE}\n\n" * 6 + _LIMIT, True),
    ],
    ids="none same other-use other-end and-limit copies copies-limit".split(),
)
def test_the_words_of_another_copy(more: str, is_limited: bool) -> None:
    text = f"{_MIT}\n\n{_APACHE}\n\n{more}\n"
    assert has_terms_outside(text, _BOTH) is is_limited


@pytest.mark.parametrize(
    ("text", "is_limited"),
    [
        ("a b c d not for e f g h", False),
        ("x a b c d not for e f g h x", False),
        ("x b c d not for e f g h", True),
        ("a b c d not for e f g x", True),
        ("aa b c d not for e f g h", True),
        ("b c d not for e f g h", False),
        ("a b c d not for e f g h not for", True),
    ],
)
def test_how_many_words_are_the_same(text: str, is_limited: bool) -> None:
    assert restricts(text)
    assert restricts(text, ["a b c d, not for e f g h i"]) is is_limited


@pytest.mark.parametrize("words", LIBRARY_WORDS, ids=range(len(LIBRARY_WORDS)))
def test_the_words_of_a_bundled_library(words: str) -> None:
    """Harmless whole, as the library's file has them; not with a word changed."""
    text = f"{_MIT}\n\n{_APACHE}\n\nBar: {words}.\n"
    assert not has_terms_outside(text, _BOTH)
    assert has_terms_outside(f"{text}{_LIMIT}\n", _BOTH)
    # a word that denies, in its sentence, before it or after it
    assert restricts(f"Nobody may say this: {words}.")
    assert restricts(f"{words}, unless Acme objects.")
    assert not restricts(f"Nobody is liable. {words}.\n\nNone.")
    first, *rest, last = words.split()
    for changed in (["acme", *rest, last], [first, *rest, "acme"]):
        assert restricts(" ".join(changed))


def test_a_file_over_the_cap_leaves_it_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = f"{_MIT}\n\n{_APACHE}\n\n{_NOTICE}\n"
    assert _concluded(tmp_path / "a", "directory", "MIT", text) == ["MIT"]
    assert not has_terms_outside(text, _BOTH)
    small = replace(held.FILE_CAP, limit=len(text))
    monkeypatch.setattr(held, "CompareBudget", partial(held.CompareBudget, small))
    assert has_terms_outside(text, _BOTH)


@pytest.mark.parametrize("words", ["", _LIMIT], ids=["clean", "limited"])
@pytest.mark.parametrize(
    ("first", "last", "licences"),
    [
        # the place of the second text, and of the first, takes in the words between
        (_GPL2, _MIT, ["GPL-2.0-only", "MIT"]),
        (_LGPL3, _GPL2, ["LGPL-3.0-only", "GPL-2.0-only"]),
    ],
    ids=["second", "first"],
)
def test_words_that_make_a_text_look_changed(
    first: str, last: str, licences: list[str], words: str
) -> None:
    text = f"{first}\n\n{words}\n\n{last}"
    assert has_terms_outside(text, licences) == bool(words)


@pytest.mark.parametrize("unit", ["may not ", f"{_NOTICE} ", f"{_MIT}\n{_NOTICE}\n"])
def test_a_long_file_is_read_in_a_bounded_time(unit: str) -> None:
    text = f"{_MIT}\n\n{_APACHE}\n\n{unit * (100_000 // len(unit))}{_LIMIT}"
    started = time.monotonic()
    assert has_terms_outside(text, _BOTH)
    assert time.monotonic() - started < 30


@pytest.mark.parametrize(
    ("line", "is_limited"),
    [
        (
            "Copyright: Copyright (c) 2013 - 2019, \u0418\u0432\u0430\u043d and Ann.",
            False,
        ),
        ("Copyright: \u0418\u0432\u0430\u043d. Copyright (c) 2019 Ann.", True),
    ],
    ids=["label", "words"],
)
def test_a_name_in_another_script_after_a_label(line: str, is_limited: bool) -> None:
    """A copyright line of a list, as that of the parts pyarrow bundles."""
    assert restricts(f"{line}\nReleased by Ann.\n") == is_limited


@pytest.mark.parametrize(
    ("words", "is_limited"),
    [("", False), ("in any medium, and may not sell it", True)],
    ids=["left-out", "added"],
)
def test_a_text_that_only_lacks_words(words: str, is_limited: bool) -> None:
    """Its own words of limit are the licence's; those that it adds are not."""
    changed = _APACHE.replace("in any medium", words)
    assert changed != _APACHE
    assert has_terms_outside(f"{_MIT}\n\n{changed}", _BOTH) == is_limited


def test_a_limit_inside_a_text_where_each_looks_changed() -> None:
    """The text of Apache-2.0 seems to run into that of the GPL."""
    end = "The hypothetical commands"
    limited = _GPL2.replace(end, f"{_LIMIT}\n\n{end}")
    assert limited != _GPL2
    both = ["Apache-2.0", "GPL-2.0-only"]
    assert not has_terms_outside(f"{_APACHE}\n\n{_GPL2}", both)
    assert has_terms_outside(f"{_APACHE}\n\n{limited}", both)


@pytest.mark.parametrize(
    "end",
    [
        "but it is not legally required by the license terms.",
        "but naturally it is not legally required.",
    ],
    ids=["new", "old"],
)
def test_the_words_of_xz_in_each_release(end: str) -> None:
    """What the law does not require is no denial of what the sentence allows."""
    words = (
        "acknowledging this somewhere in your software is polite (especially if it is"
        f" proprietary, non-free software), {end}"
    )
    assert not restricts(words)
