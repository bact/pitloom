# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The credentials a conflict record holds, one by one, and each place one
of them stands in another string: :class:`Pieces`.

A piece is the user information of a URL or an scp-style address, the value
of a secret parameter, or an access token. A string is read twice, with its
escapes undone and its invisible characters dropped, and then
percent-decoded too, so a normalised, escaped or encoded copy of a piece is
found; the piece is replaced where it stands in the string as written. One
pass over the candidates of a string, each looked up in a set: the time is
linear in the text, however many pieces are held.

See also: :mod:`pitloom.export._spdx3_credentials._conflicts` (the records
the pieces come from).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterator
from typing import Final

from pitloom.core.unkept_params import secret_value_spans
from pitloom.core.url_masking import (
    TOKEN_RE,
    URL_AS_PATH_RE,
    find_url_credentials,
    masked_given_path,
)

__all__ = ["Pieces", "is_one_url"]

_ESCAPE_RE: Final = re.compile(
    r"\\u[0-9a-fA-F]{4}|\\U00(?:0[0-9a-fA-F]|10)[0-9a-fA-F]{4}|\\x[0-9a-fA-F]{2}"
)
_PERCENT_RE: Final = re.compile(r"(?:%[0-9a-fA-F]{2})+")
#: How many times a string is percent-decoded at most.
_ROUNDS: Final = 5
#: A line that may state a credential in an HTTP header or after its scheme.
_HEADER_RE: Final = re.compile(
    r"(?i)(?:authorization|bearer|basic|cookie|api-key|auth-token)\b"
)
#: A word of such a line.
_HEADER_WORD_RE: Final = re.compile(r"[^\s\"'`,;:]+")
#: The fewest characters of a word of a header that is looked for elsewhere.
_HEADER_WORD_MIN: Final = 8
#: What may stand before the user information of a URL.
_OPENER_RE: Final = re.compile(r"//|:/|:\\{1,2}")
#: Where a user information ends at the latest.
_SEGMENT_END_RE: Final = re.compile(r"[/\\\n]")
_SPACE_RE: Final = re.compile(r"\s")
#: A word that may hold ``user:password@host``.
_WORD_RE: Final = re.compile(r"[^\s/\\<>\"'`]+")
#: A URL in prose.
_PROSE_URL_RE: Final = re.compile(rf"{URL_AS_PATH_RE.pattern}[^\s\"'<>`]*")
_SCHEME_RE: Final = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*\Z")
#: What a value may be followed by in a copy that is no part of it.
_TRAIL: Final = "/.,;:)]}>'\""
_USERINFO_MASK: Final = "***:***"
_MASK: Final = "***"

#: A string as read, and of each of its characters where it starts and ends
#: in the string as written; ``None`` while the two are one.
_View = tuple[str, "list[tuple[int, int]] | None"]
#: A part of a view and what replaces it.
_Span = tuple[int, int, str]


def is_one_url(text: str) -> bool:
    """Whether *text* is read whole as a URL, not as prose."""
    text = text.strip()
    return "\n" not in text and URL_AS_PATH_RE.match(text) is not None


def _unescaped(found: str) -> list[tuple[str, int]]:
    """The character of the escape *found*, and how much of it it takes."""
    return [(chr(int(found[2:], 16)), len(found))]


def _decoded(found: str) -> list[tuple[str, int]]:
    """Each character of the percent-encoded bytes *found*, read as UTF-8,
    and how much of *found* it takes."""
    text = bytes.fromhex(found.replace("%", "")).decode("utf-8", "surrogateescape")
    return [(c, 3 * len(c.encode("utf-8", "surrogateescape"))) for c in text]


def _rewritten(
    view: _View, pattern: re.Pattern[str], read: Callable[[str], list[tuple[str, int]]]
) -> _View:
    """*view* with each match of *pattern* as *read* reads it."""
    text, at = view
    if pattern.search(text) is None:
        return view
    chars: list[str] = []
    spans: list[tuple[int, int]] = []
    done = 0

    def place(start: int, end: int) -> tuple[int, int]:
        return (start, end) if at is None else (at[start][0], at[end - 1][1])

    for found in pattern.finditer(text):
        chars.append(text[done : found.start()])
        spans += [place(i, i + 1) for i in range(done, found.start())]
        pos = found.start()
        for char, width in read(found[0]):
            chars.append(char)
            spans.append(place(pos, pos + width))
            pos += width
        done = found.end()
    chars.append(text[done:])
    spans += [place(i, i + 1) for i in range(done, len(text))]
    return "".join(chars), spans


def _visible(view: _View) -> _View:
    """*view* without its invisible characters, but for tabs and line ends."""
    text, at = view
    if text.isprintable():
        return view
    kept = [
        i
        for i, c in enumerate(text)
        if c in "\t\n\r" or unicodedata.category(c) not in ("Cc", "Cf")
    ]
    if len(kept) == len(text):
        return view
    spans = [(i, i + 1) if at is None else at[i] for i in kept]
    return "".join(text[i] for i in kept), spans


def _views(text: str) -> list[_View]:
    """*text* with its escapes undone, and the same percent-decoded when
    that differs."""
    first = _visible(_rewritten((text, None), _ESCAPE_RE, _unescaped))
    view = first
    for _ in range(_ROUNDS):
        decoded = _rewritten(view, _PERCENT_RE, _decoded)
        if decoded[0] == view[0]:
            break
        view = _visible(_rewritten(decoded, _ESCAPE_RE, _unescaped))
    return [first] if view is first else [first, view]


def _openings(text: str) -> Iterator[tuple[int, int, str]]:
    """Each ``(start, at, scheme)`` where a user information may stand after
    a URL's ``//``: to the last ``@`` of the segment, and of its first
    word."""
    for found in _OPENER_RE.finditer(text):
        start = found.end()
        if found[0] == ":/" and text.startswith("/", start):
            start += 1
        end = _SEGMENT_END_RE.search(text, start)
        stop = len(text) if end is None else end.start()
        space = _SPACE_RE.search(text, start, stop)
        head = text[max(0, found.start() - 40) : found.start()]
        scheme = _SCHEME_RE.search(head.removesuffix(":"))
        ats = {text.rfind("@", start, stop)}
        if space is not None:
            ats.add(text.rfind("@", start, space.start()))
        for at in sorted(ats - {-1}):
            yield start, at, "" if scheme is None else scheme[0]


def _words(text: str) -> Iterator[tuple[int, int, str]]:
    """Each ``(start, at, word)`` of a word with ``user:password`` before an
    ``@``, and no ``//``."""
    for found in _WORD_RE.finditer(text):
        word = found[0]
        at = word.rfind("@")
        if at < 0:
            continue
        head = word[:at]
        start = max(head.rfind("="), head.rfind("("), head.rfind("[")) + 1
        if ":" in head[start:]:
            yield found.start() + start, found.start() + at, word[start:]


def _strong(value: str) -> bool:
    """Whether the detector finds a credential in *value*, not only what may
    be one."""
    return any(not f.weak for f in find_url_credentials(value, account=True))


class Pieces:
    """The credentials learnt from the strings of the conflict records."""

    def __init__(self) -> None:
        self.userinfo: set[str] = set()
        self.params: set[str] = set()
        self.tokens: set[str] = set()
        self.words: set[str] = set()

    def learn(self, text: str) -> None:
        """Hold each credential of *text*, a string of a conflict record."""
        for view, _ in _views(text):
            whole = is_one_url(view)
            self._learn_userinfo(view, whole)
            self.tokens.update(found[0] for found in TOKEN_RE.finditer(view))
            self._learn_params(view, whole)
            self._learn_headers(view)

    def _learn_headers(self, view: str) -> None:
        """Hold each word the masker takes out of a header of *view*."""
        for line in view.split("\n"):
            if _HEADER_RE.search(line) is None:
                continue
            shown = masked_given_path(line, line=True)
            kept = set(_HEADER_WORD_RE.findall(shown))
            for word in _HEADER_WORD_RE.findall(line):
                # A URL or an address is read as one of its own.
                if len(word) >= _HEADER_WORD_MIN and word not in kept:
                    if "@" not in word and "//" not in word:
                        self.words.add(word)

    def _learn_userinfo(self, view: str, whole: bool) -> None:
        for start, at, scheme in _openings(view):
            userinfo = view[start:at]
            # In prose, white space ends a URL.
            if not scheme or (not whole and _SPACE_RE.search(userinfo)):
                continue
            if userinfo.strip("*:") and _strong(f"{scheme}://{userinfo}@h.example/"):
                self.userinfo.add(userinfo)
        for start, at, word in _words(view):
            if view[start:at].strip("*:") and _strong(word):
                self.userinfo.add(view[start:at])

    def _learn_params(self, view: str, whole: bool) -> None:
        for start, end in secret_value_spans(view, prose=not whole):
            self._hold(view[start:end])
        # A ``code`` of a URL that holds a credential goes with it.
        urls = [view] if whole else (f[0] for f in _PROSE_URL_RE.finditer(view))
        for url in urls:
            if _strong(url.strip()):
                for start, end in secret_value_spans(url, prose=not whole, weak=True):
                    self._hold(url[start:end])

    def _hold(self, value: str) -> None:
        for form in (value, value.rstrip(_TRAIL)):
            if form.strip("*"):
                self.params.add(form)

    def replaced(self, text: str) -> str:
        """*text* with each credential held written masked where it stands."""
        found: list[_Span] = []
        for view, at in _views(text):
            for start, end, mask in self._spans(view):
                if at is None:
                    found.append((start, end, mask))
                else:
                    found.append((at[start][0], at[end - 1][1], mask))
        if not found:
            return text
        parts: list[str] = []
        done = 0
        # Of two that overlap, the one that starts first, then the longer.
        for start, end, mask in sorted(found, key=lambda s: (s[0], -s[1])):
            if start >= done:
                parts += (text[done:start], mask)
                done = end
            elif end > done:
                done = end
        parts.append(text[done:])
        return "".join(parts)

    def _spans(self, view: str) -> Iterator[_Span]:
        for start, at, _ in _openings(view):
            if view[start:at] in self.userinfo:
                yield start, at, _USERINFO_MASK
        for start, at, _ in _words(view):
            if view[start:at] in self.userinfo:
                yield start, at, _USERINFO_MASK
        for found in TOKEN_RE.finditer(view):
            if found[0] in self.tokens:
                yield found.start(), found.end(), masked_given_path(found[0])
        yield from self._word_spans(view)
        yield from self._param_spans(view)

    def _word_spans(self, view: str) -> Iterator[_Span]:
        if not self.words:
            return
        for found in _HEADER_WORD_RE.finditer(view):
            word = found[0].rstrip(_TRAIL)
            if word in self.words:
                yield found.start(), found.start() + len(word), _MASK

    def _param_spans(self, view: str) -> Iterator[_Span]:
        if not self.params:
            return
        for prose in (False, True):
            for weak in (False, True):
                for start, end in secret_value_spans(view, prose=prose, weak=weak):
                    value = view[start:end]
                    for form in (value, value.rstrip(_TRAIL)):
                        if form in self.params:
                            yield start, start + len(form), _MASK
                            break
