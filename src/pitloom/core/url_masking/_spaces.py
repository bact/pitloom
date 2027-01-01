# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""White space where it hides a URL's credential from the masker.

A URL parser deletes a tab, CR or LF wherever they stand
(:func:`~pitloom.core.url_masking._normalise.normalised`, the detector's
reading of a value), so ``https:/\\t/u:p@h`` and ``?tok\\nen=T`` hold a
credential. The masker reads whole messages too, where a line break is the
text's own: only one in a separator, or in the name of a parameter named
like a secret or right after its ``=``, is dropped, so a drop hides no
credential the text shows (``?a\\ntoken=T``).

Any other white space in a separator (``https:/ /u:p@h``) is dropped by both
where the text after it is a URL's: see :func:`without_separator_spaces`.

See also: :mod:`pitloom.core.url_masking._mask` and
:mod:`pitloom.core.url_masking._normalise` (its callers). Standard library only.
"""

from __future__ import annotations

import re
from typing import Final

from pitloom.core.url_masking._params import is_secret_name

__all__ = [
    "SPACE",
    "without_separator_spaces",
    "without_spaces",
    "without_url_spaces",
    "without_value_spaces",
]

#: What follows the backslash of a tab, CR or LF written as an escape
#: (JSON or ``ascii()``).
_LETTER = r"(?:[tnr]|u000[9aAdD]|x0[9aAdD])"
#: A tab, CR or LF, raw or escaped once or more. No run of backslashes is
#: tried again from its middle, so a search is linear.
_ESCAPED = rf"(?<!\\)\\+{_LETTER}"
SPACE = rf"(?:[\t\r\n]|{_ESCAPED})"
_SPACE_RE: Final = re.compile(SPACE)
#: A parameter's name, one in it or not.
_NAME = r"[?&;#](?P<name>[\w.%+\[\]\\\t\r\n-]*)="
#: Where one hides a credential: in a scheme's separator, or in a parameter's
#: name, up to its value; or before the last letter of a scheme. A run of them
#: before anything else is matched too, and kept, so none is searched twice.
_PLACE_RE: Final = re.compile(
    rf"(?P<before>{SPACE}+(?:(?P<letter>[A-Za-z]){SPACE}*)?)?"
    rf"(?P<separator>:(?:[\t\r\n/\\]|(?<=\\){_LETTER})+)"
    rf"|{SPACE}+"
    rf"|{_NAME}(?:{SPACE})*"
)
_VALUE_RE: Final = re.compile(rf"{_NAME}[\t\r\n]+(?=\S)")
#: A separator with white space in it.
_SPACED_RE: Final = re.compile(r":(?:\s+[/\\]\s*|\s*[/\\]\s+)[/\\]")
#: The scheme and the separator of a URL, white space in it or not, and what
#: may be its user information. The scheme is the last part of its word: an
#: element's id stands before the one of a name in it (``AIPackage-https:``).
_SEPARATOR_RE: Final = re.compile(
    r"(?<![\w+.-])(?:[\w+.-]*(?<![A-Za-z0-9]))?(?P<scheme>[A-Za-z0-9]+)"
    r"(?P<mark>:(?:\s*[/\\]){2,})"
    rf"(?:(?P<user>(?:[^/\\@?#]|{_ESCAPED})*)(?=@))?"
)
#: The schemes of an address of the web, of a file transfer or of a repository.
_KNOWN_SCHEME_RE: Final = re.compile(r"https?|s?ftps?|ssh|git|svn|wss?", re.IGNORECASE)


def _states_user(user: str, *, known: bool) -> bool:
    """Whether *user*, what stands between a separator and an ``@``, is a user
    information: a first word that is a pair with a colon (no host and port of
    a longer text), or one word right before the ``@``, after a *known* scheme;
    after another, a pair in one word (``Team: // Ann (@ann)`` holds none).
    A tab or a line break in it is none, as both readers drop it there."""
    user = _SPACE_RE.sub("", user)
    first, *others = user.split() or [""]
    more = bool(others) or user[-1:].isspace()
    secret = first.partition(":")[2]
    if not known:
        return bool(secret) and not more
    # Digits, a mark of the text after them or not, are a port.
    port = not secret.rstrip(",;.)").strip("0123456789")
    return not port if more else bool(first)


def _joined_separator(found: re.Match[str]) -> str:
    """The start of a URL *found*, no white space in its separator when it
    states a user (:func:`_states_user`) or, after a known scheme, when what
    follows can state none (a host and a path or a query); else as written.
    One letter is a drive, no scheme, as the masker reads it."""
    if len(found["scheme"]) == 1:
        return found[0]
    known = _KNOWN_SCHEME_RE.fullmatch(found["scheme"]) is not None
    user = found["user"]
    if not (known if user is None else _states_user(user, known=known)):
        return found[0]
    before = found[0][: found.start("mark") - found.start()]
    return f"{before}{''.join(found['mark'].split())}{user or ''}"


def without_separator_spaces(text: str) -> str:
    """*text* without the white space in the separator of each URL
    (:func:`_joined_separator`): a client drops no such space, but what
    follows is a credential all the same. The time is linear in *text*."""
    if _SPACED_RE.search(text) is None:
        return text
    return _SEPARATOR_RE.sub(_joined_separator, text)


def _without_name_spaces(found: re.Match[str]) -> str:
    """The parameter *found*, up to its value, without its white space when
    it is named like a secret."""
    plain = _SPACE_RE.sub("", found[0])
    return plain if is_secret_name(plain[1:-1]) else found[0]


def _without_spaces(found: re.Match[str]) -> str:
    """The place *found* without its white space; a separator left with no
    slash (``error:\\n``), and a name that is no secret's, as written. So is
    white space before one letter and no ``://``: a drive (``line\\nC:\\x``)."""
    if found["separator"] is not None:
        plain = _SPACE_RE.sub("", found["separator"])
        if plain == ":":
            return found[0]
        letter = found["letter"] or ""
        drive = letter and not plain.startswith("://")
        return (found["before"] if drive else letter) + plain
    return found[0] if found["name"] is None else _without_name_spaces(found)


def without_spaces(value: str) -> str:
    """*value*, a text that is one URL or name, without any tab, CR or LF,
    raw or as an escape, as a URL parser reads it. The time is linear in
    *value*."""
    return _SPACE_RE.sub("", value)


def without_url_spaces(text: str) -> str:
    """*text* without each tab, CR or LF, raw or as an escape, that stands
    in a URL's separator, or in the name of a parameter named like a secret
    or before its value. The time is linear in *text*."""
    if "\\" not in text and _SPACE_RE.search(text) is None:
        return text
    return _PLACE_RE.sub(_without_spaces, text)


def without_value_spaces(text: str) -> str:
    """*text* without each raw tab, CR or LF between the ``=`` of a parameter
    named like a secret and its value, which would else end the value there."""
    return _VALUE_RE.sub(_without_name_spaces, text)
