# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The user information of a URL written loosely, where the URL scanners
read none: after a scheme and no slash (``https:user:password@host``), or
with a password that holds a space or a ``/``
(``https://user:pass word@host``). One rule for the masker and the detector.

See also: :mod:`pitloom.core.url_masking._netloc` (a URL with no scheme) and
:mod:`pitloom.core.url_masking._userinfo` (the user information rule).
Standard library only.

White space and a ``/`` end a user information, so text after one is read as
a password's only where nothing else can be meant: the scheme is one a client
fetches by, and what follows the first ``:`` of the authority is no port
number (``https://host:443 or a@b.org``), not empty (``https://host: ask
a@b.org``) and no placeholder of a port (``http://host:PORT``,
``http://%s:%d/``). A ``/`` needs a user name without a ``.`` too, as
``https://github.com:owner/repo@v1`` names a host. Every repetition is
bounded, so a search is linear.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

__all__ = ["loose_urls", "loose_userinfos", "mask_loose", "mask_no_port"]

#: A scheme a client fetches by, from its first letter: not glued to a word.
_SCHEME = (
    r"(?<![A-Za-z0-9+.-])"
    r"(?i:(?:[a-z][a-z0-9]{0,15}\+)?(?P<scheme>https?|ftps?|sftp|ssh)):"
)
#: The most characters of a user name, and of each part of a password.
_MOST = 256
_USER = rf"[^\s/\\@:?#'\"<>`,;()\[\]{{}}|$]{{0,{_MOST}}}"
#: A character of a password that ends no quotation or tag.
_CHAR = r"[^\s/@'\"<>`]"
#: Not a port: no number that ends there, and no placeholder of one.
_NO_PORT = (
    r"(?!\d*(?:[^\w%$!&*+=~^-]|\Z))"
    r"(?![<{]|\$[{(]|\$?[A-Z_]*PORT\b|\$[A-Z_]+\b|(?i:port)\b|%[sdr]\b|%\(|%[A-Z_]+%)"
)
#: The ``@`` and what a host starts with.
_AT_HOST = r"@(?=[\w\[])"
_FOUND_RE = re.compile(
    rf"{_SCHEME}(?:"
    # No slash (nor an encoded one, read once decoded): a user name and a
    # password, or (http, ftp) one of them alone.
    rf"(?P<bare>(?=[\w%.~+-])(?!%(?:25)*2[Ff]){_USER}(?::[^\s/\\'\"<>`]{{1,{_MOST}}})?){_AT_HOST}"
    rf"|//(?P<info>(?P<user>{_USER}):{_NO_PORT}{_CHAR}{{1,{_MOST}}}"
    rf"(?P<gap>[ \t/])[^@\r\n'\"<>`]{{0,{_MOST}}}(?:@[^\s/@'\"<>`]{{0,{_MOST}}})*?)"
    rf"{_AT_HOST}(?![^\s/@'\"<>`]{{0,{_MOST}}}@))"
)
#: The rest of a URL in a text.
_REST_RE = re.compile(r"\S*")
#: The start of a text that is one URL, to what follows its first ``:``,
#: where that is no port and the authority has no ``@``.
_NO_PORT_RE = re.compile(
    rf"(?P<head>\s*{_SCHEME}//{_USER}:){_NO_PORT}(?P<rest>[^\s/@?#]+)(?=[/?#\s]|\Z)"
)


def loose_userinfos(text: str) -> Iterator[tuple[int, int, int]]:
    """The indexes (scheme start, user information start, its ``@``) of each
    user information of *text* written loosely (this module's docstring), in
    order. The time is linear in *text*."""
    if "@" not in text or ":" not in text:
        return
    for found in _FOUND_RE.finditer(text):
        bare = found["bare"]
        if bare is not None:
            # ``ssh:git@host`` holds an account name, no credential.
            if ":" in bare or found["scheme"].lower() not in ("ssh", "sftp"):
                yield found.start(), found.start("bare"), found.end("bare")
        elif "/" not in found["info"] or "." not in found["user"]:
            yield found.start(), found.start("info"), found.end("info")


def loose_urls(text: str) -> list[str]:
    """Each URL of :func:`loose_userinfos`, from its scheme to white space
    after its host."""
    urls: list[str] = []
    for start, _, at in loose_userinfos(text):
        rest = _REST_RE.match(text, at)
        urls.append(text[start : at if rest is None else rest.end()])
    return urls


def mask_loose(text: str) -> str:
    """*text* with the user information of :func:`loose_userinfos` written as
    ``***:***``."""
    parts: list[str] = []
    done = 0
    for _, start, at in loose_userinfos(text):
        if text[start:at] == "***:***":
            continue
        parts += (text[done:start], "***:***")
        done = at
    return "".join((*parts, text[done:]))


def mask_no_port(url: str) -> str:
    """*url*, a text that is one URL, with what follows the ``:`` of an
    authority without ``@`` written as ``***`` when it is no port: a password
    whose ``@host`` was left out (``https://user:password/o/r``)."""
    return _NO_PORT_RE.sub(r"\g<head>***", url, count=1)
