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

from pitloom.core.shown_address import shown_address
from pitloom.core.unshown import UNSHOWN, bare
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import (
    TOKEN_RE,
    cut_urls,
    find_url_credentials,
    holds_url_credentials,
    without_format,
    without_separator_spaces,
    without_url_spaces,
)
from pitloom.core.url_masking._tokens import TOKEN_PREFIXES, token_prefix
from pitloom.messages import cut_name

if TYPE_CHECKING:
    from pitloom.core.url_masking import Finding
    from pitloom.export._spdx3_credentials._fields import Reading

__all__ = [
    "bare_token",
    "holds_masks_alone",
    "quoted",
    "read_hit",
    "shows_token",
    "url_words",
]

#: What a line says in place of a credential that cannot be shown alone in a
#: statement read as text (``hit_only``), which it names; else ``UNSHOWN``.
_UNSHOWN_TEXT: Final = "(not shown, in a statement read as text)"
#: What ends a URL standing in JSON, prose or a list, once its credential is
#: past.
_DELIMITER_RE: Final = re.compile(r"""[\s"'`<>\\,;(){}\[\]|]""")
#: The IPv6 host of a URL: its brackets end nothing.
_IPV6_RE: Final = re.compile(r"://\[[0-9A-Fa-f:.]*(?:%25[\w.~-]+)?\]")
#: A user information as written, of any scheme: such a URL is not quoted.
_UNMASKED_RE: Final = re.compile(r":[/\\]{2,}[^/\\?#\s@]*(?<!\*\*\*)@")
#: What a relative address with a parameter starts with (``org/m?code=x``).
_RELATIVE_RE: Final = re.compile(r"[\w.~/-]+\?[^=]*=.*")
#: A mask, with the IPv6 host after a user information.
_MASKED_RE: Final = re.compile(
    r"\*\*\*(?::\*\*\*)?(?:@\[[0-9A-Fa-f:.]*(?:%25[\w.~-]+)?\])?"
)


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


def _readings(value: str) -> dict[str, None]:
    """*value* as written, and with every display escape written back."""
    return dict.fromkeys((value, unescape_display_controls_any(value)))


def holds_masks_alone(value: str) -> bool:
    """Whether each credential the detector finds in *value* is a mask
    Pitloom wrote (``***:***@``, ``token=***``), as in an SBOM merged again:
    none is left without them, the text after one that white space ends
    being no value. A credential the masker misses is still one, which a
    comparison of *value* with its mask would not show; so is one in the name
    of a parameter, which stays. An access token is looked for first, in *value*
    as :func:`read_hit` reads it: the detector drops its line breaks."""
    plain = _WRITTEN_MASK_RE.sub(
        lambda m: (m["name"] or "") + ("" if m["text"] is None else "&"), value
    )
    if plain == value or any(map(bare_token, _readings(value))):
        return False
    return not holds_url_credentials(plain, account=True, embedded=True)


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


def bare_token(text: str) -> str:
    """The first access token in *text* as written, else in *text* with no
    format character; ``""`` for none."""
    found = TOKEN_RE.search(text) or TOKEN_RE.search(without_format(text))
    return "" if found is None else found[0]


#: How many characters show a token: the first after its prefix, or the last.
_TOKEN_END: Final = 8


def shows_token(shown: str, value: str) -> bool:
    """Whether *shown*, a masked text made of *value*, shows a start or an end of
    an access token of it (:func:`bare_token`): with a break or a format character
    before it dropped, it is none to the masker. The time is linear."""
    ends = {
        end
        for read in _readings(value)
        for text in (read, without_format(read))
        for found in TOKEN_RE.finditer(text)
        for end in (
            found[0].removeprefix(token_prefix(found))[:_TOKEN_END],
            found[0][-_TOKEN_END:],
        )
    }
    if not ends:
        return False
    left = bare(shown)
    return any(left[at : at + _TOKEN_END] in ends for at in range(len(left)))


#: What may be a part of a secret in a masked name: a token's prefix with no mask
#: after it, a word of 12 letters and digits or of 6 with both, an encoding, a
#: character that is not printed as it is, a mark or word a secret follows or
#: stands before.
_LEFT_RE: Final = re.compile(
    rf"(?:{'|'.join(map(re.escape, TOKEN_PREFIXES))})(?!\*\*\*)"
    r"|[A-Za-z0-9]{12}|(?=[A-Za-z]*[0-9])(?=[0-9]*[A-Za-z])[A-Za-z0-9]{6}|%|[^ -~]"
    r"|[=:@]|(?i:bearer)"
)


def _is_safe(name: str) -> bool:
    """Whether *name*, masked, shows nothing beside the masks that looks
    like a part of a secret (:data:`_LEFT_RE`), as a damaged token does."""
    return _LEFT_RE.search(shown_address(name)) is None


def _word_hit(read: str, reading: Reading) -> tuple[str, Finding] | None:
    """The first word of *read* with a URL's user information or a parameter
    named like a secret in it (with *every*, an access token or an scp-style
    address with a password too), at any percent-decode depth, that is no mask
    Pitloom wrote, alone (:func:`quoted`), and what is found; ``None`` for none."""
    every = reading.every
    if not every and not _may_hold(read):
        return None
    kinds = {"secret", "token", "scp"} if every else {"secret"}
    plain = without_url_spaces(without_separator_spaces(read))
    for word in (*_WORD_END_RE.split(plain), *cut_urls(plain)):
        if not every and not _may_hold(word):
            continue
        found = find_url_credentials(word, scp=every, account=True, embedded=True)
        hits = [hit for hit in found if hit.kind in kinds]
        if hits and holds_masks_alone(word):  # asked once: it reads all of it
            continue
        for hit in hits:
            # A token told by its shape as written: an encoded one is told in
            # an identifier only, which is read at each decode depth.
            if hit.kind != "token" or TOKEN_RE.search(word) is not None:
                return quoted(hit, reading), hit
    return None


def _first_hit(read: str, reading: Reading) -> tuple[str, Finding] | None:
    """The first strong credential in *read*, else the first weak one, read
    as *reading* says, and the text a line shows, unmasked: *read*, or the
    URL or the token alone in it; ``None`` for none."""
    hits: tuple[Finding, ...] = ()
    if reading.whole and (not reading.urls_only or _may_hold(read)):
        hits = find_url_credentials(
            read, scp=reading.scp, account=reading.account, embedded=reading.embedded
        )
    if reading.urls_only:
        kinds = {"secret", "scp"} if reading.scp else {"secret"}
        hits = tuple(hit for hit in hits if hit.kind in kinds)
    strong = next((hit for hit in hits if not hit.weak), None)
    if strong is not None:
        return read, strong
    found = _word_hit(read, reading) if reading.words else None
    if found is not None:
        return (read, found[1]) if reading.name and _is_safe(read) else found
    token = bare_token(read) if reading.tokens else ""
    if token:
        finding = find_url_credentials(token, embedded=True)[0]
        return read if reading.name and _is_safe(read) else token, finding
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
    for read in _readings(value):
        found = _first_hit(read, reading)
        if found is not None and not found[1].weak:
            return found
        weak = weak or found
    return weak


def _quote(url: str) -> str:
    """*url*, which may run on into other text, masked and cut: to what ends
    a URL after its first mask, from its start or, when such an end stands
    before the mask, from the start of the mask or of the relative address, a
    word of its own, it is in; ``""`` for any other, as what stands between may
    be a secret. It is cut where it is masked already, so never inside a
    credential."""
    shown = shown_address(url)
    mask = _MASKED_RE.search(shown)
    if mask is None:
        return ""
    end = _DELIMITER_RE.search(shown, mask.end())
    shown = shown[: len(shown) if end is None else end.start()]
    if _UNMASKED_RE.search(shown) is not None:
        return ""
    head = shown[: mask.start()]
    if _DELIMITER_RE.search(_IPV6_RE.sub("", head)) is None:
        return shown
    word = _WORD_END_RE.split(head)[-1]
    head = _DELIMITER_RE.split(word)[-1]
    if head and (head != word or _RELATIVE_RE.fullmatch(head) is None):
        return ""
    return head + shown[mask.start() :]


def quoted(finding: Finding, reading: Reading) -> str:
    """The URL, address or token of *finding* alone (:func:`_quote`): what a
    line shows of text whose neighbours may be secrets too; else that it is
    not shown."""
    shown = next(filter(None, map(_quote, finding.written_urls)), "")
    if not shown and finding.kind == "token":
        token = TOKEN_RE.search(finding.made_of[1])
        shown = "" if token is None else shown_address(token[0])
    if shown:
        return cut_name(shown)
    return _UNSHOWN_TEXT if reading.hit_only else UNSHOWN
