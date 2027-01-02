# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The credentials a conflict record holds, one by one, and each place one
of them stands in another string: :class:`Pieces`.

A piece is the user information of a URL or an scp-style address, the value
of a secret parameter, an access token (one that a tab or line break splits is
held joined), or the credential of an HTTP header.
A string is read with its escapes undone and its invisible characters
dropped, then after each round of percent-decoding, and pieces are compared
decoded, so a normalised, escaped or encoded copy is found; the piece is
replaced where it stands in the string as written. A header's credential is
looked for only where the header masker finds one, so the same word
elsewhere (a package's name) stays. A header credential that looks random
(:func:`~pitloom.core.url_masking.is_credential_word`) is also masked where
it stands alone, a whole token, in free text (:meth:`Pieces.freed`); one that
reads as a word stays. One pass over the candidates of each
reading, each looked up in a set: the time is linear in the text, however
many pieces are held.

See also: :mod:`pitloom.export._spdx3_credentials._conflicts` (the records
the pieces come from).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterator
from functools import partial
from typing import Final
from urllib.parse import unquote

from pitloom.core.unkept_params import secret_value_spans
from pitloom.core.url_masking import (
    TOKEN_RE,
    URL_AS_PATH_RE,
    header_secret_spans,
    holds_url_credentials,
    is_account_name,
    is_credential_word,
    masked_given_path,
)
from pitloom.core.url_masking._split_tokens import SplitToken, split_tokens

__all__ = ["Pieces", "is_one_url"]

_ESCAPE_RE: Final = re.compile(
    r"\\u[0-9a-fA-F]{4}|\\U00(?:0[0-9a-fA-F]|10)[0-9a-fA-F]{4}|\\x[0-9a-fA-F]{2}|\\/"
)
_PERCENT_RE: Final = re.compile(r"(?:%[0-9a-fA-F]{2})+")
#: How many times a string is percent-decoded at most.
_ROUNDS: Final = 6
#: What may stand before the user information of a URL.
_OPENER_RE: Final = re.compile(r"//|:/|:\\{1,2}")
#: Where a user information ends at the latest, by how its URL opens: a
#: ``\`` is a character of one after ``//``.
_SLASH_END_RE: Final = re.compile(r"[/\n]")
_BACKSLASH_END_RE: Final = re.compile(r"[/\\\n]")
_SPACE_RE: Final = re.compile(r"\s")
#: A host, with a port or not, and white space: a URL a sentence goes on after
#: (``h.example: ask me``, ``h.example:80 or me``), not a user name.
_HOST_RE: Final = re.compile(
    r"(?:[^\s:]*\.[^\s:]*|localhost|\[[^\]\s]*\])(?::\d{0,5})?\s"
)
#: A word that may hold ``user:password@host``, control characters included
#: that are white space, but for a tab or a line end.
_WORD_RE: Final = re.compile(r"(?:[^\s/]|[\x0b\x0c\x1c-\x1f\x85])+")
#: What may stand before an scp-style user name in one word, as written or
#: percent-encoded.
_BEFORE_USER_RE: Final = re.compile(
    r"[=([<\"'`+?&@,;{|\x0b\x0c\x1c-\x1f\x85]"
    r"|%(?:2[26-8BCbc]|3[BCDFbcdf]|5[Bb]|7[BCbc])"
)
#: Between a JSON key and its string value.
_MEMBER_RE: Final = re.compile(r"[\"']:[\"']")
#: A token as it stands in prose: ``=`` is part of it only at its end.
_TOKEN_END: Final = r"\s\"'`,;:!()\[\]{}<>&?#|=*"
_BARE_RE: Final = re.compile(rf"(?:[^{_TOKEN_END}]|=+(?![^{_TOKEN_END}]))+")
#: A URL in prose.
_PROSE_URL_RE: Final = re.compile(rf"{URL_AS_PATH_RE.pattern}[^\s\"'<>`]*")
_SCHEME_RE: Final = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*\Z")
#: What a value may be followed by in a copy that is no part of it.
_TRAIL: Final = "/.,;:)]}>'\""
#: A word after white space, or one that starts like a mask and is more.
_FIRST_WORD_RE: Final = re.compile(
    rf"(?:\s+|(?=\*{{3}}\S*[^\s*;{re.escape(_TRAIL)}]))\S+"
)
_USERINFO_MASK: Final = "***:***"
_MASK: Final = "***"

#: A string as read, and of each of its characters where it starts and ends
#: in the string as written; ``None`` while the two are one.
_View = tuple[str, "list[tuple[int, int]] | None"]
#: A part of a view, what replaces it and the key of the piece held there.
_Span = tuple[int, int, str, str]


def is_one_url(text: str) -> bool:
    """Whether *text* is read whole as a URL, not as prose."""
    text = text.strip()
    return "\n" not in text and URL_AS_PATH_RE.match(text) is not None


def _unescaped(found: str) -> list[tuple[str, int]]:
    """The character of the escape *found*, and how much of it it takes."""
    char = "/" if found == "\\/" else chr(int(found[2:], 16))
    return [(char, len(found))]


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
    """*view* without its invisible characters, but for white space."""
    text, at = view
    if text.isprintable():
        return view
    kept = [
        i
        for i, c in enumerate(text)
        if c.isspace() or unicodedata.category(c) not in ("Cc", "Cf")
    ]
    if len(kept) == len(text):
        return view
    spans = [(i, i + 1) if at is None else at[i] for i in kept]
    return "".join(text[i] for i in kept), spans


def _views(text: str) -> list[_View]:
    """*text* with its escapes undone, and the same after each round of
    percent-decoding that changes it."""
    view = _visible(_rewritten((text, None), _ESCAPE_RE, _unescaped))
    views = [view]
    for _ in range(_ROUNDS):
        decoded = _rewritten(view, _PERCENT_RE, _decoded)
        if decoded[0] == view[0]:
            break
        view = _visible(_rewritten(decoded, _ESCAPE_RE, _unescaped))
        views.append(view)
    return views


def _key(piece: str) -> str:
    """*piece* as pieces are compared: percent-decoded."""
    return unquote(piece, errors="surrogateescape")


def _whole_key(text: str) -> str:
    """The key of *text* read as one piece alone."""
    return _key(text.strip())


def _openings(text: str) -> Iterator[tuple[int, int, str]]:
    """Each ``(start, at, scheme)`` where a user information may stand after
    a URL's ``//``: to the last ``@`` of the segment, and of its first
    word."""
    for found in _OPENER_RE.finditer(text):
        start = found.end()
        if found[0] == ":/" and text.startswith("/", start):
            start += 1
        ends = _BACKSLASH_END_RE if "\\" in found[0] else _SLASH_END_RE
        end = ends.search(text, start)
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
    """Each ``(start, at, word)`` where ``user:password`` stands before the
    last ``@`` of a word with no ``//``: it starts after the last JSON
    ``":"`` of the word, then after the last mark before the first ``:``.
    One start per word, so nothing before the user name is taken."""
    for found in _WORD_RE.finditer(text):
        word = found[0]
        at = word.rfind("@")
        if at < 0:
            continue
        start = max((m.end() for m in _MEMBER_RE.finditer(word, 0, at)), default=0)
        colon = word.find(":", start, at)
        if colon < 0:
            continue
        marks = _BEFORE_USER_RE.finditer(word, start, colon)
        start = max((m.end() for m in marks), default=start)
        yield found.start() + start, found.start() + at, word[start:]


def _strong(value: str) -> bool:
    """Whether the detector finds a credential in *value*, not only what may
    be one."""
    return holds_url_credentials(value, account=True)


def _written(text: str, spans: Callable[[str], Iterator[_Span]]) -> str:
    """*text* with each of *spans*, found in any reading of it, written over
    where it stands."""
    found: list[tuple[int, int, str]] = []
    for view, at in _views(text):
        for start, end, mask, _ in spans(view):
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


def _learnt_split_tokens(view: str) -> Iterator[SplitToken]:
    """The split tokens of *view* (:func:`split_tokens`) but one that is whole
    before a tab or line break in it: what follows is text of its own, unless it
    looks random, as the rest of a longer token does."""
    for split in split_tokens(view):
        whole = TOKEN_RE.match(view, split.start)
        if whole is None or is_credential_word(split.token[len(whole[0]) :]):
            yield split


class Pieces:
    """The credentials learnt from the strings of the conflict records."""

    def __init__(self) -> None:
        self.userinfo: set[str] = set()
        self.params: set[str] = set()
        self.tokens: set[str] = set()
        self.headers: set[str] = set()
        #: Those of *headers* that are masked where they stand alone.
        self.bare: set[str] = set()

    def learn(self, text: str, *, prose: bool = False) -> None:
        """Hold each credential of *text*, a string of a conflict record: of
        one that starts with a URL as the value of a URL field, which goes on
        after white space, and as text. *prose*: it is text, so a host it
        starts with is no user name."""
        for view, _ in _views(text):
            whole = is_one_url(view)
            self._learn_userinfo(view, whole, prose)
            self.tokens.update(found[0] for found in TOKEN_RE.finditer(view))
            self.tokens.update(found.token for found in _learnt_split_tokens(view))
            if whole:
                self._learn_params(view, True)
            self._learn_params(view, False)
            for start, end in header_secret_spans(view):
                found = view[start:end]
                if found.strip("*"):
                    self.headers.add(_key(found))
                    if is_credential_word(found.rstrip(".")):
                        self.bare.add(_key(found.rstrip(".")))

    def _learn_userinfo(self, view: str, whole: bool, prose: bool) -> None:
        for start, at, scheme in _openings(view):
            userinfo = view[start:at]
            if not scheme or (not whole and _SPACE_RE.search(userinfo)):
                continue
            if prose and _HOST_RE.match(userinfo):
                continue
            if userinfo.strip("*:") and _strong(f"{scheme}://{userinfo}@h.example/"):
                self.userinfo.add(_key(userinfo))
        for start, at, word in _words(view):
            if view[start:at].strip("*:") and _strong("".join(word.split())):
                self.userinfo.add(_key(view[start:at]))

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
                self.params.add(_key(form))

    def keys(self) -> set[str]:
        """Every key held."""
        return self.userinfo | self.params | self.tokens | self.headers | self.bare

    def found(self, text: str) -> set[str]:
        """The keys of the pieces *text* holds: each place :meth:`replaced`
        and :meth:`freed` would mask, a string that is one piece alone, and a
        random-looking parameter value that stands as a whole token."""
        found: set[str] = set()
        for view, _ in _views(text):
            found.update(span[3] for span in self._spans(view))
            if self.bare:
                found.update(span[3] for span in self._bare_spans(view))
            whole = _whole_key(view)
            if whole in self.userinfo or whole in self.params or whole in self.headers:
                found.add(whole)
            for token in _BARE_RE.finditer(view) if self.params else ():
                key = _key(token[0].rstrip("."))
                if key in self.params and is_credential_word(key):
                    found.add(key)
        return found

    def replaced(self, text: str, *, prose: bool = True) -> str:
        """*text* with each credential held written masked where it stands;
        not *prose*: a parameter's value goes on after white space."""
        return _written(text, partial(self._spans, prose=prose))

    def freed(self, text: str) -> str:
        """*text*, free text (never a name, a version or a type), with each
        random-looking header credential that stands alone in it masked: a
        whole token, never a part of one."""
        return _written(text, self._bare_spans) if self.bare else text

    def _bare_spans(self, view: str) -> Iterator[_Span]:
        for found in _BARE_RE.finditer(view):
            token = found[0].rstrip(".")
            if _key(token) in self.bare:
                yield found.start(), found.start() + len(token), _MASK, _key(token)

    def _spans(self, view: str, *, prose: bool = False) -> Iterator[_Span]:
        yield from self._userinfo_spans(view)
        for found in TOKEN_RE.finditer(view):
            if found[0] in self.tokens:
                mask = masked_given_path(found[0])
                yield found.start(), found.end(), mask, found[0]
        for split in split_tokens(view) if self.tokens else ():
            if split.token in self.tokens:
                yield split.start, split.end, f"{split.prefix}***", split.token
        if self.headers:
            for start, end in header_secret_spans(view):
                if _key(view[start:end]) in self.headers:
                    yield start, end, _MASK, _key(view[start:end])
        yield from self._param_spans(view, prose)

    def _userinfo_spans(self, view: str) -> Iterator[_Span]:
        for start, at, scheme in _openings(view):
            userinfo = view[start:at]
            if _key(userinfo) in self.userinfo:
                # A lone ``ssh`` or ``git`` account name is no credential.
                if not is_account_name(scheme, userinfo):
                    yield start, at, _USERINFO_MASK, _key(userinfo)
        for start, at, _ in _words(view):
            if _key(view[start:at]) in self.userinfo:
                yield start, at, _USERINFO_MASK, _key(view[start:at])

    def _param_spans(self, view: str, in_prose: bool) -> Iterator[_Span]:
        if not self.params:
            return
        for prose, weak in ((False, False), (False, True), (True, False), (True, True)):
            for start, end in secret_value_spans(view, prose=prose, weak=weak):
                value = view[start:end]
                if in_prose and not prose and _SPACE_RE.search(value):
                    # The value is a word, which the prose reading may miss.
                    word = _FIRST_WORD_RE.match(value)
                    if word is not None and _key(value) in self.params:
                        yield start, start + word.end(), _MASK, _key(value)
                elif not in_prose and not prose and self._starts_held(view, value):
                    yield start, end, _MASK, _key(value.split(None, 1)[0])
                else:
                    yield from self._value_span(start, value)

    def _starts_held(self, view: str, value: str) -> bool:
        """Whether *value*, a parameter's of the URL *view*, goes on after
        white space and its first word is held."""
        words = value.split(None, 1)
        return len(words) > 1 and is_one_url(view) and _key(words[0]) in self.params

    def _value_span(self, start: int, value: str) -> Iterator[_Span]:
        """The span of *value*, a parameter's at *start*, when it is held,
        else of it without what may follow a value in text."""
        for form in (value, value.rstrip(_TRAIL)):
            if _key(form) in self.params:
                yield start, start + len(form), _MASK, _key(form)
                return
