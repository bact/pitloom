# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The run of adjoining URLs each URL of a text is in: what a line quotes of
the text (:attr:`pitloom.core.url_masking._detect.Finding.url`).

See also: :mod:`pitloom.core.url_masking._urls` (the URLs). Standard library
only.
"""

from __future__ import annotations

import re

from pitloom.core.url_masking._params import is_secret_name
from pitloom.core.url_masking._urls import FoundUrl

__all__ = ["url_runs"]

#: What stands between two URLs of a text.
_RUN_END_RE = re.compile(r"""[\s"'`<>]""")
#: The same of a list, once the URL before it is past its host.
_LIST_END_RE = re.compile(r"[,;|(){}\[\]]")
#: A URL past its host and port, so no password is open in it.
_PAST_HOST_RE = re.compile(
    r"[^:]*:[/\\]+(?![/\\])(?:\[[0-9A-Fa-f:.]*\]|[^/\\?#:@\s]*)(?::\d{0,5})?[/?#]"
)
#: A URL with no scheme, a password open in it: its ``//`` after no name (a
#: secret in base64 may hold one), then a user name and ``:``.
_OPEN_NETLOC_RE = re.compile(
    r"""(?<![\w.:/\\%+])//[^\s"'`<>/?#:,;|(){}\[\]]*:[^\s"'`<>/?#]*\Z"""
)
#: A character of a relative address.
_PATH_RE = re.compile(r"[\w.~/-]")
#: A relative address to the value of its last parameter (*name*), as a whole
#: word: one with a ``:`` may be ``user:password``.
_RELATIVE_RE = re.compile(
    r"""(?:\A|(?<=[\s"'`]))[\w.~/-]*\?(?:[^\s"'`<>?:@,;|&=]*=[^\s"'`<>?:@,;|&=]*&)*"""
    r"(?P<name>[\w.-]+)=\Z"
)


def url_runs(text: str, urls: list[FoundUrl]) -> list[str]:
    """Of each of the *urls* of *text*, the run of them it is in, one string
    for all of a run: one inside another (``https://h/?r=https://u:p@h2``), or
    a password that holds ``://``, which must not be shown from there. White
    space or a quote ends a run, and a list's delimiter before a URL
    (``https://h/a,https://u:p@h2``). It starts at its first URL, or before it
    (:func:`_run_start`)."""
    runs: list[str] = []
    first = past = 0
    for at, found in enumerate(urls):
        if at + 1 < len(urls) and not _parted(text, found.start, urls[at + 1].start):
            continue
        start = _run_start(text, past, urls[first].start)
        runs += [text[start : found.end]] * (at + 1 - first)
        first, past = at + 1, found.start
    return runs


def _parted(text: str, start: int, end: int) -> bool:
    """Whether the URL of *text* from *start* is no part of the one that starts
    at *end*, nor that one of it."""
    if _RUN_END_RE.search(text, start, end) is not None:
        return True
    listed = _LIST_END_RE.fullmatch(text, end - 1, end) is not None
    return listed and _PAST_HOST_RE.match(text, start, end) is not None


def _run_start(text: str, past: int, start: int) -> int:
    """Where the run whose first URL is at *start* starts, at or after *past*,
    where the URL before it starts: at the ``//`` of a URL with no scheme whose
    password holds that URL (``//u:p://q@h``), or at the relative address in
    which it is the value of a parameter named like a secret
    (``org/m?code=x://y``)."""
    bare = text.rfind("//", past, start)
    if bare >= 0 and _OPEN_NETLOC_RE.match(text, bare, start) is not None:
        return bare
    mark = text.rfind("?", past, start) if text.endswith("=", past, start) else -1
    if mark < 0:
        return start
    word = mark
    while word > past and _PATH_RE.match(text, word - 1) is not None:
        word -= 1
    found = _RELATIVE_RE.match(text, word, start)
    return start if found is None or not is_secret_name(found["name"]) else word
