# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests of the memory the detector takes on many views.

See also: test_url_masking_hits.py (each view's time) in this folder.
"""

from __future__ import annotations

import tracemalloc

import pytest

from pitloom.core.url_masking import find_url_credentials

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


#: Texts of many views, to the number of findings: URLs encoded once, each with
#: a value encoded five times deeper, each view made by a decode; and user
#: information after user information with no scheme.
_MANY = {
    "decoded": (
        "https://h/?"
        + "".join(
            f"a=https:%2F%2Fu{i}:p@h%2F" + "%252525252541" * 15 + "&"
            for i in range(570)
        ),
        5701,
    ),
    "no-scheme": ("".join(f"//u{i}:p@h " for i in range(8_000)), 8_000),
}
#: The most traced memory allowed per character of :data:`_MANY`: the detector
#: took about 54 bytes at most.
_MANY_BYTES_PER_CHARACTER = 80


@pytest.mark.parametrize("name", _MANY)
def test_many_views_of_a_kind_take_memory_linear_in_the_text(name: str) -> None:
    """The traced peak stays under :data:`_MANY_BYTES_PER_CHARACTER` times the
    text's length."""
    text, count = _MANY[name]
    found, peak = _traced_peak(text)
    assert found == count
    assert peak < _MANY_BYTES_PER_CHARACTER * len(text), peak
