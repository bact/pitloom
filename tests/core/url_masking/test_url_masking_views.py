# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests of the views the detector masks: a view said to be sliced from
the text is in it, and the memory the detector takes on many views.

See also: test_url_masking_hits.py (each view's time) and
test_url_masking_substrings.py (the search for the other views) in this
folder.
"""

from __future__ import annotations

import tracemalloc

import pytest

from pitloom.core.url_masking import find_url_credentials
from pitloom.core.url_masking._hits import iter_hits
from tests.core.url_masking.test_url_masking_hits import _SHAPES

#: Values whose views are slices of them or not: dropped characters (a
#: format character, a tab), a decode, a PURL, a requirement, an enclosing
#: pair.
_VALUES = [
    "urn:x:https://u1:p@h/b:https://u2:p@h/c",
    "urn:x:https://u1:p\u200b@h/b:https://u2:p@h/c",
    "https://h/x?token=a&n=https%3A%2F%2Fu%3Ap%40h",
    "https://h/x\t?token=a",
    "pkg:g/x@1?u=https://u:p@h&v=%2Fx%3Ftoken%3D1#sub/https://u:p@h",
    "n @ https://u:p@h/x.whl",
    "<https://u:p@h/x>",
    "\ufeffhttps://u:p@h/x",
]


@pytest.mark.parametrize("embedded", [True, False], ids=["embedded", "whole"])
def test_a_sliced_view_is_in_the_text(embedded: bool) -> None:
    """Every hit marked as sliced has its view in the text as given, on
    each value above and each timed shape at small sizes; the values
    above hold both kinds of view."""
    texts = _VALUES + [make(n) for make in _SHAPES.values() for n in (17, 160)]
    kinds: set[bool] = set()
    for text in texts:
        for hit in iter_hits(text, scp=True, account=False, embedded=embedded):
            kinds.add(hit.sliced)
            assert not hit.sliced or hit.view in text, (text, hit.view)
    assert kinds == {True, False}


#: The text of the memory check: many distinct URLs, each a view.
_WITNESS = "urn:x:" + "".join(f"https://u{i}:p@h/{'b' * 200}:" for i in range(1220))
#: The most traced memory the check allows, per character of the text: the
#: detector took about 4.4 bytes, and 210 when it built a trie of every
#: view.
_BYTES_PER_CHARACTER = 16


def test_many_views_take_memory_linear_in_the_text() -> None:
    """At 256 KiB of distinct URLs read as an identifier, the traced peak
    stays under :data:`_BYTES_PER_CHARACTER` times the text's length."""
    assert len(_WITNESS) > 256_000
    found, peak = _traced_peak(_WITNESS)
    assert found == 1220
    assert peak < _BYTES_PER_CHARACTER * len(_WITNESS), peak


def _traced_peak(text: str) -> tuple[int, int]:
    """The findings of *text*, read as an identifier, and the traced peak."""
    tracemalloc.start()
    try:
        found = find_url_credentials(text, embedded=True)
        return len(found), tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


#: A text whose every view a decode made, so each is searched for: URLs
#: encoded once, each with a value encoded five times deeper.
_DECODED = "https://h/?" + "".join(
    f"a=https:%2F%2Fu{i}:p@h%2F" + "%252525252541" * 15 + "&" for i in range(570)
)
#: The most traced memory allowed per character of :data:`_DECODED`: the
#: detector took about 54 bytes (the trie of the views, about 15 bytes per
#: state, and the decoded views), 906 with a dictionary entry per state.
_DECODED_BYTES_PER_CHARACTER = 80


def test_views_searched_for_take_memory_linear_in_the_text() -> None:
    """At 125 KB of views each searched for, the traced peak stays under
    :data:`_DECODED_BYTES_PER_CHARACTER` times the text's length."""
    found, peak = _traced_peak(_DECODED)
    assert found == 5701
    assert peak < _DECODED_BYTES_PER_CHARACTER * len(_DECODED), peak
