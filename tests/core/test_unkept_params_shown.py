# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :func:`pitloom.core.unkept_params.shown_masked` on text with
escapes: a line may hide more than the masking of the text as written, never
less.

See also: tests/core/test_unkept_params.py (the reading of parameters).
"""

from __future__ import annotations

import pytest

from pitloom.core.unkept_params import (
    mask_spaced,
    mask_unkept,
    shown_masked,
    undo_escapes,
)
from pitloom.core.url_masking import masked_given_path
from pitloom.export._spdx3_credentials._places import (
    pointer_text,
)

#: The two halves of a password, a token value and a ``code`` value.
_SECRETS = ("Zq7FIRSTab", "Kw9SECONDcd")
_ESCAPES = (
    *("\\u002f", "\\u0023", "\\u0040", "\\u003a", "\\u003f", "\\u0026"),
    *("\\/", '\\"', "\\\\", "\\x2f", "%2F", "%23", "%40", "%3A", "\\u00", "\\q"),
)
_FIRST, _SECOND = _SECRETS
_BASES = (
    f"https://u:{_FIRST}{_SECOND}@h.example/?code=A",
    f"https://h.example/?token={_FIRST}{_SECOND}",
    f"https://h.example/?code={_FIRST}&id={_SECOND}",
    f"u:{_FIRST}@h.example:o/{_SECOND}",
)


def _as_written(text: str) -> str:
    """*text* as a line showed it before it undid escapes."""
    return mask_spaced(masked_given_path(mask_unkept(text)))


@pytest.mark.parametrize("escape", _ESCAPES, ids=range(len(_ESCAPES)))
@pytest.mark.parametrize("base", range(len(_BASES)))
def test_no_escape_makes_a_line_show_more(base: int, escape: str) -> None:
    text = _BASES[base]
    for at in range(len(text) + 1):
        one = text[:at] + escape + text[at:]
        hidden = [s for s in _SECRETS if s not in undo_escapes(_as_written(one))]
        shown = shown_masked(one)
        assert not [s for s in hidden if s in shown], (at, shown)


@pytest.mark.parametrize(
    "text",
    [
        f"https://u:{_FIRST}\\u002f{_SECOND}@h.example/?code=A",
        f"https://h.example/?token={_FIRST}\\u0023{_SECOND}",
        f"https\\u003a//u\\u003a{_FIRST}@h.example/x",
    ],
    ids=["slash-in-password", "hash-in-token", "hidden-by-escapes"],
)
def test_a_line_shows_no_secret(text: str) -> None:
    shown = shown_masked(text)
    assert not [s for s in _SECRETS if s in shown]


def test_a_plain_credential_in_a_key_hides_an_escaped_one_beside_it() -> None:
    key = f"https://u:{_FIRST}@a.example/ https\\u003a//u\\u003a{_SECOND}@b.example/"
    shown = pointer_text([key], {})
    assert not [s for s in _SECRETS if s in shown]
