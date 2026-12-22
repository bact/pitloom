# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The value of a ``code`` or ``model_key`` parameter, which Pitloom keeps
out of each URL, name and version it states (owner ruling, 2026-12-22): no
part of what the text names, and possibly a secret.

One reading (:func:`_values`) for every caller: a parameter starts at a
``?``, ``&``, ``;`` or ``#``, raw or percent-encoded, wherever it stands (in
another's value, in a name with no scheme), and its value runs to the next
``&`` or ``#`` or the end, over a ``;`` and white space. So a text of prose
is never given to it whole: what follows the value would be cut.

See also: :mod:`pitloom.core.url_masking` (the credentials an SBOM states as
written, and what a line masks) and
:mod:`pitloom.export._spdx3_credentials._mask` (which strings are values).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from typing import Final, NamedTuple
from urllib.parse import unquote

from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import (
    URL_AS_PATH_RE,
    holds_url_credentials,
    is_named,
    without_format,
)

__all__ = [
    "holds_mask",
    "mask_located",
    "mask_unkept",
    "mask_value",
    "strip_unkept",
    "without_mint",
]

#: The parameters, as :func:`pitloom.core.url_masking.is_named` reads them.
_UNKEPT: Final = frozenset({"code", "model_key", "modelkey"})
_MASK: Final = "***"
#: A value already masked: the mask, or the mask and what an id or a
#: namespace made of the masked name ends in (its number, its UUID).
_MASKED_RE: Final = re.compile(
    r"\*{3}(?:-\d+|-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})?"
)
#: An encoded ``?``, ``&``, ``;`` or ``#``, however many times encoded.
_ENCODED = r"%(?:25)*(?:3F|26|3B|23)"
#: A delimiter, a name with none in it, and ``=``.
_PARAM_RE: Final = re.compile(
    rf"(?:[?&;#]|(?P<encoded>{_ENCODED}))"
    rf"(?P<name>(?:(?!{_ENCODED})[^?&;#=])*?)(?:=|%(?:25)*3D)",
    re.IGNORECASE,
)
_END_RE: Final = re.compile(r"[&#]|%(?:25)*(?:26|23)")
_ENCODED_PERCENT_RE: Final = re.compile(r"%(?:25)+")
#: What a URL parser deletes anywhere: ``?co\nde=`` is ``?code=``.
_DROPPED: Final = str.maketrans("", "", "\t\r\n")
_SPACES_RE: Final = re.compile(r"[\s+]+")


class _Value(NamedTuple):
    """Where a value stands: after its name, after its ``=``, at its end."""

    named: int
    start: int
    end: int


def _is_unkept(name: str) -> bool:
    """Whether the parameter *name* is one of :data:`_UNKEPT` as a client or
    a reader reads it: percent-decoded, without a character a URL parser or
    a copy drops, compatibility forms folded, a space or ``+`` read as ``-``
    (``gguf-py`` writes ``model-key`` as ``Model Key``), with or without an
    index in brackets."""
    plain = unescape_display_controls_any(name)
    plain = unquote(_ENCODED_PERCENT_RE.sub("%", plain))
    plain = unicodedata.normalize("NFKC", without_format(plain.translate(_DROPPED)))
    plain = _SPACES_RE.sub("-", plain.strip())
    return any(is_named(one, _UNKEPT) for one in (plain, plain.partition("[")[0]))


def _values(text: str) -> Iterator[_Value]:
    """Where each value of *text* stands, in order. After an encoded
    delimiter (a URL in another's query, an id made of a name) a value ends
    at a ``&`` or ``#`` encoded as often, too. Linear."""
    pos = 0
    while (param := _PARAM_RE.search(text, pos)) is not None:
        pos = param.end()
        if not _is_unkept(param["name"]):
            continue
        end = len(text)
        for found in _END_RE.finditer(text, pos):
            if len(found[0]) in (1, len(param["encoded"] or "?")):
                end = found.start()
                break
        yield _Value(param.end("name"), pos, end)
        pos = end


def _rewritten(text: str, spans: list[tuple[int, int]], written: str) -> str:
    """*text* with each of *spans* replaced by *written*."""
    parts: list[str] = []
    done = 0
    for start, end in spans:
        parts += (text[done:start], written)
        done = end
    return "".join(parts) + text[done:]


def mask_unkept(text: str) -> str:
    """*text*, one value, with the value of each ``code`` or ``model_key``
    parameter written ``***``; one that is empty or masked already stays."""
    spans = [
        (at.start, at.end)
        for at in _values(text)
        if at.start < at.end and not _MASKED_RE.fullmatch(text, at.start, at.end)
    ]
    return _rewritten(text, spans, _MASK)


def strip_unkept(text: str) -> str:
    """*text*, one value, with each ``code`` or ``model_key`` parameter
    written as its name alone (``?code=A&id=3`` -> ``?code&id=3``)."""
    return _rewritten(text, [(at.named, at.end) for at in _values(text)], "")


def holds_mask(text: str) -> bool:
    """Whether *text* states a ``code`` or ``model_key`` parameter masked."""
    return any(_MASKED_RE.fullmatch(text, at.start, at.end) for at in _values(text))


def without_mint(text: str) -> str:
    """*text*, an id or a namespace, with each masked value as ``***``
    alone, without the number or UUID that ends it."""
    spans = [
        (at.start, at.end)
        for at in _values(text)
        if _MASKED_RE.fullmatch(text, at.start, at.end)
    ]
    return _rewritten(text, spans, _MASK)


def mask_value(text: str) -> str:
    """*text*, a URL, a name or a version, as Pitloom states it:
    :func:`mask_unkept`, but as written when it holds another credential
    (``?token=``, ``user:pass@``). The SBOM states that one as the source
    does all the same, so the text stays one value, of one fingerprint, to
    warn of, refuse or accept."""
    masked = mask_unkept(text)
    if masked == text:
        return text
    # Under a host too: how the id made of a name with no scheme is read.
    plain = unescape_display_controls_any(text)
    for form in (text, plain, f"https://h/{text}", f"https://h/{plain}"):
        if holds_url_credentials(form, account=True, embedded=True):
            return text
    return masked


def mask_located(text: str) -> str:
    """:func:`mask_value` of *text* where a file's path may stand in place
    of a URL: a path is stated as it is."""
    return mask_value(text) if URL_AS_PATH_RE.match(text.lstrip()) else text
