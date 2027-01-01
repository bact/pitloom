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
parameter, ``#`` or the end, over white space and a ``;`` that starts no
parameter (``?code=S;T``, but ``?code=S;id=1``). So a text of prose is never
given to it whole: what follows the value would be cut.

See also: :mod:`pitloom.core.url_masking` (the credentials an SBOM states as
written, and what a line masks) and
:mod:`pitloom.export._spdx3_credentials._mask` (which strings are values).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Final, NamedTuple
from urllib.parse import unquote

from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import (
    URL_AS_PATH_RE,
    holds_url_credentials,
    is_named,
    is_secret_name,
    masked_given_path,
    without_format,
    without_spaces,
)

__all__ = [
    "SearchText",
    "holds_mask",
    "mask_located",
    "mask_spaced",
    "mask_spaced_beside",
    "mask_unkept",
    "mask_value",
    "masks_remembered",
    "search_text",
    "secret_value_spans",
    "shown_masked",
    "strip_unkept",
    "undo_escapes",
    "unescaped_masked",
    "without_mint",
]

#: The parameters, as :func:`pitloom.core.url_masking.is_named` reads them.
_UNKEPT: Final = frozenset({"code", "model_key", "modelkey"})
_MASK: Final = "***"
#: Of each text that :func:`masks_remembered` is on for, its mask.
_MASKED: ContextVar[dict[str, str] | None] = ContextVar("pitloom_masked", default=None)
#: A value already masked: the mask, or the mask and what an id or a
#: namespace made of the masked name ends in (its number, its UUID).
_MASKED_RE: Final = re.compile(
    r"\*{3}(?:-\d+|-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})?"
)
#: An encoded ``?``, ``&``, ``;`` or ``#``, however many times encoded.
_ENCODED = r"%(?:25)*(?:3F|26|3B|23)"
#: A character of a parameter's name, and its ``=``.
_NAME_CHAR = rf"(?:(?!{_ENCODED})[^?&;#=])"
_EQUALS = r"(?:=|%(?:25)*3D)"
#: A delimiter, a name with none in it, and ``=``.
_PARAM_RE: Final = re.compile(
    rf"(?:[?&;#]|(?P<encoded>{_ENCODED}))(?P<name>{_NAME_CHAR}*?){_EQUALS}",
    re.IGNORECASE,
)
#: Where a value may end: at a ``&`` or ``#``, a ``;`` that starts a
#: parameter, and what ends the value of an encoded or a path one (*raw*) or
#: of one in prose (*space*).
_END_RE: Final = re.compile(
    rf"[&#]|%(?:25)*(?:26|23)|(?:;|%(?:25)*3B)(?={_NAME_CHAR}+?{_EQUALS})"
    r"|(?P<raw>[/?@])|(?P<space>\s)",
    re.IGNORECASE,
)
#: Where a query or a fragment starts, or in prose another text.
_PART_RE: Final = re.compile(r"[?#\s]")
_ENCODED_PERCENT_RE: Final = re.compile(r"%(?:25)+")
#: What a URL parser deletes anywhere: ``?co\nde=`` is ``?code=``.
_DROPPED: Final = str.maketrans("", "", "\t\r\n")
_SPACES_RE: Final = re.compile(r"[\s+]+")
#: An escape of JSON text, or of a source.
_ESCAPE_RE: Final = re.compile(
    r"""\\(?:u([0-9a-fA-F]{4})|x([0-9a-fA-F]{2})|(["\\/]))"""
)


class _Value(NamedTuple):
    """Where a value stands: after its name, after its ``=``, at its end."""

    named: int
    start: int
    end: int


def _plain(name: str) -> str:
    """The parameter *name* as a client or a reader reads it:
    percent-decoded, without a character a URL parser or a copy drops,
    compatibility forms folded, a space or ``+`` read as ``-`` (``gguf-py``
    writes ``model-key`` as ``Model Key``)."""
    plain = unescape_display_controls_any(name)
    plain = unquote(_ENCODED_PERCENT_RE.sub("%", plain))
    plain = unicodedata.normalize("NFKC", without_format(plain.translate(_DROPPED)))
    return _SPACES_RE.sub("-", plain.strip())


def _is_unkept(name: str) -> bool:
    """Whether the parameter *name* (:func:`_plain`) is one of
    :data:`_UNKEPT`, with or without an index in brackets."""
    plain = _plain(name)
    return any(is_named(one, _UNKEPT) for one in (plain, plain.partition("[")[0]))


def _is_secret(name: str) -> bool:
    """Whether the parameter *name* (:func:`_plain`) may hold a secret."""
    return _is_unkept(name) or is_secret_name(_plain(name))


def _is_strong(name: str) -> bool:
    """Whether the parameter *name* (:func:`_plain`) names a secret whatever
    its value."""
    return is_secret_name(_plain(name), weak=False)


def secret_value_spans(
    text: str, *, prose: bool = False, weak: bool = False
) -> Iterator[tuple[int, int]]:
    """The ``(start, end)`` of each value of *text* of a parameter that names
    a secret, or with *weak*, of a ``code`` or ``model_key`` one instead
    (:func:`_values`)."""
    for at in _values(text, _is_unkept if weak else _is_strong, prose=prose):
        yield at.start, at.end


def _end(text: str, param: re.Match[str], prose: bool, inner: bool) -> int:
    """Where the value of *param* in *text* ends (:func:`_values`), one
    *inner* to a path, a query or an id at what goes on with that."""
    pos, encoded = param.end(), param["encoded"]
    if prose and text.startswith(_MASK, pos):
        return pos + len(_MASK)
    for found in _END_RE.finditer(text, pos):
        if found["space"]:
            ends = prose
        elif found["raw"]:
            ends = inner
        else:
            ends = len(found[0]) in (1, len(encoded or "?"))
        if ends:
            return found.start()
    return len(text)


def _values(
    text: str, named: Callable[[str], bool] = _is_unkept, *, prose: bool = False
) -> Iterator[_Value]:
    """Where the value of each parameter of *text* that is *named* so
    stands, in order. After an encoded delimiter (a URL in another's query,
    an id made of a name) a value ends at a delimiter encoded as often, too.
    There, and after a ``;`` of a path (``a;code=S/b?id=2``), it ends at a raw
    ``/``, ``?`` or ``@``, which are of the text around it; in *prose* also at
    white space, and after a mask. Linear."""
    pos = seen = 0
    in_path = True
    while (param := _PARAM_RE.search(text, pos)) is not None:
        for part in _PART_RE.finditer(text, seen, param.start() + 1):
            if prose or not part[0].isspace():
                in_path = part[0].isspace()
        pos, seen = param.end(), param.start() + 1
        if named(param["name"]):
            pos = _end(text, param, prose, in_path or bool(param["encoded"]))
            yield _Value(param.end("name"), param.end(), pos)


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
    (``?token=``, ``user:pass@``; its name read as :func:`_plain` reads it).
    The SBOM states that one as the source does all the same, so the text
    stays one value, of one fingerprint, to warn of, refuse or accept."""
    masked = mask_unkept(text)
    if masked == text:
        return text
    for param in _PARAM_RE.finditer(text):
        if is_secret_name(_plain(param["name"]), weak=False):
            return text
    for form in (text, unescape_display_controls_any(text)):
        if holds_url_credentials(form, account=True, embedded=True):
            return text
    return masked


def mask_located(text: str) -> str:
    """:func:`mask_value` of *text* where a file's path may stand in place
    of a URL: a path is stated as it is."""
    return mask_value(text) if URL_AS_PATH_RE.match(text.lstrip()) else text


def mask_spaced(shown: str) -> str:
    """*shown*, a value as :mod:`pitloom.core.url_masking` masked it for a
    line, with the value of each parameter whose name only :func:`_plain`
    reads as one that may hold a secret (``Access Token``) masked too."""
    spans = [
        (at.start, at.end)
        for at in _values(shown, _is_secret)
        if at.start < at.end and not shown.startswith(_MASK, at.start)
    ]
    return _rewritten(shown, spans, _MASK)


def mask_spaced_beside(shown: str) -> str:
    """:func:`mask_spaced` of *shown*, prose perhaps, when it holds a
    ``code`` or ``model_key`` parameter too: else its ``; token = x at line
    3`` is a sentence, already masked, whose end is kept."""
    return mask_spaced(shown) if any(_values(shown)) else shown


def _unescaped(found: re.Match[str]) -> str:
    """The character the escape *found* stands for; as written when that is
    not printable, so a line gains no control character."""
    code = found[1] or found[2]
    char = chr(int(code, 16)) if code else found[3]
    return char if char.isprintable() else found[0]


def undo_escapes(text: str) -> str:
    """*text* with each escape of a printable character undone, one by one:
    one that is no escape stays, and turns off nothing."""
    for _ in range(4):  # text nested in text, each with its own escapes
        text = _ESCAPE_RE.sub(_unescaped, text)
    return text


@contextmanager
def masks_remembered() -> Iterator[None]:
    """Within the block, :func:`_masked_line` masks a text once: for a caller
    that names one value in several lines. What it remembers, credentials too,
    goes with the block, and is that of one context: a thread has its own."""
    known: dict[str, str] = {}
    token = _MASKED.set(known)
    try:
        yield
    finally:
        _MASKED.reset(token)
        known.clear()  # a copy of the context may outlive the block


def _masked_line(text: str) -> str:
    """*text* as written, with each credential in it masked."""
    known = _MASKED.get()
    if known is not None and (masked := known.get(text)) is not None:
        return masked
    masked = mask_spaced(masked_given_path(mask_unkept(text)))
    if known is not None:
        known[text] = masked
    return masked


def _as_parsed(text: str) -> str:
    """*text* with its escapes undone and without a tab, CR or LF."""
    return without_spaces(undo_escapes(text))


def unescaped_masked(shown: str) -> str:
    """*shown*, text already masked for a line, masked once more with its
    escapes undone (``https\\u003a//u\\u003ap@h``), then as a URL parser reads
    it (``u:\\tp@h:x``); as it is unless that masks more, so a line never hides
    less than *shown* does."""
    settled = None
    for read in (undo_escapes, _as_parsed):
        plain = read(shown)
        if plain == settled:
            continue  # masking it changed nothing
        masked = _masked_line(plain)
        if masked == plain:
            settled = plain
        else:
            shown = masked
    return shown


def shown_masked(text: str) -> str:
    """*text*, a URL, a name, a version or an id, as a line shows it: with
    each credential in it masked, one that only escapes hide too
    (:func:`unescaped_masked`)."""
    return unescaped_masked(_masked_line(text))


class SearchText(NamedTuple):
    """A *text* with the value of each parameter that may hold a secret
    masked: where each mask stands (*masks*), and where each that hides a
    value, or an empty one, does (*valued*), both in order."""

    text: str
    masks: list[int]
    valued: list[int]


def search_text(text: str) -> SearchText:
    """*text*, prose too, to look a masked value up in: a value ends at
    white space as well, and a mask in *text* hides none."""
    parts: list[str] = []
    masks: list[int] = []
    valued: list[int] = []
    done = size = 0
    for at in _values(text, _is_secret, prose=True):
        parts += (text[done : at.start], _MASK)
        size += at.start - done
        masks.append(size)
        if text[at.start : at.end] != _MASK:
            valued.append(size)
        size += len(_MASK)
        done = at.end
    return SearchText("".join(parts) + text[done:], masks, valued)
