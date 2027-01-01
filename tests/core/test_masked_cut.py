# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A value of which only the start is kept is not cut inside a credential
(:mod:`pitloom.core.masked_cut`), at every place that keeps one.

See also: tests/logging/test_credential_sinks_cut.py (a message's own cuts).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable

import pytest

from pitloom.assemble.spdx3._license_elements import element_name
from pitloom.core.masked_cut import MASKED_AHEAD, masked_start, masked_window
from pitloom.core.model_name_cap import MAX_MODEL_NAME_CHARS, cap_model_name
from pitloom.extract.ai_model import crfsuite, hdf5
from pitloom.extract.ai_model.hdf5_config import RAW_CONFIG_CHARS
from pitloom.extract.authors import AUTHOR_FIELD_MAX_CHARS, author_pairs
from pitloom.extract.remote._card_description import (
    MAX_DESCRIPTION_CHARS,
    card_paragraph,
)

#: What a text cut inside a credential ends with.
_ENDS = "See https://***"


def _text(cut: int, tail: str = " is where the rest of this text goes on") -> str:
    """A text of more than *cut* characters whose URL's made-up password
    stands on both sides of character *cut*."""
    head = "See https://reader:"
    text = "Words. " * ((cut - 40) // 7) + head
    text += "made-up-" * ((cut - len(text)) // 8 + 4) + "@host.example/x" + tail
    assert text.index("@") > cut > text.index(head) + len(head) + 3
    return text


def _card(text: str) -> str:
    found = card_paragraph(f"---\nlicense: mit\n---\n\n{text}\n")
    assert found is not None and found.cut
    return found.text


def _raw_config(text: str) -> str:
    # pylint: disable-next=protected-access
    return hdf5._record_raw_config(text, "m.h5", {})


@pytest.mark.parametrize(
    ("kept", "cut"),
    [
        (lambda text: masked_start(text, 90), 90),
        (cap_model_name, MAX_MODEL_NAME_CHARS - 12),
        # pylint: disable-next=protected-access
        (lambda text: crfsuite._description((text,)) or "", 61),
        (element_name, 57),
        (_card, MAX_DESCRIPTION_CHARS),
        (_raw_config, RAW_CONFIG_CHARS),
    ],
    ids=["helper", "model-name", "label", "licence", "card", "keras-config"],
)
def test_a_password_the_cut_splits_is_masked(
    kept: Callable[[str], str], cut: int
) -> None:
    text = _text(cut)
    shown = kept(text)
    assert "made-up" not in shown and "reader" not in shown
    assert shown.split("...")[0].endswith(_ENDS)
    # No mask where the same text holds no credential.
    assert "***" not in kept(text.replace("@", "-"))


def test_an_author_field_over_its_cap_has_its_password_masked() -> None:
    """A made-up password that holds a comma: what stands before the comma
    is an entry of its own, once the cut takes the ``@`` away."""
    head = "Ann Lee <ann@host.example>, https://reader:made-up"
    text = "x" * (AUTHOR_FIELD_MAX_CHARS - len(head) - 7) + ", " + head
    text += ",made-up@host.example/x, Bob"
    assert text.index("up@") > AUTHOR_FIELD_MAX_CHARS > text.index(",made-up@")
    pairs = author_pairs(None, text, splits=[], quiet=True)
    assert ("Ann Lee", "ann@host.example") in pairs
    assert "made-up" not in str(pairs) and "reader" not in str(pairs)


def test_a_value_within_its_limit_is_kept_as_written() -> None:
    text = _text(90)
    assert masked_start(text, len(text)) == text
    assert cap_model_name(text) == element_name(text[:60]) + text[60:] == text


#: A credential that still reads as one, then one the end of the text splits.
_TWO = "https://h.example/?token=made-up-1 and https://reader:made-up-2@host.example/x"
_BEFORE = _TWO[: _TWO.index("reader")]


@pytest.mark.parametrize(
    ("text", "keep", "kept"),
    [
        ("ratio 3:4, ann@host.example, a=b " * 9, 50, None),
        (_TWO, _TWO.index("-1"), None),
        (_TWO, _TWO.index("reader"), None),
        (_TWO, _TWO.index("reader") + 1, f"{_BEFORE}*"),
        (_TWO, _TWO.index("@"), f"{_BEFORE}***"),
        (_TWO, _TWO.index("@host") + 5, None),
        # The masker finds another credential in the split one.
        ("See https://reader:made?token=made-up@host.example/x", 36, _ENDS),
    ],
    ids=["none", "in-token", "before", "one-in", "split", "after", "changed"],
)
def test_only_a_credential_the_cut_splits_is_masked(
    text: str, keep: int, kept: str | None
) -> None:
    """One that stands before the cut is left for the check of the SBOM,
    which warns of it or refuses it."""
    assert masked_start(text, keep) == (text[:keep] if kept is None else kept)


def test_the_masker_reads_a_bounded_part() -> None:
    """The end of a credential is found up to :data:`MASKED_AHEAD`
    characters after the cut; what follows is not read."""
    url = "https://reader:made-up@host.example/x "
    text = url + "y" * (MASKED_AHEAD + 10 - len(url)) + url
    masked, rest = masked_window(text, 10)
    assert masked.startswith("https://***:***@") and masked.endswith("y")
    assert rest == url


def test_a_second_url_does_not_move_into_the_part_kept() -> None:
    """Long credentials, masked, leave room; what the masker read only in
    part is not shown there."""
    text = f"https://reader:{'made-up-' * 500}@host.example/x " * 9
    assert masked_start(text, 500) == "https://***"


def test_the_first_line_of_a_licence_is_read_alone() -> None:
    """An address in a later line does not make a credential of the URL that
    ends the first."""
    name = "Acme licence, see https://acme.example"
    assert element_name(f"{name}\nMail legal@acme.example") == name


def _name(password: str, end: str, length: int = 2000) -> str:
    return f"https://reader:{password}@host.example/{'n' * length}{end}"


def test_a_name_that_holds_a_whole_credential_is_cut_as_written() -> None:
    name = _name("made-up", "a")
    digest = hashlib.sha256(name.encode()).hexdigest()[:8]
    cut = cap_model_name(name)
    assert cut == f"{name[: MAX_MODEL_NAME_CHARS - 12]}...~{digest}"
    assert len(cut) == MAX_MODEL_NAME_CHARS
    assert cut == cap_model_name(cut)
    assert cut != cap_model_name(_name("other", "a"))


def test_the_digest_of_a_name_cut_in_a_credential_is_of_the_masked_name() -> None:
    long = "made-up-" * 200
    masked = _name(long, "a").replace(f"reader:{long}", "***:***")
    digest = hashlib.sha256(masked.encode()).hexdigest()[:8]
    cut = cap_model_name(_name(long, "a"))
    assert cut == f"https://***...~{digest}" == cap_model_name(_name(long + "x", "a"))
    assert cut != cap_model_name(_name(long, "b"))
