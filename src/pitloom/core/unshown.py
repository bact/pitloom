# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a masked text still shows a value that holds a credential.

The detector and the masker read a text apart (a value as a whole, a line of
any text), so one may find what the other does not mask. A line that says a
value holds a credential asks this of each text it names, and says
:data:`UNSHOWN` for one that shows it.

See also: :mod:`pitloom.core.shown_address`, :mod:`pitloom.core.unkept_params`
(the maskers).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from os.path import commonprefix
from typing import Final
from urllib.parse import unquote

from pitloom.core.shown_address import shown_address
from pitloom.core.unkept_params import shown_masked, undo_escapes
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import (
    TOKEN_PREFIXES,
    TOKEN_RE,
    holds_url_credentials,
    token_prefix,
    without_format,
)

__all__ = [
    "UNSHOWN",
    "address_shown",
    "bare",
    "bare_token",
    "holds_masks_alone",
    "key_shown",
    "raw_start",
    "readings",
    "shows_token",
    "token_goes_on",
]

#: What a line says in place of a text it cannot show.
UNSHOWN: Final = "(not shown)"
#: How many times an id's text is decoded: one made of a name encodes it once,
#: a name that is encoded itself once more.
_DECODES: Final = 3
#: The Unicode categories of a control and of a format character.
_DROPPED: Final = ("Cc", "Cf")
#: An escape of a character that is not printable, the others undone.
_UNPRINTABLE_RE: Final = re.compile(
    r"(?<!\\)\\+(?:u[0-9A-Fa-f]{4}|x[0-9A-Fa-f]{2}|[tnrvf])"
)
#: The start of a URL that is a value in another, and whether a user follows.
_NESTED_RE: Final = re.compile(r"[\w+.-]+:[/\\]+(?=(?P<user>[^/\\?#]*@)?)")
#: What a JSON pointer writes for a character.
_POINTER: Final = (("~1", "/"), ("~0", "~"))
#: A whole version, and a digest, after the ``@`` of a name. What only starts as one
#: may be a host (``3com.example``, ``sha256:22``).
_ENDS: Final = r"(?:[\s/#?]|:(?!\d)|\Z)"
_VERSION_RE: Final = re.compile(rf"v?\d+(?:\.\d+){{0,2}}{_ENDS}")
_DIGEST_RE: Final = re.compile(rf"sha\d+:[0-9A-Fa-f]{{12,}}{_ENDS}")
#: A user information with no mask, not in the middle of a path, nor a version or
#: digest after a name (``npm:a@1.0``, ``img:tag@sha256:...``), a mail address or an
#: npm scope. Linear.
_USER_RE: Final = re.compile(
    r"(?:(?<![\w.+%*/\\-])|(?<=[\s/:][/\\]))(?!mailto:|npm:@)"
    r"[\w.+%-]+\s*:[^@/:]*(?<!\*)@"
    rf"(?!{_VERSION_RE.pattern}|{_DIGEST_RE.pattern})"
)
#: A user information with a ``/`` in its password: after ``//`` and a name, a colon
#: that starts no port.
_SLASHED_RE: Final = re.compile(r"//[^\s/]*:(?!\d*/)")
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
#: The least start of a value that tells it from other text, and how many
#: characters of a secret show that it is not masked.
_LEAST_START: Final = 4
_SECRET_START: Final = 3


def bare(text: str) -> str:
    """*text* decoded, its escapes undone, without white space, control and
    format characters."""
    for written, meant in _POINTER:
        text = text.replace(written, meant)
    for _ in range(_DECODES):
        text = undo_escapes(unquote(text))
    text = _UNPRINTABLE_RE.sub("", text)
    if text.isascii() and text.isprintable():
        return text.replace(" ", "")
    return "".join(
        c for c in text if not c.isspace() and unicodedata.category(c) not in _DROPPED
    )


def readings(value: str) -> dict[str, None]:
    """*value* as written, and with every display escape written back."""
    return dict.fromkeys((value, unescape_display_controls_any(value)))


def bare_token(text: str) -> str:
    """The first access token in *text* as written, else in *text* with no
    format character; ``""`` for none."""
    found = TOKEN_RE.search(text) or TOKEN_RE.search(without_format(text))
    return "" if found is None else found[0]


#: How many characters show a token: the first after its prefix, or the last.
_TOKEN_END: Final = 8
#: The control characters, which :func:`bare` drops (a reader of a URL, a tab and
#: the line breaks).
_CONTROLS: Final = str.maketrans(
    "", "", bytes((*range(32), *range(127, 160))).decode("latin-1")
)
#: The start of an access token, and where one follows a ``-`` or a character that
#: is dropped.
_PREFIXES: Final = f"(?:{'|'.join(map(re.escape, TOKEN_PREFIXES))})"
_PREFIX_RE: Final = re.compile(_PREFIXES)
_GLUED_RE: Final = re.compile(rf"(?<=[^ -,.-~])(?={_PREFIXES})")


def _decoded(value: str) -> Iterator[str]:
    """*value*, then decoded and its escapes undone as often as :func:`bare`
    does, each in its :func:`readings`."""
    for _ in range(_DECODES + 1):
        yield from readings(value)
        before, value = value, undo_escapes(unquote(value))
        if value == before:
            return


def _token_ends(text: str) -> Iterator[str]:
    """The first characters after the prefix of each access token of *text*, and
    its last ones; of one that a control character is in or ends, or that stands
    after a dropped character or the ``-`` an id puts before a name, the first ones."""
    plain = without_format(text)
    for read in (text, plain):
        for found in TOKEN_RE.finditer(read):
            yield found[0].removeprefix(token_prefix(found))[:_TOKEN_END]
            yield found[0][-_TOKEN_END:]
    spaced = without_format(_GLUED_RE.sub(" ", text))
    joined = spaced.translate(_CONTROLS)
    for read in (spaced, joined, _UNPRINTABLE_RE.sub("", joined)):
        for found in TOKEN_RE.finditer(_GLUED_RE.sub(" ", read)):
            yield found[0].removeprefix(token_prefix(found))[:_TOKEN_END]


def shows_token(shown: str, value: str) -> bool:
    """Whether *shown*, a masked text made of *value*, shows a start or an end of
    an access token of it, encoded or not: with a break or a format character
    before it dropped, it is none to the masker. The time is linear."""
    ends = {end for text in _decoded(value) for end in _token_ends(text)}
    left = bare(shown) if ends else ""
    return any(left[at : at + _TOKEN_END] in ends for at in range(len(left)))


def token_goes_on(start: str, after: str) -> bool:
    """Whether a line that names *start*, a URL cut out of a text in which
    *after* follows it, shows a start of an access token that goes on there.
    Most hold no prefix of one, which a look at *start* tells."""
    if not _PREFIX_RE.search(bare(start)):
        return False
    return shows_token(shown_address(start), start + after)


def raw_start(value: str, masked: str) -> str:
    """The start of *value*, :func:`bare`, up to just past where *masked*, its
    masked text, first differs: a text that holds it shows what is masked there.
    All of *value* when the two part too soon to tell; of one not masked at all,
    up to its ``@``. A long text cut to its start holds it too. A URL masked
    whole (a PURL's ``download_url=***``) may be masked in part in another text:
    past its separator when it states a user, else all of *value*."""
    raw = bare(value)
    same = len(commonprefix((raw, bare(masked))))
    if same == len(raw):
        return raw[: raw.find("@") + 1] or raw
    nested = _NESTED_RE.match(raw, same)
    if nested is not None:
        same = nested.end() if nested["user"] else 0
    return raw if same < _LEAST_START else raw[: same + _SECRET_START]


def _without_masks(value: str) -> str:
    """*value* without the masks Pitloom wrote in it."""
    return _WRITTEN_MASK_RE.sub(
        lambda m: (m["name"] or "") + ("" if m["text"] is None else "&"), value
    )


def holds_masks_alone(value: str) -> bool:
    """Whether each credential the detector finds in *value* is a mask
    Pitloom wrote (``***:***@``, ``token=***``), as in an SBOM merged again:
    none is left without them, the text after one that white space ends
    being no value. A credential the masker misses is still one, which a
    comparison of *value* with its mask would not show; so is one in the name
    of a parameter, which stays. An access token is looked for first, in *value*
    in its :func:`readings`: the detector drops its line breaks."""
    plain = _without_masks(value)
    if plain == value or any(map(bare_token, readings(value))):
        return False
    return not holds_url_credentials(plain, account=True, embedded=True)


def _is_masked_name(key: str) -> bool:
    """Whether *key* :func:`holds_masks_alone`, and no ``@`` beside them that may
    end a user information the detector does not know: only one before a digest, or
    before a version after a name with no colon (``/p@1.0``), in no password."""
    if not holds_masks_alone(key):
        return False
    rest = unquote(_without_masks(key))
    start = 0
    for at in re.finditer("@", rest):
        before, start = rest[start : at.start()], at.end()
        name = re.split(r"[\s/]", before)[-1]
        if _SLASHED_RE.search(before) or not (
            _DIGEST_RE.match(rest, start)
            or (":" not in name and _VERSION_RE.match(rest, start))
        ):
            return False
    return True


def key_shown(key: str) -> str:
    """*key*, a registry key, an id or a namespace that holds a credential, as
    a line shows it: masked, or :data:`UNSHOWN` when that leaves it, a part of
    an access token of it (:func:`shows_token`) or a user information."""
    shown = shown_masked(key)
    left = shows_token(shown, key) or (
        raw_start(key, shown) in bare(shown) and not _is_masked_name(key)
    )
    return UNSHOWN if left or _USER_RE.search(unquote(shown)) else shown


def address_shown(text: str, *values: str) -> str:
    """:func:`~pitloom.core.shown_address.shown_address` of *text*, as a line
    shows it, or :data:`UNSHOWN` when that leaves a part of an access token of it
    or of *values*, the texts it was made of (:func:`shows_token`)."""
    shown = shown_address(text)
    left = any(shows_token(shown, value) for value in (text, *values))
    return UNSHOWN if left else shown
