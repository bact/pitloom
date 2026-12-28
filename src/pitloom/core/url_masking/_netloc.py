# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A URL with no scheme (``//user:password@host/x``, a network-path
reference) for the detector and the masker, and a URL whose password holds a
character that ends a URL in text or a list.

See also: :mod:`pitloom.core.url_masking._userinfo` (the user information
rule). Standard library only.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from pitloom.core.url_masking._loose import loose_urls
from pitloom.core.url_masking._userinfo import userinfo_end

__all__ = ["cut_urls", "mask_netlocs", "netloc_userinfos"]

#: The separator of a URL with no scheme: after no scheme, path or name.
_NETLOC_RE = re.compile(r"(?<![\w.:/\\%])//+")
#: Its user name and password when percent-encoded as one part of a path.
_ENCODED_NETLOC_RE = re.compile(
    r"(?<=/)(?P<slashes>(?:%(?:25){0,5}2[Ff]){2})"
    r"[^\s/@%:]{0,256}:(?:(?!%(?:25){0,5}2[Ff])[^\s/@]){1,256}(?=@)"
)
_STOP_RE = re.compile(r"[/\s]")
#: A URL with a user information, to white space, whose password holds a
#: quote, ``<``, ``>``, ``,`` or ``;``; a ``:`` and a port before one is a
#: host's (``"https://h:80","a@b.org"``), and one of these before the ``:``
#: ends the URL (``"https://h","ok":true,"by":"a@b.org"``).
_CUT_URL_RE = re.compile(
    r"""//[^/?#@\[\s:"'`<>,;]*:(?!\d*["'`<>,;])[^/@\s"'`<>,;]*["'`<>,;][^/\s]*@[^\s]+"""
)


def netloc_userinfos(text: str, *, bare: bool = False) -> Iterator[tuple[int, int]]:
    """The ``(separator start, "@")`` indexes of each URL with no scheme in
    *text* that has a user information: a user name alone (``//TOKEN@h``)
    only at the start of *text*, anywhere with *bare*. Linear: each search
    ends at the next ``/``."""
    for found in _NETLOC_RE.finditer(text):
        start = found.end()
        stop = _STOP_RE.search(text, start)
        end = len(text) if stop is None else stop.start()
        at = userinfo_end(text, start, end, widest=True)
        if at is None:
            continue
        if bare or not found.start() or ":" in text[start:at]:
            yield found.start(), at


def mask_netlocs(text: str) -> str:
    """*text* with the user information of each URL with no scheme written as
    ``***:***``, also one percent-encoded in an id made of a name
    (``https://h/%2F%2Fu:p@h``)."""
    text = _ENCODED_NETLOC_RE.sub(r"\g<slashes>***:***", text)
    parts: list[str] = []
    done = 0
    for start, at in netloc_userinfos(text, bare=True):
        slashes = len(text[start:at]) - len(text[start:at].lstrip("/"))
        parts += (text[done : start + slashes], "***:***")
        done = at
    return "".join((*parts, text[done:]))


def cut_urls(text: str) -> list[str]:
    """Each URL of *text*, from its ``//`` to white space, that a reader
    ending a URL at a quote or a list at a ``,`` or ``;`` would cut inside its
    password (``https://user:a'b@h/x``), and each written loosely, which one
    ending a URL at white space would (``https://user:a b@h/x``,
    :func:`~pitloom.core.url_masking._loose.loose_urls`). Linear."""
    if "@" not in text:
        return []
    return [*_CUT_URL_RE.findall(text), *loose_urls(text)]
