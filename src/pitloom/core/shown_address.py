# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A URL, address or id that holds a credential, as a line shows it
(:func:`shown_address`): masked, and what may be the rest of a password after a
host too.

See also: :mod:`pitloom.core.unkept_params` (:func:`shown_masked`, the masker
of a line).
"""

from __future__ import annotations

import re
from bisect import bisect_left
from typing import Final

from pitloom.core.unkept_params import shown_masked
from pitloom.core.url_masking import is_account_name

__all__ = ["shown_address"]

_MASK: Final = "***"
_USERINFO: Final = "***:***@"
#: A URL that starts after a delimiter, so no part of what stands before it.
_NEXT_URL: Final = (
    r"""[\s,;|(){}\[\]<>"'`](?=(?i:(?:[a-z0-9]+\+)?(?:https?|wss?|ssh|git|svn|hg|bzr"""
    r"|ftps?|sftp|file|docker|oci|s3|gs|postgres(?:ql)?|mysql|redis|amqps?"
    r"|mongodb(?:\+srv)?)):[/\\]{2})"
)
#: What closes a sentence, a list or a string.
_CLOSING: Final = r"""[.,;:)\]}>"']"""
#: An IPv6 host, with a zone perhaps.
_IPV6: Final = r"\[[0-9A-Fa-f:.]*(?:%25[\w.~-]+)?\]"
#: A host and the ``:`` after it that starts no port: of a URL, with a scheme or
#: none, one mask before the host perhaps, or (*scp*) after a masked user
#: information. An IPv6 address is in brackets.
_AFTER_HOST_RE: Final = re.compile(
    r"(?:(?:(?<![\w.:/\\%])//|:[/\\]+)(?![/\\])(?P<user>\*\*\*:\*\*\*@)?"
    rf"(?:{_IPV6}|(?!{_IPV6})(?:(?!%3[Aa])[^/?#:])*)"
    r"|(?P<scp>\*\*\*:\*\*\*@)(?!\[)(?:(?!%3[Aa])[^/?#:@\s])*)(?::|%3[Aa])"
    rf"(?!\d{{0,5}}(?:[/?#\s]|$|{_NEXT_URL}|{_CLOSING}*(?:\s|$))|\*\*\*@)"
)
#: A password of a URL (or of ``https:u:p@h``), to what may break it but a
#: ``/`` that starts it. The drive of ``file:///C:/x`` is no user name.
_PASSWORD_RE: Final = re.compile(
    r"(?::[/\\]+|(?<![\w.+-])(?i:https?|ftps?|sftp|ssh):)(?![/\\])"
    r"(?!(?<=(?i:file):///)[A-Za-z]:[/\\])"
    r"(?P<user>[^/\\?#\s@:]*:)(?P<password>/?[^/\\?#\s@]*)"
)
_ENCODED_AT_RE: Final = re.compile(r"%(?:25)*40")
#: An ``@`` as written, to the last before a ``/`` or white space.
_WRITTEN_AT_RE: Final = re.compile(r"@(?:[^/\\\s@]*@)*")
#: A parameter's name and ``=``.
_PARAM_RE: Final = re.compile(r"[?#&;][^?#&;/\\\s@=]*=")
#: ``ssh://git@host:org/repo``, with no second ``@``.
_ACCOUNT_URL_RE: Final = re.compile(
    r"([A-Za-z][\w+.-]*)://([^/?#:@\s]+)@[\w.-]+:[\w.~+-]+/[\w.~/+-]+"
)
_NEXT_URL_RE: Final = re.compile(_NEXT_URL)
_AT_RE: Final = re.compile(r"@|%40")
_MASK_RE: Final = re.compile(r"\*\*\*(?!\w)")
_SPACE_RE: Final = re.compile(r"\s")
#: What stands before the name of a parameter.
_PARAM_START_RE: Final = re.compile(r"[?&;#\s]")


# pylint: disable-next=too-few-public-methods
class _Text:
    """A masked *text*: where a mask of :func:`shown_address` ends in it."""

    def __init__(self, text: str) -> None:
        self.text = text
        self._urls = _starts(_NEXT_URL_RE, text)
        self._masks = _starts(_MASK_RE, text)
        self._ats = _starts(_AT_RE, text)
        self._spaces = _starts(_SPACE_RE, text)
        self._params = _starts(_PARAM_START_RE, text)

    def end(self, start: int, *, scp: bool, user: bool) -> int:
        """Where what is masked from *start*, after the ``:`` that follows a
        host, ends; *start* for nothing. *scp*: the host is one of an address
        with a masked user information; *user*: of a URL with one."""
        limit = _first(self._urls, start, len(self.text))
        mask = _first(self._masks, start, limit)
        at = _last(self._ats, start, mask)
        if scp:
            end = self._path_end(start, at, mask)
        elif at is not None:
            # After a masked user information, a later ``@`` parts no other: a
            # mask there would be read as one more password, the host lost.
            end = _first(self._params, at, mask) if user else at
        elif mask == limit:
            end = _first(self._spaces, start, limit)
        elif self.text.startswith(_USERINFO, mask):
            return mask + len(_USERINFO) - 1
        else:
            param = _last(self._params, start, mask)
            end = mask if param is None else param
        # What follows is masked already: one mask, not two.
        return end + len(_MASK) if start < end == mask < limit else end

    def _path_end(self, start: int, at: int | None, mask: int) -> int:
        """:meth:`end` of the path of an address: *start*, but for a second
        user information in it (*at*: its ``@``), its end perhaps cut off with
        the text."""
        end = _first(self._spaces, start if at is None else at, mask)
        return end if at is not None or ":" in self.text[start:end] else start


def _starts(pattern: re.Pattern[str], text: str) -> list[int]:
    """Where *pattern* matches in *text*."""
    return [found.start() for found in pattern.finditer(text)]


def _first(places: list[int], start: int, end: int) -> int:
    """The first of *places* from *start*, before *end*, else *end*."""
    at = bisect_left(places, start)
    return min(places[at], end) if at < len(places) else end


def _last(places: list[int], start: int, end: int) -> int | None:
    """The last of *places* before *end*, not before *start*."""
    at = bisect_left(places, end) - 1
    return places[at] if at >= 0 and places[at] >= start else None


def _without_encoded_at(text: str) -> str:
    """*text* with each user information masked whose password holds an encoded
    ``@``, which ends no user information. It is masked to the ``@`` as written
    after it (:data:`_WRITTEN_AT_RE`) before the next URL; with none (the text was
    cut), to white space, as nothing tells the password from a host. With a
    parameter before that ``@``, which may be in its value, all is masked to the
    next URL."""
    if _ENCODED_AT_RE.search(text) is None:
        return text
    urls, spaces = _starts(_NEXT_URL_RE, text), _starts(_SPACE_RE, text)
    ats = [found.span() for found in _WRITTEN_AT_RE.finditer(text)]
    starts = [start for start, _ in ats]
    params = _starts(_PARAM_RE, text)
    parts: list[str] = []
    done = 0
    for found in _PASSWORD_RE.finditer(text):
        start, end = found.start("user"), found.end()
        if start < done or _ENCODED_AT_RE.search(found["password"]) is None:
            continue
        limit = _first(urls, end, len(text))
        at = bisect_left(starts, end)
        parts += (text[done:start], _USERINFO[:-1])
        if at < len(ats) and ats[at][0] < limit:
            done = ats[at][1] - 1
            if _first(params, end, done) < done:
                done = limit
        else:
            done = _first(spaces, end, limit)
    return "".join((*parts, text[done:]))


def _whole_scp(shown: str) -> str:
    """*shown* without what stands before the mask of an scp-style address,
    after white space, a ``/`` or a ``\\``, when a ``:`` is in it: a user name and
    the start of a password that holds a ``:``. The host of an address before it
    stays, and a scheme (``https:***:***@h``)."""
    before = shown.split(_USERINFO)
    for at, part in enumerate(before[:-1]):
        if part.endswith(":"):
            continue
        start = max(map(part.rfind, "/\\"), default=-1) + 1
        start = max(start, *(found.end() for found in _SPACE_RE.finditer(part)), 0)
        colon = part.find(":", start)
        if colon >= 0:
            before[at] = part[: colon + 1 if at and not start else start]
    return _USERINFO.join(before)


def shown_address(text: str) -> str:
    """:func:`~pitloom.core.unkept_params.shown_masked` of *text*, which holds a
    credential, with what follows a host and is no port masked too, as it may be
    a password: one with a ``/``, ``?`` or ``#`` (``https://u:S3?x=1@h``), or one in
    a second user information (``u:p@v:S3@h``). It is masked to the last ``@``
    before the next mask (with a user information masked, to the parameter or
    white space after it), else to that mask's parameter, else to white space,
    never past the next URL. A tag is masked with it
    (``docker://ubuntu:***?token=***``). The path stays of a *text* that is only
    ``ssh://git@host:org/repo``, its user an account name. Linear."""
    account = _ACCOUNT_URL_RE.fullmatch(text)
    if account is not None and is_account_name(account[1], account[2]):
        return shown_masked(text)
    shown = _whole_scp(shown_masked(_without_encoded_at(text)))
    found = _AFTER_HOST_RE.search(shown)
    if found is None:
        return shown
    whole = _Text(shown)
    parts: list[str] = []
    done = 0
    while found is not None:
        start = found.end()
        end = whole.end(
            start, scp=found["scp"] is not None, user=found["user"] is not None
        )
        if end > start:
            parts += (shown[done:start], _MASK)
            done = end
        found = _AFTER_HOST_RE.search(shown, end)
    return "".join((*parts, shown[done:]))
