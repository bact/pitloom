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
from os.path import commonprefix
from typing import Final
from urllib.parse import unquote

from pitloom.core.unkept_params import shown_masked, undo_escapes

__all__ = ["UNSHOWN", "bare", "key_shown", "raw_start"]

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


def key_shown(key: str) -> str:
    """*key*, a registry key, an id or a namespace that holds a credential, as
    a line shows it: masked, or :data:`UNSHOWN` when that leaves it."""
    shown = shown_masked(key)
    return UNSHOWN if raw_start(key, shown) in bare(shown) else shown
