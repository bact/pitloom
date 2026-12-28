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
a password's only where nothing else can be meant:

* the scheme is one a client fetches by;
* what follows the ``:`` after the user name is no port, nor a placeholder of
  one (``http://host:PORT``, ``http://%s:%d/``);
* a password holds at most :data:`_MOST_SPACES` spaces, or one after a user
  name with a ``.`` (``https://example.org:see README or a@b.org``);
* one with a ``/`` follows a user name with no ``.``, and a host that has one
  follows it (``https://github.com:owner/repo@v1``, ``ssh://alias:o/r.git@v1``).
  So does a user name alone after a scheme and no slash
  (``http:parser@2.9``, ``http:80@balancer``).

Every repetition is bounded, so a search is linear.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Final

from pitloom.core.url_masking._boundary import word_start

__all__ = ["loose_urls", "loose_userinfos", "mask_loose", "mask_no_port"]

#: A scheme a client fetches by, from its first letter: not glued to a word.
_SCHEME = (
    r"(?=[A-Za-z])"
    + word_start("A-Za-z0-9+.-")
    + r"(?i:(?:[a-z][a-z0-9]{0,15}\+)?(?P<scheme>https?|ftps?|sftp|ssh)):"
)
#: The most characters of a user name, and of each part of a password.
_MOST: Final = 256
#: The most spaces of a password: a pass phrase of four words.
_MOST_SPACES: Final = 3
_USER = rf"[^\s/\\@:?#'\"<>`,;()\[\]{{}}|$]{{0,{_MOST}}}"
#: A character of a password that ends no quotation or tag.
_CHAR = r"[^\s/@'\"<>`]"
#: A placeholder of a port, whole: ``<port>``, ``{port}``, ``${PORT:-80}``,
#: ``$PORT``, ``MY_PORT``, ``httpPort``, ``%d``, ``%05d``, ``%(p)s``,
#: ``%P%`` (no percent escape, ``%40``), ``*``, ``XXXX``, ``80xx``.
_PORT_NAME = (
    r"(?:<[^<>\s]{1,64}>|\$?\{[^\s/@]{1,64}\}|\$\(\w{1,64}\)"
    r"|\$?(?:(?:\w{0,64}_)?(?i:port)(?:\d{0,5}|_\w{0,64})|[a-z]{1,16}Port)"
    r"|%0?\dd|%(?![0-9A-Fa-f]{2})(?:[a-z]|\w{1,64}%|[({][^\s/@]{1,64})"
    r"|\*|\d{0,4}(?:[Xx]{2,8}|[Yy]{2,8})|[Nn]{1,8})(?![\w@%$!&-])"
)
#: What starts no password in a text: nothing, a port's digits (to a letter),
#: punctuation, a placeholder.
_NO_PASSWORD = (
    rf"(?:~?\d{{1,64}}(?![A-Za-z0-9])|[\s/?#,;:.()\[\]}}|\\\u2026]|\Z|{_PORT_NAME})"
)
#: The ``@`` and what a host starts with.
_AT_HOST = r"@(?=[\w\[])"
_FOUND_RE = re.compile(
    rf"{_SCHEME}(?:"
    # No slash (nor an encoded one, read once decoded): a user name, maybe
    # with a password.
    rf"(?P<bare>(?=[\w%.~+-])(?!%(?:25)*2[Ff])"
    rf"{_USER}(?::[^\s/\\'\"<>`]{{1,{_MOST}}})?){_AT_HOST}"
    rf"|/{{0,2}}(?P<info>(?P<user>{_USER}):(?!{_NO_PASSWORD}){_CHAR}{{1,{_MOST}}}"
    rf"[ \t/][^@\r\n'\"<>`]{{0,{_MOST}}}(?:@[^\s/@'\"<>`]{{0,{_MOST}}})*?)"
    rf"{_AT_HOST}(?![^\s/@'\"<>`]{{0,{_MOST}}}@))"
)
#: A host with a ``.``: a domain name, or an IP address (``[``: version 6).
_DOTTED_HOST_RE = re.compile(
    r"@(?:\[|\d{1,3}(?:\.\d{1,3}){3}(?![\w.])"
    r"|(?:[\w-]{1,63}\.){1,16}(?:[^\W\d_]{2,63}|(?i:xn--)[\w-]{1,59})(?![\w-]))"
)
#: The rest of a URL in a text.
_REST_RE = re.compile(r"\S*")
#: A text that is one URL whose authority has no ``@`` and, after its first
#: ``:``, no port.
_NO_PORT_RE = re.compile(
    r"(?P<head>\s*(?i:(?:[a-z][a-z0-9]{0,15}\+)?(?:https?|ftps?|sftp|ssh)):"
    rf"/{{0,3}}{_USER}:)(?!\d{{1,5}}(?:[\s/?#]|\Z)|{_PORT_NAME})"
    r"(?P<rest>[^/@?#]+)(?=[/?#]|\Z)"
)


def _is_password(found: re.Match[str]) -> bool:
    """Whether *found*, of :data:`_FOUND_RE`, is a user information (this
    module's docstring)."""
    dotted = _DOTTED_HOST_RE.match(found.string, found.end() - 1) is not None
    bare = found["bare"]
    if bare is not None:
        # ``ssh:git@host`` holds an account name, no credential.
        return ":" in bare or (
            dotted and not bare.isdecimal() and found["scheme"].lower()[0] != "s"
        )
    info, user = found["info"], found["user"]
    if "/" in info:
        # ``ssh://alias:o/r.git@feature.x`` names a repository.
        path = "." in user or user.lower() == "localhost" or info.endswith(".git")
        return dotted and not path
    spaces = info.count(" ") + info.count("\t")
    return spaces <= (1 if "." in user or user.lower() == "localhost" else _MOST_SPACES)


def loose_userinfos(text: str) -> Iterator[tuple[int, int, int]]:
    """The indexes (scheme start, user information start, its ``@``) of each
    user information of *text* written loosely (this module's docstring), in
    order. The time is linear in *text*."""
    if "@" not in text or ":" not in text:
        return
    start = 0
    while (found := _FOUND_RE.search(text, start)) is not None:
        group = "info" if found["bare"] is None else "bare"
        if _is_password(found):
            yield found.start(), found.start(group), found.end(group)
            start = found.end()
        else:  # another URL may start in what it read as a password
            start = found.start(group)


def loose_urls(text: str) -> list[str]:
    """Each URL of :func:`loose_userinfos`, from its scheme to white space
    after its host, or to the next one."""
    found = list(loose_userinfos(text))
    urls: list[str] = []
    for index, (start, _, at) in enumerate(found):
        stop = found[index + 1][0] if index + 1 < len(found) else len(text)
        rest = _REST_RE.match(text, at, stop)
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
    found = _NO_PORT_RE.match(url)
    return url if found is None else f"{found['head']}***{url[found.end() :]}"
