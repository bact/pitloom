# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The credential in one value the check reads.

See also: :mod:`pitloom.export._spdx3_credentials._find` (the walk that asks).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from pitloom.core.unkept_params import shown_masked
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import (
    TOKEN_RE,
    cut_urls,
    find_url_credentials,
    holds_url_credentials,
    without_url_spaces,
)
from pitloom.export._spdx3_credentials._fields import IDENTIFIER_READING
from pitloom.messages import cut_name

if TYPE_CHECKING:
    from pitloom.core.url_masking import Finding
    from pitloom.export._spdx3_credentials._fields import Reading

__all__ = ["hit_alone", "holds_masks_alone", "read_hit", "url_words"]

#: What a line says in place of a credential that cannot be shown alone; of
#: one in a statement read as text (``hit_only``), which it names.
_UNSHOWN: Final = "(not shown)"
_UNSHOWN_TEXT: Final = "(not shown, in a statement read as text)"
#: What ends a URL standing in JSON, prose or a list.
_DELIMITER_RE: Final = re.compile(r"""[\s"'`<>\\,;(){}\[\]|]+""")
_URL_START_RE: Final = re.compile(r"(?:[A-Za-z][A-Za-z0-9+.-]{0,19}:)?//")
#: A relative address with a parameter (``org/m?code=x``).
_RELATIVE_RE: Final = re.compile(r"[\w.~/-]*\?[^=]*=.*")
#: A URL cut inside its user information: a ``:`` with no port and no ``@``.
#: The first ``:`` tells it (what follows a later one is part of what follows
#: it), so each character is read a bounded number of times.
_CUT_RE: Final = re.compile(r"//[^/?#@\[:]*:(?!\d*(?:[/?#]|$))[^/?#@]*(?:[/?#]|$)")


#: A mask as Pitloom writes it: a whole user information, where one starts (its
#: ``@`` may be percent-encoded, as in a PURL, once or more, with no ``@`` after it),
#: or the whole value of a parameter (its delimiters may be percent-encoded),
#: with the punctuation and white space (also display-escaped) that end the
#: value in text. A ``;`` ends the value of a parameter one opened; of another
#: it is a character. A name is read from a delimiter to the next, so the time
#: is linear.
_WRITTEN_MASK_RE: Final = re.compile(
    r"(?:\A|(?<=/)|(?<=%2[Ff])|(?<=:\\)|(?<=:\\\\))\*\*\*:\*\*\*"
    r"(?:@|%(?:25)*40"
    r"(?![^\s&@%]*(?:%(?!(?:25)*40)[^\s&@%]*)*(?:@|%(?:25)*40)))"
    r"|(?:(?P<semi>(?<=;)|(?<=%3[Bb]))|(?<=[?&#])|(?<=%3[Ff])|(?<=%2[36]))"
    r"(?P<name>(?:[^?&;#=%\s]|%(?!3[BbDdFf]|2[36]))+)(?:=|%3[Dd])\*\*\*"
    r"[:.,)\]'\"]*"
    r"(?:(?P<text>(?=\s|\\u(?:000[bc]|001[c-f]|0085|2028|2029)))"
    r"|(?=[&#]|%2[36]|\Z)|(?(semi)(?=;|%3[Bb])|(?!)))"
)
#: What a word of a text ends at.
_WORD_END_RE: Final = re.compile(r"""[\s"'`<>]+""")


def holds_masks_alone(value: str) -> bool:
    """Whether each credential the detector finds in *value* is a mask
    Pitloom wrote (``***:***@``, ``token=***``), as in an SBOM merged again:
    none is left without them, the text after one that white space ends
    being no value. A credential the masker misses is still one, which a
    comparison of *value* with its mask would not show; so is one in the name
    of a parameter, which stays."""
    plain = _WRITTEN_MASK_RE.sub(
        lambda m: (m["name"] or "") + ("" if m["text"] is None else "&"), value
    )
    return plain != value and not holds_url_credentials(
        plain, account=True, embedded=True
    )


def url_words(text: str) -> list[str]:
    """The words of *text*, one for a URL in a sentence, with no quote or
    closing punctuation around it."""
    return [word.rstrip(".,;:)]") for word in _WORD_END_RE.split(text)]


def _may_hold(text: str) -> bool:
    """Whether *text* may hold a URL's user information or a parameter: all
    but a few strings of an SBOM hold none of these."""
    return "@" in text or "=" in text or "%" in text


#: A character of a user information, a parameter, an encoding or a display
#: escape, or one a reader drops: a string with none may hold an access
#: token's shape only.
_MARK_RE: Final = re.compile(r"[^ -$&-<>?A-\[\]-~]")


def _word_hit(read: str, every: bool) -> tuple[str, Finding] | None:
    """The first word of *read* with a URL's user information or a parameter
    named like a secret in it (with *every*, an access token or an scp-style
    address with a password too), at any percent-decode depth, that is no mask
    Pitloom wrote, alone (:func:`hit_alone`: the masker reads a URL where one
    starts, not inside a PURL), and what is found; ``None`` for none."""
    if not every and not _may_hold(read):
        return None
    kinds = {"secret", "token", "scp"} if every else {"secret"}
    plain = without_url_spaces(read)
    for word in (*_WORD_END_RE.split(plain), *cut_urls(plain)):
        if not every and not _may_hold(word):
            continue
        for hit in find_url_credentials(word, scp=every, account=True, embedded=True):
            if hit.kind not in kinds or holds_masks_alone(word):
                continue
            # A token told by its shape as written: an encoded one is told in
            # an identifier only, which is read at each decode depth.
            if hit.kind != "token" or TOKEN_RE.search(word) is not None:
                return hit_alone(word, hit.weak, IDENTIFIER_READING), hit
    return None


def _first_hit(read: str, reading: Reading) -> tuple[str, Finding] | None:
    """The first strong credential in *read*, else the first weak one, read
    as *reading* says, and the text a line shows, unmasked: *read*, or the
    URL or the token alone in it; ``None`` for none."""
    if reading.urls_only and not reading.tokens and not _may_hold(read):
        return None
    hits: tuple[Finding, ...] = ()
    if reading.whole:
        hits = find_url_credentials(
            read, scp=reading.scp, account=reading.account, embedded=reading.embedded
        )
    if reading.urls_only:
        kinds = {"secret", "scp"} if reading.scp else {"secret"}
        hits = tuple(hit for hit in hits if hit.kind in kinds)
    strong = next((hit for hit in hits if not hit.weak), None)
    if strong is not None:
        return read, strong
    found = _word_hit(read, reading.every) if reading.words else None
    if found is not None:
        return found
    token = TOKEN_RE.search(read) if reading.tokens else None
    if token is not None:
        return token[0], find_url_credentials(token[0], embedded=True)[0]
    return (read, hits[0]) if hits else None


def read_hit(value: str, reading: Reading) -> tuple[str, Finding] | None:
    """*value* as read (the URL or token alone, for a credential only a
    word of it shows) and the first strong credential in it, else the first
    weak one; ``None`` for none. Read as written, then with every
    display escape written back, whichever field holds it
    (:func:`~pitloom.core.untrusted_text.unescape_display_controls_any`):
    the display escape of a build or a merge runs before this check, as
    text, percent-encoded or in JSON by the property, so a format character
    in front of a scheme or inside a parameter name hides nothing."""
    if _MARK_RE.search(value) is None and TOKEN_RE.search(value) is None:
        return None
    weak = None
    for read in dict.fromkeys((value, unescape_display_controls_any(value))):
        found = _first_hit(read, reading)
        if found is not None and not found[1].weak:
            return found
        weak = weak or found
    return weak


def _candidate(word: str) -> str:
    """The URL or access token in *word*, with nothing before it; ``""``."""
    start = _URL_START_RE.search(word)
    if start is not None:
        url = word[start.start() :]
        return "" if _CUT_RE.search(url) else url
    if _RELATIVE_RE.fullmatch(word):
        return word
    token = TOKEN_RE.search(word)
    return "" if token is None else token[0]


def hit_alone(value: str, weak: bool, reading: Reading) -> str:
    """The first URL or access token of *value* that holds a credential of
    that strength, masked and cut, with nothing around it: what a line shows
    of text whose neighbours may be secrets too; else that it is not shown."""
    for word in _DELIMITER_RE.split(without_url_spaces(value)):
        url = _candidate(word)
        if not url:
            continue
        hit = read_hit(url, reading)
        shown = shown_masked(url if hit is None else hit[0])
        if "***" in shown and (weak or (hit is not None and not hit[1].weak)):
            return cut_name(shown)
    return _UNSHOWN_TEXT if reading.hit_only else _UNSHOWN
